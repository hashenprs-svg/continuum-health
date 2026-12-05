import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from build_public import PUBLIC,ALLOW,audit
from serve import allowed_request
from configure_workspace import validate_guest
class PublicBoundary(unittest.TestCase):
 def test_audit(self):self.assertEqual(audit(PUBLIC)['files'],30)
 def test_allowed(self):
  for path in ['/','/business.html','/presentation.html','/data/workspace-settings.js','/assets/brand.svg']:
   self.assertTrue(allowed_request(path,PUBLIC,ALLOW),path)
 def test_forbidden(self):
  for path in ['/README.md','/CONTENT_SOURCES.md','/HARNESS.md','/tests/story.test.cjs','/tools/serve.py','/.git/config','/.env','/data/continuum.db','/assets/generate-art.py','/assets/','/../continuum-genesis/README.md','/%2e%2e/continuum-genesis/README.md','/assets/%2e%2e/%2e%2e/.env','https://other.example/','/data/config.js/']:
   self.assertIsNone(allowed_request(path,PUBLIC,ALLOW),path)
 def test_urls(self):
  self.assertEqual(validate_guest('https://guest.example.com'),'https://guest.example.com/')
  for url in ['http://guest.example.com','https://127.0.0.1','https://10.0.0.1','https://localhost','https://host.internal','https://[::1]','https://user:pass@guest.example.com','https://guest.example.com/?token=secret']:
   with self.assertRaises(ValueError):validate_guest(url)
if __name__=='__main__':unittest.main()
