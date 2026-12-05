#!/usr/bin/env python3
"""Create an allowlisted remote-only static distribution, not a deployment."""
from pathlib import Path
import json, re, shutil, tempfile, hashlib, sys
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT.parent/'CONTINUUM-public'
STATIC=['index.html','business.html','presentation.html','styles.css','main.js','business.css','business.js','presentation.css','presentation.js',
        'data/config.js','data/business.js','data/workspace-settings.js','data/evidence.js','data/evidence.json']
ART=['brand-dark','brand','care','clinician','correction','corridor','dawn','dependency','evidence-network','favicon','fragments','hope','hospital','social','wordmark-light','wordmark']
ALLOW=set(STATIC+['assets/'+n+'.svg' for n in ART])
def settings():
    text=(ROOT/'data/workspace-settings.js').read_text()
    return json.loads(re.search(r'CONTINUUM_WORKSPACE_SETTINGS\s*=\s*(\{[^}]*\})',text).group(1))
def config_text(guest):
    return 'window.CONTINUUM_WORKSPACE_SETTINGS = '+json.dumps({'mode':'remote','guestUrl':guest},ensure_ascii=True)+';\n'
def public_evidence():
    # Select only what is used by the public evidence UI; original full report remains local.
    raw=json.loads((ROOT/'data/evidence.json').read_text())
    m=raw['measured']
    return {'generated_at':raw['generated_at'],'commit':raw['commit'],'release':'af14272','data':'Synthetic data only; reported engineering evidence, not clinical validation.',
      'measured':{'tests':{k:m['tests'][k] for k in ['passed','failed','errors']},
      'oracle':{k:m['oracle'][k] for k in ['sequences','mutations','mismatches','skipped','post_check_failures']},
      'walkthrough':{'steps_passed':m['walkthrough']['steps_passed']},
      'staged_demo':{'beats':[{'passed':b['passed']} for b in m['staged_demo']['beats']]},
      'benchmark':{'machine':m['benchmark']['machine'],'methodology':m['benchmark']['methodology'],'operations':m['benchmark']['operations']},
      'structural_counts':{k:m['structural_counts'][k] for k in ['audit_events','live_ai_calls','capture_events','packages_released','reissued','acknowledgements_preserved']}},
      'limitations':['No hospital outcomes, clinical validation or production readiness.','Reported from earlier evidence commit; not independently rerun.','No patient or clinician records included.']}
class Scan(HTMLParser):
    def __init__(self):super().__init__();self.refs=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        for k in ('href','src'):
            if k in a:self.refs.append(a[k])
def audit(path):
    path=Path(path)
    files=set()
    for p in path.rglob('*'):
        if p.is_symlink():raise ValueError(f'Symlink refused: {p.name}')
        if p.is_file():files.add(p.relative_to(path).as_posix())
        elif not p.is_dir():raise ValueError(f'Nonregular entry: {p.name}')
    if files!=ALLOW:raise ValueError(f'Unexpected/missing public files: {files^ALLOW}')
    for rel in files:
        p=path/rel;t=p.read_text()
        if re.search(r'127\.0\.0\.1:8000|localhost:8000|\/Users\/|CONTINUUM Genesis|\.venv/bin|DEMO_RUNBOOK_1\.md|CONTINUUM_ALLOW_LIVE_AI|ANTHROPIC_API_KEY',t,re.I):
            raise ValueError(f'Private operational reference in {rel}')
        if rel.endswith('.html'):
            parser=Scan();parser.feed(t)
            for ref in parser.refs:
                u=urlsplit(ref)
                if u.scheme or ref.startswith('//'):raise ValueError(f'External static reference in {rel}')
                if u.path and unquote(u.path) not in ALLOW:raise ValueError(f'Broken/unauthorised public reference {ref}')
    cfg=(path/'data/workspace-settings.js').read_text()
    if '"mode": "remote"' not in cfg:raise ValueError('Public mode must be remote')
    if "const privateUrl = null;" not in (path/'data/config.js').read_text():raise ValueError('Private URL present in public resolver')
    return {'files':len(files),'bytes':sum((path/f).stat().st_size for f in files),'sha256':{f:hashlib.sha256((path/f).read_bytes()).hexdigest() for f in sorted(files)}}
def build():
    temp=Path(tempfile.mkdtemp(prefix='continuum-public-',dir=ROOT.parent))
    try:
        for rel in ALLOW:
            src=ROOT/rel;dst=temp/rel
            if not src.is_file() or src.is_symlink():raise ValueError(f'Missing or unsafe source: {rel}')
            dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
        (temp/'data/workspace-settings.js').write_text(config_text(settings().get('guestUrl','')))
        cfg=temp/'data/config.js';cfg.write_text(cfg.read_text().replace("const privateUrl = 'http://127.0.0.1:8000/';","const privateUrl = null;"))
        ev=public_evidence();(temp/'data/evidence.json').write_text(json.dumps(ev,indent=2)+'\n')
        (temp/'data/evidence.js').write_text('window.CONTINUUM_EVIDENCE = '+json.dumps(ev,indent=2)+';\n')
        p=temp/'index.html';p.write_text(p.read_text().replace('<a href="CONTENT_SOURCES.md">Content sources</a>','<span>Source: Team AJAX proposal, strategy and reported engineering evidence</span>').replace('Read the original evidence report','Read the public evidence summary'))
        p=temp/'presentation.html';s=p.read_text()
        # Retain public presenter controls, slides, Q&A and narrated fallback; exclude private commands and case particulars.
        s=re.sub(r'<h3>Rehearsal checklist</h3>.*?<button type="button" id="setup-demo-notes"', '<h3>Presenter checklist</h3><p>Use only the independently authorised guest Workspace. If it is unavailable, use the clearly labelled presentation illustration.</p><button type="button" id="setup-demo-notes"',s,flags=re.S)
        s=re.sub(r'<p class="notice">Synthetic data only\. Run commands.*?<ol class="runbook">','<p class="notice">Public presentation · synthetic data only. Do not request access to the private judging instance.</p><ol class="runbook">',s,flags=re.S)
        s=re.sub(r'Enter the synthetic runbook value <code>.*?</code>\.','Show the reviewed fictional value.',s)
        s=re.sub(r'Correct ondansetron quantity from 4 mg to 8 mg, Submit as reviewed\.', 'Show a reviewed fictional quantity correction.',s)
        s=re.sub(r'<h3>Offline / browser fallback</h3>.*?</dialog>', '<h3>Offline fallback</h3><p>Narrate the clearly labelled illustration: one correction, two dependent versions, preserved coordinator acknowledgement and one outstanding acknowledgement. Do not describe this as a live demonstration.</p></dialog>',s,flags=re.S)
        s=s.replace('DEMO_RUNBOOK_1.md','reported demonstration runbook').replace('project CHALLENGE.md, BUSINESS_EVIDENCE.md and ASSUMPTIONS.md','reported project evidence')
        p.write_text(s)
        result=audit(temp)
        if PUBLIC.exists():
            # Replace only an earlier valid generated distribution, never an arbitrary directory.
            audit(PUBLIC)
            old=Path(tempfile.mkdtemp(prefix='continuum-public-previous-',dir=ROOT.parent))
            old.rmdir();PUBLIC.rename(old)
            try:temp.rename(PUBLIC)
            except Exception:old.rename(PUBLIC);raise
            shutil.rmtree(old)
        else:temp.rename(PUBLIC)
        (ROOT/'PUBLIC_MANIFEST.json').write_text(json.dumps(result,indent=2)+'\n')
        print(f"Public distribution: {PUBLIC} · {result['files']} files · {result['bytes']:,} bytes")
    finally:
        if temp.exists():shutil.rmtree(temp)
if __name__=='__main__':
    if '--audit' in sys.argv:print(json.dumps({k:v for k,v in audit(PUBLIC).items() if k!='sha256'}))
    else:build()
