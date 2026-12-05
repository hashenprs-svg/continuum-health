import sys, unittest
from pathlib import Path
from unittest.mock import patch, Mock
from urllib.error import HTTPError,URLError
from email.message import Message
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import fix_guest_access as fix
URL='https://example-tunnel.trycloudflare.com'
def challenge(code=401,realm=True):
    h=Message()
    if realm:h['WWW-Authenticate']='Basic realm="CONTINUUM Team AJAX"'
    return HTTPError(URL,code,'mock',h,None)
class ReadyTests(unittest.TestCase):
    def test_dns_and_edge_delay_then_ready(self):
        with patch.object(fix.manage,'child_running'),patch.object(fix,'build_opener') as op,patch.object(fix.time,'sleep'):
            op.return_value.open.side_effect=[URLError('DNS pending'),challenge(530,False),challenge()]
            fix.wait_ready(URL,{},seconds=30);self.assertEqual(op.return_value.open.call_count,3)
    def test_wrong_401_fails_closed(self):
        with patch.object(fix.manage,'child_running'),patch.object(fix,'build_opener') as op:
            op.return_value.open.side_effect=challenge(401,False)
            with self.assertRaisesRegex(RuntimeError,'Unexpected external access boundary'):fix.wait_ready(URL,{})
    def test_unauthenticated_200_fails_closed(self):
        with patch.object(fix.manage,'child_running'),patch.object(fix,'build_opener') as op:
            op.return_value.open.return_value.__enter__=Mock(return_value=Mock());op.return_value.open.return_value.__exit__=Mock(return_value=False)
            with self.assertRaisesRegex(RuntimeError,'unauthenticated content'):fix.wait_ready(URL,{})
    def test_timeout_is_pending_not_success(self):
        with self.assertRaises(fix.EndpointPending):fix.wait_ready(URL,{},seconds=0)
if __name__=='__main__':unittest.main()
