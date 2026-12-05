#!/usr/bin/env python3
"""Recover Release 3 guest ONLY. Never touch the public landing tunnel or judging process."""
import argparse,json,os,re,subprocess,sys,time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen,Request
from configure_workspace import set_guest,validate_guest
import manage

RELEASE=manage.ROOT.parent
ORIGIN='http://127.0.0.1:8001'
GUEST_DIR=manage.RUNTIME/'r3-guest-sandboxes'
EMAIL=re.compile(r'^[A-Za-z0-9.!#$%&\x27*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')
LIMITS={'per_sandbox_per_minute':240,'per_address_per_minute':600,'starts_per_address_per_10_minutes':6,'starts_per_minute_overall':30,'body_bytes':65536,'source_chars':6000,'sources_per_sandbox':20,'block_revisions_per_sandbox':300,'ttl_minutes':45,'max_sandboxes':40}

def verify_local_guest():
    with urlopen(ORIGIN+'/api/guest/status',timeout=5) as r:
        j=json.load(r)
        if r.status!=200 or j.get('guest_mode') is not True or j.get('live_ai') is not False or j.get('has_sandbox') is not False or 'synthetic data only' not in str(j.get('notice','')).lower():
            raise RuntimeError('Not a fresh synthetic guest instance with live AI disabled.')
        if any(j.get('limits',{}).get(k)!=v for k,v in LIMITS.items()):raise RuntimeError('Unexpected guest limits; refusing external sharing.')
        if not r.headers.get('Content-Security-Policy') or r.headers.get('Cache-Control')!='no-store':
            raise RuntimeError('Guest security headers missing.')
        if not any('continuum_csrf=' in c and 'secure' in c.lower() and 'samesite=strict' in c.lower() for c in r.headers.get_all('Set-Cookie',[])):
            raise RuntimeError('Guest secure CSRF cookie missing.')
    for route in ['/api/cases','/api/me']:
        try:
            with urlopen(ORIGIN+route,timeout=5):raise RuntimeError('Guest route accessible without sandbox: '+route)
        except HTTPError as e:
            if e.code!=401:raise RuntimeError('Guest authentication gate returned unexpected HTTP status: '+str(e.code))
    request=Request(ORIGIN+'/api/guest/start',data=b'{}',headers={'Content-Type':'application/json'},method='POST')
    try:
        with urlopen(request,timeout=5):raise RuntimeError('Guest start accepted without CSRF.')
    except HTTPError as e:
        if e.code!=403:raise RuntimeError('CSRF guard returned unexpected HTTP status: '+str(e.code))
    print('Guest boundary verified: synthetic-only, live AI disabled, exact limits, Secure cookies, CSRF and anonymous API rejection.',flush=True)

def env_for_guest():
    e=os.environ.copy()
    for name in ('ANTHROPIC_API_KEY','CONTINUUM_ALLOW_LIVE_AI','OPENAI_API_KEY','CONTINUUM_GUEST_DIR','CONTINUUM_DB','CONTINUUM_GUEST_TTL_MINUTES','CONTINUUM_GUEST_MAX'):
        e.pop(name,None)
    e.update(CONTINUUM_GUEST_DIR=str(GUEST_DIR),CONTINUUM_DB=str(RELEASE/'data'/'continuum.db'),CONTINUUM_GUEST_SECURE='1',CONTINUUM_GUEST_TTL_MINUTES='45',CONTINUUM_GUEST_MAX='40',
             PYTHONDONTWRITEBYTECODE='1',PIP_NO_INDEX='1',PIP_DISABLE_PIP_VERSION_CHECK='1',PATH='/opt/homebrew/bin:'+e.get('PATH',''))
    return e

def verify_source():
    for f in ('run_guest.sh','run_guest_tunnel.sh','data/continuum.db','.venv/bin/python'):
        if not (RELEASE/f).is_file():raise RuntimeError('Missing existing Release 3 dependency or file: '+f)
    result=subprocess.run([str(RELEASE/'.venv/bin/python'),'-B','-m','pip','check'],cwd=RELEASE,env=env_for_guest(),check=False)
    if result.returncode:raise RuntimeError('Existing guest dependencies failed pip check; no install attempted.')
    cf=manage.resolve_executable('cloudflared')
    if not cf:raise RuntimeError('Existing Cloudflare executable not found; no install attempted.')
    version=manage.run_cmd([cf,'--version'])
    m=re.search(r'(\d+)\.(\d+)\.(\d+)',version)
    if not m or tuple(map(int,m.groups()))<(2026,9,2):raise RuntimeError('Existing cloudflared does not support protected Quick Tunnels.')
    manage.audit(manage.PUBLIC)

def start_guest():
    pids=manage.listeners(8001)
    if pids:
        record=manage.load().get('guest')
        if not record or pids!=[record['pid']] or not manage.owns(record):
            raise RuntimeError('Port 8001 occupied by an unverified process; refusing to expose or stop it.')
        verify_local_guest();return False
    GUEST_DIR.mkdir(parents=True,mode=0o700,exist_ok=True)
    manage.start_managed('guest',['/bin/bash',str(RELEASE/'run_guest.sh')],8001,env=env_for_guest())
    verify_local_guest();return True

def start_tunnel(emails):
    if not emails or not all(EMAIL.fullmatch(a) and "*" not in a for a in emails):
        raise RuntimeError('Provide exact invited addresses, including your own for external verification (no wildcard address).')
    old=manage.load().get('guest_tunnel')
    if old and manage.pid_exists(old['pid']):
        raise RuntimeError('A previous guest tunnel process is still active or unverified; no existing process stopped.')
    record=manage.start_managed('guest_tunnel',['/bin/bash',str(RELEASE/'run_guest_tunnel.sh'),*emails],env=env_for_guest())
    for _ in range(90):
        manage.child_running('guest_tunnel',record)
        url=manage.extract_url(Path(record['log']).read_text(errors='replace'),'cloudflare')
        if url:
            state=manage.load();state['guest_tunnel'].update(url=url,provider='cloudflare',verified=False,access='email_allowlist');manage.save(state)
            return url
        time.sleep(.5)
    raise manage.failure(record,'No protected HTTPS endpoint issued within 45 seconds.')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--invite',action='append',default=[]);a=parser.parse_args()
    verify_source()
    saved_invites=manage.RUNTIME/'guest-invites.json'
    if a.invite:
        emails=a.invite
    elif saved_invites.is_file():
        emails=json.loads(saved_invites.read_text())
        if not isinstance(emails,list) or not all(isinstance(x,str) for x in emails):
            raise RuntimeError('Invalid private invite configuration.')
        print(f'Using {len(emails)} previously authorised exact guest email addresses.',flush=True)
    else:
        emails=input('Invited email addresses (comma separated; include your own for OTP verification): ').split(',')
    emails=[x.strip() for x in emails if x.strip()]
    if not emails or not all(EMAIL.fullmatch(x) and "*" not in x for x in emails):raise RuntimeError('At least one exact invited email address is required.')
    configured=manage.settings().get('guestUrl')
    if configured:
        previous=manage.load().get('guest_tunnel')
        if not previous or not previous.get('url') or validate_guest(previous['url'])!=validate_guest(configured):
            raise RuntimeError('Existing guest URL is not from this recovery launcher; refusing to replace it.')
        if manage.pid_exists(previous['pid']):
            raise RuntimeError('Existing guest tunnel may still be active; verify the existing endpoint, no processes stopped.')
        set_guest('')  # known dead previous tunnel only; fail closed while recovering
    try:
        start_guest()
        url=start_tunnel(emails)
    except BaseException:
        # Clean up only processes created by this invocation, never an existing guest or landing service.
        keys=[k for k in ['guest_tunnel','guest'] if k in manage.CHILDREN]
        manage.stop_keys(keys);raise
    print('\nProtected guest endpoint issued (NOT YET VERIFIED): '+url,flush=True)
    print('Complete OTP using an invited address, then start a staged sandbox and sign in as a simulated referrer. Verify guest status and demo. The public Launch Workspace button remains disabled until external verification.',flush=True)
    print('Keep this URL for the verification step; the detached guest server and tunnel will continue running. Never share port 8000.',flush=True)

if __name__=='__main__':
    try:main()
    except (RuntimeError,ValueError,OSError) as e:print('CONTINUUM GUEST: '+str(e),file=sys.stderr);sys.exit(1)
