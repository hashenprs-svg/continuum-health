from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit,unquote
import xml.etree.ElementTree as ET, json, hashlib, re
ROOT=Path(__file__).resolve().parents[1]
class Page(HTMLParser):
 def __init__(self): super().__init__(); self.ids=[]; self.refs=[]; self.images=[]; self.forms=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if 'id' in a:self.ids.append(a['id'])
  for k in ('href','src'):
   if k in a:self.refs.append(a[k])
  if tag=='img': self.images.append(a)
  if tag in ('input','select','textarea'): self.forms.append(a)
pages={}
for p in ROOT.glob('*.html'):
 parser=Page();parser.feed(p.read_text());pages[p.name]=parser
 assert len(parser.ids)==len(set(parser.ids)),f'duplicate ids {p.name}'
 for img in parser.images:assert 'alt' in img,f'missing image alt {p.name}'
for name,page in pages.items():
 for ref in page.refs:
  u=urlsplit(ref)
  if u.scheme or ref.startswith('//'):continue
  target=ROOT/unquote(u.path or name)
  assert target.exists(),f'{name} broken {ref}'
  if u.fragment and target.name in pages:assert u.fragment in pages[target.name].ids,f'{name} missing anchor {ref}'
assert all(i in pages['index.html'].ids for i in 'silence mechanism revelation journey missing butterfly accountability evidence business economics finance adoption beyond closing rubric'.split())
for p in (ROOT/'assets').glob('*.svg'):ET.parse(p)
for p in ROOT.glob('*.css'):
 for x in re.findall(r"url\(['\"]?([^)'\"]+)",p.read_text()):
  if not urlsplit(x).scheme:assert (p.parent/x).exists(),f'Missing CSS asset {x}'
m=json.loads((ROOT/'data/evidence.json').read_text())['measured']
assert (m['tests']['passed'],m['tests']['failed'],m['oracle']['sequences'],m['oracle']['mutations'],m['oracle']['mismatches'],m['structural_counts']['audit_events'])==(89,0,200,2077,0,146)
assert [v['median_ms'] for v in m['benchmark']['operations'].values()]==[.68,1.95,6.24]
print(f'PASS: {len(pages)} pages, all local links/anchors, unique IDs, image alt attributes, 14 chapters + rubric, SVG XML, CSS asset references and authoritative evidence values')
