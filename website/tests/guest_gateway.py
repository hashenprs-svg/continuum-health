import base64, io, sys, unittest
from pathlib import Path
from unittest.mock import Mock, patch
from email.message import Message
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from guest_gateway import Gateway, authorised, allowed_path, FailureLimiter

class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.creds={'guest@example.com':'a'*43,'another@example.com':'b'*43}
    def auth(self,email,password):return 'Basic '+base64.b64encode(f'{email}:{password}'.encode()).decode()
    def test_exact_invites(self):
        self.assertTrue(authorised(self.auth('guest@example.com','a'*43),self.creds))
        for email,pw in [('guest@example.com','b'*43),('stranger@example.com','a'*43),('guest@example.com','')]:
            self.assertFalse(authorised(self.auth(email,pw),self.creds))
        for bad in ['', 'Basic !!!!','Bearer abc']:self.assertFalse(authorised(bad,self.creds))
    def test_route_scope(self):
        for p in ['/','/api/guest/start','/static/app.js','/api/cases?x=foo']:self.assertTrue(allowed_path(p))
        for p in ['/.env','/data/continuum.db','/openapi.json','/static/../data/db','/static/%2e%2e/data/db','//127.0.0.1:8000/','http://localhost:8000/']:self.assertFalse(allowed_path(p))
    def handler(self,auth=None):
        h=Gateway.__new__(Gateway);h.server=Mock();h.server.credentials=self.creds;h.server.limiter=FailureLimiter();h.headers=Message();h.headers['Host']='example.trycloudflare.com';h.headers['Origin']='https://example.trycloudflare.com';h.headers['Cookie']='continuum_csrf=sample';h.headers['X-CSRF-Token']='sample';h.headers['Content-Type']='application/json';h.headers['Content-Length']='15';h.headers['CF-Connecting-IP']='192.0.2.1'
        if auth:h.headers['Authorization']=auth
        h.command='POST';h.path='/api/guest/start';h.connection=Mock();h.rfile=io.BytesIO(b'{"staged":true}');h.wfile=io.BytesIO();h.reply=Mock();h.send_response=Mock();h.send_header=Mock();h.end_headers=Mock();return h
    def test_unauth_never_forwards(self):
        h=self.handler()
        with patch('guest_gateway.http.client.HTTPConnection') as upstream:h.dispatch();upstream.assert_not_called()
        h.reply.assert_called_once();self.assertEqual(h.reply.call_args.args[0],401)
    def test_proxy_preserves_csrf_headers_and_cookies_without_password(self):
        h=self.handler(self.auth('guest@example.com','a'*43))
        h.headers.replace_header('Content-Length','15');h.rfile=io.BytesIO(b'{"staged":true} ')
        with patch('guest_gateway.http.client.HTTPConnection') as upstream:
            r=upstream.return_value.getresponse.return_value;r.status=200;r.read.return_value=b'{}';r.getheaders.return_value=[('Set-Cookie','continuum_guest=sample; Secure; HttpOnly; SameSite=strict'),('Set-Cookie','continuum_csrf=sample; Secure; SameSite=strict')]
            h.dispatch();upstream.assert_called_once_with('127.0.0.1',8001,timeout=20)
            req=upstream.return_value.request.call_args;headers=req.kwargs['headers'];self.assertNotIn('Authorization',headers);self.assertEqual(headers['X-CSRF-Token'],'sample');self.assertEqual(headers['X-Forwarded-Proto'],'https');self.assertEqual(headers['Cookie'],'continuum_csrf=sample')
            self.assertEqual(sum(c.args[0]=='Set-Cookie' for c in h.send_header.call_args_list),2)
    def test_throttle(self):
        f=FailureLimiter();self.assertFalse(any(f.limited() for _ in range(120)));self.assertTrue(f.limited())
if __name__=='__main__':unittest.main()
