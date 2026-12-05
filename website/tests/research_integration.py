from pathlib import Path
from hashlib import sha256
import re, subprocess, sys
ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT.parent/'CONTINUUM-public'
for root in [ROOT,PUBLIC]:
    home=(root/'index.html').read_text()
    impact=(root/'business.html').read_text()
    present=(root/'presentation.html').read_text()
    for term in ('628','6,157','213','81','Peter','Clinical accountability','Clinical determination','Information-only exchange','Zero substantive doctor calls','proposed extension','No WACHS documents or page images'):
        assert term in home, f'{root.name}: missing {term}'
    assert 'id="corpus-evidence"' in home and 'id="evidence-grid"' in home
    assert home.index('id="corpus-evidence"')>home.index('id="evidence-grid"')
    assert 'no mandatory call removal' in home
    for term in ('Same finish line','three-minute cap','wrong site','8–10 spoken summaries','Frozen adversarial probes','no hold time','zero substantive doctor calls removed','non-call work'):
        assert term in impact, f'{root.name}: missing {term}'
    for term in ('What did Peter discover','Can voice agents replace doctor calls','zero substantive doctor calls eligible','Fifteen concise','proposed extensions','6,157','213 MB'):
        assert term in present, f'{root.name}: missing {term}'
    assert len(re.findall(r'<details>',present))==15
    assert re.findall(r'data-start="(\d+)" data-end="(\d+)"',present)==[('0','25'),('25','45'),('45','135'),('135','160'),('160','180')]
assert sha256((ROOT/'data/evidence.json').read_bytes()).hexdigest()=='48b2dcaf6b3e8108e1bfa00e2adffb1ea4138c9eeb5b5569d0bccdd504436bc9'
assert sha256((ROOT/'data/business.js').read_bytes()).hexdigest()=='688bd3adc8284106496ed2d4b1954c5d3f5985812e8d2d2c38bb1741e536c055'
assert len([x for x in PUBLIC.rglob('*') if x.is_file()])==30
assert not any(x.suffix.lower() in {'.pdf','.webp','.png','.jpg','.jpeg','.md'} for x in PUBLIC.rglob('*') if x.is_file())
assert not any('BLUEPRINT' in x.name.upper() for x in PUBLIC.rglob('*'))
print('PASS: local/public research attribution, corpus and communication boundaries, proposed evaluation, unchanged engineering/financial source hashes and pitch timings; no corpus assets or blueprint files in public mirror.')
