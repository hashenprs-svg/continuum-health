import contextlib,io,json,os,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import manage as m
class TunnelLauncher(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.runtime=Path(self.tmp.name)/'runtime'
        self.patches=[patch.object(m,'RUNTIME',self.runtime),patch.object(m,'STATE',self.runtime/'processes.json'),patch.object(m,'CHILDREN',{})]
        for p in self.patches:p.start()
    def tearDown(self):
        for child in m.CHILDREN.values():
            if child.poll() is None:child.terminate();child.wait(timeout=5)
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    def test_provider_exit_displays_root_error(self):
        cmd=[sys.executable,'-c','import sys; print("quick tunnel provisioning failed with status 429: [10000] Tunnelstore request failed",flush=True);sys.exit(1)']
        with patch.object(m,'identity',return_value={'started':'test','command':'test'}):
            with self.assertRaisesRegex(RuntimeError,'(?s)exit.*429.*Tunnelstore request failed'):
                record=m.start_managed('tunnel',cmd)
                m.await_url(record,'cloudflare')
        txt=io.StringIO()
        with contextlib.redirect_stdout(txt):m.stop_keys(['tunnel'])
        self.assertNotIn('not proven',txt.getvalue())
        self.assertNotIn('tunnel',m.load())
    def test_stale_cleanup_does_not_signal(self):
        m.save({'tunnel':{'pid':12345,'identity':{'started':'old','command':'old'}}})
        with patch.object(m,'pid_exists',return_value=False),patch.object(m.os,'kill') as kill:
            m.stop_keys(['tunnel'])
            kill.assert_not_called()
            self.assertEqual(m.load(),{})
    def test_unverified_live_pid_never_signalled(self):
        m.save({'tunnel':{'pid':12345,'identity':{'started':'old','command':'old'}}})
        with patch.object(m,'pid_exists',return_value=True),patch.object(m,'owns',return_value=False),patch.object(m.os,'kill') as kill:
            m.stop_keys(['tunnel'])
            kill.assert_not_called();self.assertIn('tunnel',m.load())
    def test_url_extraction(self):
        self.assertEqual(m.extract_url('https://example.trycloudflare.com','cloudflare'),'https://example.trycloudflare.com')
        self.assertIsNone(m.extract_url('https://ngrok.com/docs','ngrok'))
        self.assertEqual(m.extract_url('{"msg":"started tunnel","url":"https://example.ngrok-free.dev","addr":"http://127.0.0.1:8090"}','ngrok'),'https://example.ngrok-free.dev')
        self.assertIsNone(m.extract_url('{"url":"https://unrelated.example.com"}','ngrok'))
    def test_external_checks_exact_content_and_boundaries(self):
        url='https://example.ngrok-free.dev'
        routes={'/':'index.html','/business.html':'business.html','/presentation.html':'presentation.html','/data/workspace-settings.js':'data/workspace-settings.js','/assets/brand.svg':'assets/brand.svg'}
        calls=[]
        def response(req,timeout):
            route=req.full_url[len(url):];calls.append(route)
            self.assertEqual(req.get_header('Ngrok-skip-browser-warning'),'true')
            if route not in routes:raise HTTPError(req.full_url,404,'not found',{},None)
            r=Mock();r.__enter__=Mock(return_value=r);r.__exit__=Mock(return_value=False);r.status=200;r.geturl.return_value=req.full_url;r.read.return_value=(m.PUBLIC/routes[route]).read_bytes()
            return r
        with patch.object(m,'urlopen',side_effect=response):m.external_verify(url,'ngrok')
        self.assertIn('/.env',calls);self.assertIn('/tools/manage.py',calls)
        def mismatch(req,timeout):
            r=response(req,timeout);r.read.return_value=b'CONTINUUM but wrong page';return r
        with patch.object(m,'urlopen',side_effect=mismatch):
            with self.assertRaisesRegex(RuntimeError,'content mismatch'):m.external_verify(url,'ngrok')
    def test_auto_fallback_only_public(self):
        args=SimpleNamespace(authorise_sharing=True,allowed_mail=[],public_link=True,provider='auto')
        with patch.object(m,'resolve_executable',return_value='/test/cloudflared'),patch.object(m,'listeners',return_value=[]),patch.object(m,'load',return_value={}),patch.object(m,'start_managed') as started,patch.object(m,'verify_public_server'),patch.object(m,'launch_provider',side_effect=RuntimeError('429')) as launch,patch.object(m,'stop_keys'),patch.object(m,'run_ngrok') as fallback,patch('builtins.input',return_value='SHARE CONTINUUM'):
            m.share(args);fallback.assert_called_once();self.assertIn('8090',started.call_args.args[1]);self.assertEqual(launch.call_args.args[0],'cloudflare')
    def test_email_never_falls_back(self):
        args=SimpleNamespace(authorise_sharing=True,allowed_mail=['judge@example.com'],public_link=False,provider='auto')
        with patch.object(m,'resolve_executable',return_value='/test/cloudflared'),patch.object(m,'run_cmd',return_value='cloudflared version 2026.12.0'),patch.object(m,'listeners',return_value=[]),patch.object(m,'load',return_value={}),patch.object(m,'start_managed'),patch.object(m,'verify_public_server'),patch.object(m,'launch_provider',side_effect=RuntimeError('429')),patch.object(m,'stop_keys'),patch.object(m,'run_ngrok') as fallback,patch('builtins.input',return_value='SHARE CONTINUUM'):
            with self.assertRaisesRegex(RuntimeError,'429'):m.share(args)
            fallback.assert_not_called()
if __name__=='__main__':unittest.main()
