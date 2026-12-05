import sys,unittest,io,json
from pathlib import Path
from unittest.mock import patch,Mock
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import recover_guest as g
class GuestRecovery(unittest.TestCase):
 def test_environment_isolation(self):
  with patch.dict('os.environ',{'ANTHROPIC_API_KEY':'dummy','CONTINUUM_ALLOW_LIVE_AI':'1','OPENAI_API_KEY':'dummy','CONTINUUM_DB':'bad','CONTINUUM_GUEST_MAX':'900'}):
   e=g.env_for_guest()
  self.assertNotIn('ANTHROPIC_API_KEY',e);self.assertNotIn('CONTINUUM_ALLOW_LIVE_AI',e);self.assertNotIn('OPENAI_API_KEY',e)
  self.assertEqual(e['PIP_NO_INDEX'],'1');self.assertEqual(e['CONTINUUM_GUEST_SECURE'],'1')
  self.assertEqual(e['CONTINUUM_GUEST_MAX'],'40')
  self.assertNotEqual(e['CONTINUUM_GUEST_DIR'],e['CONTINUUM_DB'])
 def test_unowned_port_refused(self):
  with patch.object(g.manage,'listeners',return_value=[123]),patch.object(g.manage,'load',return_value={}),patch.object(g.manage,'start_managed') as start:
   with self.assertRaisesRegex(RuntimeError,'unverified process'):g.start_guest()
   start.assert_not_called()
 def test_invalid_invite_refused(self):
  with patch.object(g.manage,'start_managed') as start:
   with self.assertRaisesRegex(RuntimeError,'invited addresses'):g.start_tunnel(['*@example.com'])
   start.assert_not_called()
 def test_verified_guest_status(self):
  def fake(req,timeout):
   url=req if isinstance(req,str) else req.full_url
   self.assertTrue(url.startswith('http://127.0.0.1:8001/'))
   if url.endswith('/api/guest/status'):
    r=Mock();r.__enter__=Mock(return_value=r);r.__exit__=Mock(return_value=False);r.status=200
    r.read.return_value=json.dumps({'guest_mode':True,'has_sandbox':False,'live_ai':False,'notice':'Synthetic data only','limits':g.LIMITS}).encode()
    r.headers={'Content-Security-Policy':'default-src self','Cache-Control':'no-store'}
    from email.message import Message
    r.headers=Message();r.headers['Content-Security-Policy']='default-src self';r.headers['Cache-Control']='no-store';r.headers['Set-Cookie']='continuum_csrf=x; Secure; SameSite=Strict'
    return r
   raise HTTPError(url,403 if url.endswith('/start') else 401,'blocked',{},None)
  with patch.object(g,'urlopen',side_effect=fake):g.verify_local_guest()
if __name__=='__main__':unittest.main()
