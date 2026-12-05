#!/usr/bin/env python3
"""MacBook launcher and explicitly authorised sharing manager; never kill unmanaged processes."""
from pathlib import Path
import argparse, getpass, json, os, re, signal, shutil, subprocess, sys, time, uuid
from urllib.parse import urlsplit
from urllib.request import Request
from urllib.request import urlopen
from urllib.error import HTTPError
from build_public import ROOT, PUBLIC, audit, settings
from configure_workspace import validate_guest
RUNTIME=ROOT.parent/'.continuum-runtime'
STATE=RUNTIME/'processes.json'
CHILDREN={}  # Popen handles: authoritative for children spawned by the current invocation.
PORTS={8000:'Private Workspace',8001:'Guest Workspace (Claude)',8080:'CONTINUUM storytelling',8090:'Isolated public static mirror (sharing only)'}
def run_cmd(args):
    try:return subprocess.run(args,text=True,capture_output=True,timeout=5).stdout
    except (OSError,subprocess.SubprocessError):return ''
def lsof_path():return shutil.which('lsof') or '/usr/sbin/lsof'
def listeners(port):
    out=run_cmd([lsof_path(),'-nP','-iTCP:'+str(port),'-sTCP:LISTEN','-Fp'])
    return sorted({int(n[1:]) for n in out.splitlines() if re.fullmatch(r'p\d+',n)})
def cwd_of(pid):
    out=run_cmd([lsof_path(),'-a','-p',str(pid),'-d','cwd','-Fn'])
    return next((n[1:] for n in out.splitlines() if n.startswith('n')),None)
def identity(pid):
    started=run_cmd(['/bin/ps','-p',str(pid),'-o','lstart=']).strip()
    command=run_cmd(['/bin/ps','-p',str(pid),'-o','command=']).strip()
    return {'started':started,'command':command} if started and command else None
def load():
    if not STATE.exists():return {}
    try:
        data=json.loads(STATE.read_text())
        if not isinstance(data,dict):raise ValueError()
        return data
    except (ValueError,OSError):raise RuntimeError('Invalid launcher state; refusing process management.')
def save(data):
    RUNTIME.mkdir(mode=0o700,exist_ok=True)
    tmp=STATE.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2)+'\n');os.chmod(tmp,0o600);tmp.replace(STATE)
def owns(record):
    if not isinstance(record,dict) or not isinstance(record.get('pid'),int) or not record.get('identity'):return False
    return identity(record['pid'])==record['identity']
def http_ok(url):
    try:
        with urlopen(url,timeout=4) as r:return r.status==200 and b'CONTINUUM' in r.read(65536)
    except (OSError,HTTPError):return False
def pid_exists(pid):
    try:os.kill(pid,0);return True
    except ProcessLookupError:return False
    except PermissionError:return True
def log_tail(record,limit=35):
    try:
        lines=Path(record['log']).read_text(errors='replace').splitlines()[-limit:]
        # Diagnostics are intentionally local; redact common token/credential log formats.
        return '\n'.join(re.sub(r'(?i)(authtoken|authorization|api[_-]?key|token)([=:]\s*|["]\s*:\s*["])[^\s,"}]+',r'\1\2[redacted]',x) for x in lines)
    except OSError:return '(no log output available)'
def failure(record,reason):
    return RuntimeError(f'{reason}\nProvider/server diagnostics ({record["log"]}):\n{log_tail(record)}')
def start_managed(key,args,port=None,env=None):
    state=load()
    previous=state.get(key)
    if previous and pid_exists(previous['pid']):
        raise RuntimeError(f'Existing {key} PID {previous["pid"]} is active or ownership is uncertain. No process stopped.')
    if port and listeners(port):raise RuntimeError(f'Port {port} is occupied; no process stopped.')
    RUNTIME.mkdir(mode=0o700,exist_ok=True)
    log=RUNTIME/(key+'-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]+'.log')
    with log.open('xb') as f:
        os.chmod(log,0o600)
        child=subprocess.Popen(args,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True,env=env)
    CHILDREN[key]=child
    record={'pid':child.pid,'log':str(log),'port':port}
    try:
        for _ in range(40):
            code=child.poll()
            if code is not None:raise failure(record,f'{key} exited with status {code}.')
            info=identity(child.pid)
            if info and (not port or (child.pid in listeners(port) and http_ok(f'http://127.0.0.1:{port}/'))):
                record['identity']=info;state[key]=record;save(state);return record
            time.sleep(.25)
        raise failure(record,f'Could not verify {key} startup; stopping only the new child.')
    except BaseException:
        if child.poll() is None:
            child.terminate()
            try:child.wait(timeout=5)
            except subprocess.TimeoutExpired:pass
        raise
def child_running(key,record):
    child=CHILDREN.get(key)
    if child is not None and child.pid==record['pid']:
        code=child.poll()
        if code is not None:raise failure(record,f'{key} exited with status {code}.')
        return True
    if not owns(record):raise failure(record,f'{key} process is no longer verified as running.')
    return True
def print_status():
    for port,label in PORTS.items():
        pids=listeners(port); print(f'{port}: {label} — '+(', '.join(f'PID {p}' for p in pids) if pids else 'no listener detected'))
    cfg=settings();print('Workspace mode: local → http://127.0.0.1:8000/');print('Remote guest Workspace: '+(cfg.get('guestUrl') or 'not configured; Launch Workspace disabled remotely'))
    state=load();t=state.get('tunnel')
    if t and owns(t):
        print('Managed remote tunnel: ACTIVE process · '+(t.get('url') or 'URL pending')+(' · verified' if t.get('verified') else ' · access not fully verified'))
    else:print('Managed remote tunnel: INACTIVE (no sharing started by launcher)')
def start():
    print_status()
    pids=listeners(8080)
    if pids:
        # Existing local server is left alone, and is never used as a tunnel origin.
        if len(pids)!=1 or cwd_of(pids[0])!=str(ROOT):
            raise RuntimeError('Port 8080 belongs to another or unverified process. No process stopped.')
        print('Reusing existing CONTINUUM local listener; launcher will not stop this unmanaged process.')
        if not http_ok('http://127.0.0.1:8080/'):print('HTTP check unavailable; port ownership was verified by working directory.')
    else:
        start_managed('local',[sys.executable,str(ROOT/'tools/serve.py'),'--mode','local','--port','8080','--instance',uuid.uuid4().hex],8080)
        print('Local website started and verified.')
    print('Opening http://127.0.0.1:8080/');subprocess.run(['/usr/bin/open','http://127.0.0.1:8080/'],check=False)
def verify_public_server():
    base='http://127.0.0.1:8090'
    for path in ['/', '/business.html','/presentation.html','/data/workspace-settings.js','/assets/brand.svg']:
        with urlopen(base+path,timeout=4) as response:
            if response.status!=200:raise RuntimeError('Public asset HTTP check failed: '+path)
            if path=='/data/workspace-settings.js' and b'"mode": "remote"' not in response.read():
                raise RuntimeError('Public server is not in remote-only mode.')
    for path in ['/README.md','/CONTENT_SOURCES.md','/HARNESS.md','/tools/manage.py','/.git/config','/.env','/data/continuum.db','/assets/generate-art.py','/tests/story.test.cjs','/assets/','/%2e%2e/continuum-genesis/README.md']:
        try:
            with urlopen(base+path,timeout=4):
                raise RuntimeError('Forbidden path was not blocked: '+path)
        except HTTPError as exc:
            if exc.code!=404:raise RuntimeError('Unexpected response for forbidden path: '+path)
    print('Public mirror HTTP boundaries verified: visitor pages accessible; private and directory paths blocked.')
def resolve_executable(name):
    return shutil.which(name) or next((str(p) for p in [Path('/opt/homebrew/bin')/name,Path('/usr/local/bin')/name] if p.is_file() and os.access(p,os.X_OK)),None)
def extract_url(text,provider):
    if provider=='cloudflare':
        matches=re.findall(r'https://[a-z0-9-]+\.trycloudflare\.com\b',text)
        return matches[-1] if matches else None
    # Use only the endpoint URL field emitted by the started tunnel, not arbitrary log/support URLs.
    for line in reversed(text.splitlines()):
        try:entry=json.loads(line)
        except (ValueError,TypeError):continue
        if not isinstance(entry,dict):continue
        candidate=entry.get('url')
        if not isinstance(candidate,str):continue
        u=urlsplit(candidate);host=u.hostname or ''
        if u.scheme=='https' and not u.username and not u.password and not u.port and not u.query and not u.fragment and u.path in ('','/') and any(host.endswith('.'+x) for x in ('ngrok-free.app','ngrok-free.dev','ngrok.app','ngrok.dev','ngrok.io')):
            return candidate.rstrip('/')
    return None
def await_url(record,provider):
    for _ in range(90):
        child_running('tunnel',record)
        text=Path(record['log']).read_text(errors='replace')
        url=extract_url(text,provider)
        if url:return url
        time.sleep(.5)
    raise failure(record,f'{provider} did not return a public HTTPS endpoint within 45 seconds.')
def external_verify(url,provider):
    # Verify exact bytes and the access boundary, not a provider landing page or unrelated site.
    root=url.rstrip('/')
    headers={'User-Agent':'CONTINUUM-Share-Verification/1.0'}
    if provider=='ngrok':headers['ngrok-skip-browser-warning']='true'
    for route,filename in [('/','index.html'),('/business.html','business.html'),('/presentation.html','presentation.html'),('/data/workspace-settings.js','data/workspace-settings.js'),('/assets/brand.svg','assets/brand.svg')]:
        req=Request(root+route,headers=headers)
        with urlopen(req,timeout=8) as response:
            if response.status!=200 or urlsplit(response.geturl()).netloc!=urlsplit(root).netloc or response.read()!=(PUBLIC/filename).read_bytes():
                raise RuntimeError(f'External content mismatch for {route}')
    for route in ['/README.md','/.env','/.git/config','/data/continuum.db','/tools/manage.py','/assets/']:
        try:
            with urlopen(Request(root+route,headers=headers),timeout=8):
                raise RuntimeError(f'External forbidden path accessible: {route}')
        except HTTPError as exc:
            if exc.code!=404:raise RuntimeError(f'External boundary check {route}: HTTP {exc.code}')
def launch_provider(provider,executable,allowed_mail=(),env=None):
    if provider=='cloudflare':
        command=[executable,'tunnel','--url','http://127.0.0.1:8090']
        for address in allowed_mail:command.extend(['--allowed-mail',address])
    else:
        command=[executable,'http','http://127.0.0.1:8090','--log=stdout','--log-format=json']
    record=start_managed('tunnel',command,env=env)
    url=await_url(record,provider)
    state=load();state['tunnel'].update(url=url,provider=provider,verified=False);save(state)
    if allowed_mail:
        print('Email-protected endpoint issued; OTP browser access must be verified by an allowed visitor. Not marked verified.')
        print('Endpoint (unverified): '+url);return
    last=None
    for _ in range(6):
        child_running('tunnel',record)
        try:external_verify(url,provider);last=None;break
        except (OSError,RuntimeError) as exc:last=exc;time.sleep(2)
    if last is not None:raise failure(record,f'External URL verification failed: {last}')
    child_running('tunnel',record)
    state=load();state['tunnel']['verified']=True;save(state)
    print(f'{provider} external website and forbidden paths verified.')
    if provider=='ngrok':print('Free ngrok endpoints may show a visitor interstitial; automated verification used the documented skip-warning header.')
    print('Shareable URL: '+url)
def prepare_ngrok():
    ngrok=resolve_executable('ngrok')
    if ngrok:return ngrok
    print('ngrok is not installed. The free HTTP endpoint requires a free ngrok account.')
    brew=resolve_executable('brew')
    if not brew or input('Install the official ngrok CLI with Homebrew now? [y/N] ').strip().lower()!='y':
        raise RuntimeError('ngrok CLI unavailable. Install using brew install ngrok; no paid plan is requested.')
    result=subprocess.run([brew,'install','ngrok'],check=False)
    ngrok=resolve_executable('ngrok')
    if result.returncode or not ngrok:raise RuntimeError('ngrok installation failed. See Homebrew output above.')
    return ngrok
def run_ngrok():
    ngrok=prepare_ngrok()
    try:launch_provider('ngrok',ngrok)
    except RuntimeError as exc:
        message=str(exc)
        print(message,file=sys.stderr,flush=True)
        stop_keys(['tunnel'])
        if not re.search(r'ERR_NGROK_4018|authtoken|authentication failed|verified account',message,re.I):raise
        print('ngrok needs a free account token. Open https://dashboard.ngrok.com/get-started/your-authtoken and copy your token.')
        token=getpass.getpass('Paste token (hidden, used only in this child process; blank cancels): ').strip()
        if not token:raise RuntimeError('ngrok authentication not configured; no external URL verified.')
        env=os.environ.copy();env['NGROK_AUTHTOKEN']=token;del token
        try:launch_provider('ngrok',ngrok,env=env)
        finally:env.pop('NGROK_AUTHTOKEN',None)
def share(args):
    if not args.authorise_sharing:raise RuntimeError('Sharing is disabled. Explicit founder authorisation required.')
    if not args.allowed_mail and not args.public_link:raise RuntimeError('Choose --public-link or one or more --allowed-mail addresses.')
    if args.allowed_mail and args.public_link:raise RuntimeError('Choose public link OR email-protected access, not both.')
    if args.allowed_mail and args.provider=='ngrok':raise RuntimeError('Email protection is Cloudflare-only; no unprotected fallback.')
    cf=resolve_executable('cloudflared')
    if args.allowed_mail:
        if not cf:raise RuntimeError('cloudflared not installed; no unprotected fallback.')
        version=run_cmd([cf,'--version']);m=re.search(r'(\d+)\.(\d+)\.(\d+)',version)
        if not m or tuple(map(int,m.groups()))<(2026,9,2):raise RuntimeError('Email protection requires cloudflared 2026.9.2 or later. No unprotected fallback.')
        for address in args.allowed_mail:
            if not re.fullmatch(r'(?:\*|[A-Za-z0-9.!#$%&\x27*+/=?^_`{|}~-]+)@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',address):raise RuntimeError('Invalid email allowlist entry.')
    data=audit(PUBLIC)
    guest=settings().get('guestUrl','')
    if guest:validate_guest(guest)
    actual=(PUBLIC/'data/workspace-settings.js').read_text()
    if json.loads(re.search(r'=\s*(\{[^}]*\})',actual).group(1)).get('guestUrl')!=guest:raise RuntimeError('Public guest configuration does not match source.')
    print(f'Checked {data["files"]} allowlisted public files. Tunnel origin is 127.0.0.1:8090 ONLY, never 8000, 8001, 8080 or 8765.')
    print('Access: '+('email-protected allowlist' if args.allowed_mail else 'ANYONE with the generated link'))
    print('Provider: '+args.provider+'; auto may use free ngrok after Cloudflare fails (public links only).')
    print('Guest Workspace URL: '+(guest or 'not configured (disabled)'))
    if input('Type SHARE CONTINUUM to authorise temporary exposure: ').strip()!='SHARE CONTINUUM':raise RuntimeError('Sharing cancelled; no exposure.')
    previous=load().get('tunnel')
    if previous and pid_exists(previous['pid']):raise RuntimeError('Existing tunnel PID is active or uncertain; no process stopped.')
    if listeners(8090):raise RuntimeError('Port 8090 is occupied; refusing to tunnel an existing service.')
    start_managed('public',[sys.executable,str(ROOT/'tools/serve.py'),'--mode','public','--port','8090','--instance',uuid.uuid4().hex],8090)
    try:
        verify_public_server()
        if args.provider!='ngrok':
            try:
                if not cf:raise RuntimeError('cloudflared not installed.')
                launch_provider('cloudflare',cf,args.allowed_mail)
                return
            except RuntimeError as exc:
                print(str(exc),file=sys.stderr,flush=True)
                stop_keys(['tunnel'])
                if args.provider!='auto' or args.allowed_mail:raise
                print('Cloudflare did not produce a verified public URL. Trying the free ngrok alternative on the same verified 8090 mirror.',flush=True)
        run_ngrok()
    except BaseException:
        stop_keys(['tunnel','public']);raise
def stop_keys(keys):
    state=load()
    for key in keys:
        rec=state.get(key)
        child=CHILDREN.get(key)
        if child is not None and (not rec or child.pid==rec['pid']):
            code=child.poll()
            if code is None:
                child.terminate()
                try:code=child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    print(f'{key}: still running; no force kill');continue
            print(f'{key}: launcher child ended (exit {code}); no further signal sent')
            CHILDREN.pop(key,None);state.pop(key,None);continue
        if not rec:continue
        if not pid_exists(rec['pid']):
            print(f'{key}: previous PID {rec["pid"]} already exited; clearing stale record, no signal sent')
            state.pop(key,None);continue
        if not owns(rec):
            print(f'{key}: active PID not proven launcher-owned; no signal sent');continue
        try:os.kill(rec['pid'],signal.SIGTERM)
        except ProcessLookupError:pass
        for _ in range(30):
            if not pid_exists(rec['pid']) or not owns(rec):break
            time.sleep(.1)
        if owns(rec):print(f'{key}: still running; retained state, no force kill')
        else:print(f'{key}: stopped launcher-owned PID {rec["pid"]}');state.pop(key,None)
    save(state)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['start','stop','status','share']);parser.add_argument('--authorise-sharing',action='store_true');parser.add_argument('--public-link',action='store_true');parser.add_argument('--provider',choices=['auto','cloudflare','ngrok'],default='auto');parser.add_argument('--allowed-mail',action='append',default=[])
    args=parser.parse_args()
    try:
        if args.action=='start':start()
        elif args.action=='status':print_status()
        elif args.action=='share':share(args)
        else:stop_keys(['tunnel','public','local']);print_status()
    except (RuntimeError,ValueError,OSError) as e:print('CONTINUUM: '+str(e),file=sys.stderr);sys.exit(1)
