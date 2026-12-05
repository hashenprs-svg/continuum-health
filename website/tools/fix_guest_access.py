#!/usr/bin/env python3
"""One-command fallback for the documented protected Quick Tunnel session-expiry bug."""
import base64, http.cookiejar, json, os, secrets, sys, time
from urllib.request import Request,build_opener,HTTPCookieProcessor,HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
import manage, recover_guest, guest_gateway
from configure_workspace import set_guest

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kw):return None

def client(root,email,password):
    jar=http.cookiejar.CookieJar();opener=build_opener(HTTPCookieProcessor(jar),NoRedirect())
    auth='Basic '+base64.b64encode(f'{email}:{password}'.encode()).decode()
    def call(path,body=None,expected=200):
        headers={'Authorization':auth,'Accept':'application/json','User-Agent':'CONTINUUM-Guest-Verification/1.0'}
        if body is not None:
            headers.update({'Content-Type':'application/json','Origin':root,'X-CSRF-Token':next((c.value for c in jar if c.name=='continuum_csrf'),'')})
        req=Request(root+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
        try:
            with opener.open(req,timeout=12) as r:
                if r.status!=expected:raise RuntimeError(f'Unexpected HTTP {r.status} for {path}')
                return json.load(r)
        except HTTPError as e:
            if e.code==expected:return json.loads(e.read())
            raise RuntimeError(f'HTTP {e.code} for {path}') from None
    return call

def reject_unauth(root):
    for path,body in [('/',None),('/api/guest/status',None),('/api/guest/start',b'{}')]:
        try:
            r=build_opener(NoRedirect()).open(Request(root+path,data=body),timeout=10);r.close();raise RuntimeError('Unauthorised access accepted: '+path)
        except HTTPError as e:
            if e.code!=401 or 'CONTINUUM Team AJAX' not in e.headers.get('WWW-Authenticate',''):raise RuntimeError(f'Wrong access boundary for {path}: HTTP {e.code}')

class EndpointPending(RuntimeError):
    pass

def wait_ready(root,record,seconds=240):
    """Wait for the assigned DNS hostname AND the exact gateway challenge.
    Do not send credentials or create sandboxes until the anonymous gate is proven.
    """
    u=urlsplit(root)
    if u.scheme!='https' or not u.hostname or not u.hostname.endswith('.trycloudflare.com') or u.username or u.password or u.port or u.query or u.fragment or u.path not in ('','/'):
        raise RuntimeError('Unexpected gateway tunnel URL')
    deadline=time.monotonic()+seconds;last='not yet reachable';next_report=0
    while time.monotonic()<deadline:
        manage.child_running('guest_gateway_tunnel',record)
        try:
            with build_opener(NoRedirect()).open(Request(root+'/',headers={'User-Agent':'CONTINUUM-Guest-Verification/1.0'}),timeout=8) as response:
                raise RuntimeError('External endpoint served unauthenticated content; refusing to publish')
        except HTTPError as e:
            if e.code==401 and 'CONTINUUM Team AJAX' in e.headers.get('WWW-Authenticate',''):
                print('External DNS, HTTPS and exact invite-only challenge verified.',flush=True);return
            if e.code not in (404,408,425,429,500,502,503,504,520,521,522,523,524,525,526,530):
                raise RuntimeError(f'Unexpected external access boundary: HTTP {e.code}') from None
            last=f'edge HTTP {e.code}'
        except (URLError,TimeoutError,OSError) as e:last=str(e)
        now=time.monotonic()
        if now>=next_report:
            print(f'Waiting for Cloudflare hostname/edge readiness ({max(0,int(deadline-now))}s remaining): {last}',flush=True);next_report=now+15
        time.sleep(min(5,max(0,deadline-now)))
    raise EndpointPending('Cloudflare hostname/edge is still pending: '+last)

def verify(root,creds):
    reject_unauth(root)
    # Bad credentials must be rejected by the gateway, not passed to the app.
    wrong='Basic '+base64.b64encode(b'not-invited@example.invalid:wrong-password').decode()
    try:
        with build_opener(NoRedirect()).open(Request(root+'/api/guest/status',headers={'Authorization':wrong}),timeout=10):raise RuntimeError('Invalid invite accepted')
    except HTTPError as e:
        if e.code!=401 or 'CONTINUUM Team AJAX' not in e.headers.get('WWW-Authenticate',''):raise RuntimeError('Unexpected invalid-invite response')
    visitors=[]
    try:
        for index,(email,password) in enumerate(list(creds.items())[:2]):
            call=client(root,email,password)
            st=call('/api/guest/status')
            if not st['guest_mode'] or st['live_ai'] or st['has_sandbox']:raise RuntimeError('Unexpected fresh guest mode status')
            if not all(st['limits'].get(k)==v for k,v in recover_guest.LIMITS.items()):raise RuntimeError('Guest limits changed')
            # Wait longer than the Cloudflare protected-session regression before starting.
            if not visitors:time.sleep(7)
            if not call('/api/guest/start',{'staged':index==0})['has_sandbox']:raise RuntimeError('Sandbox creation returned no sandbox')
            visitors.append(call)
            call('/api/login',{'user_id':'u_referrer'});call('/api/me')
        ids=[c('/api/cases')[0]['id'] for c in visitors]
        if len(ids)==2:
            if ids[0]==ids[1]:raise RuntimeError('Distinct guest sandboxes expected')
            visitors[0]('/api/cases/'+ids[1],expected=404)
            visitors[1]('/api/cases/'+ids[0],expected=404)
        for c,i in zip(visitors,ids):c('/api/cases/'+i+'/packages');c('/api/cases/'+i+'/audit')
    finally:
        for c in visitors:
            try:c('/api/guest/end',{})
            except Exception:pass

def credentials():
    invited=json.loads((manage.RUNTIME/'guest-invites.json').read_text())
    if len(set(invited))<2 or not all(recover_guest.EMAIL.fullmatch(x) and '*' not in x for x in invited):raise RuntimeError('Invalid exact invite list')
    path=guest_gateway.CREDENTIALS
    if path.exists():
        if path.stat().st_mode&0o077:raise RuntimeError('Credentials file permissions are not private.')
        existing=json.loads(path.read_text())
        if set(existing)=={x.lower() for x in invited}:return existing
        raise RuntimeError('Invite list changed; refusing silent credential changes.')
    data={x.lower():secrets.token_urlsafe(32) for x in invited}
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:json.dump(data,f)
    return data

def main():
    recover_guest.verify_source();recover_guest.start_guest()
    creds=credentials();cf=manage.resolve_executable('cloudflared')
    state=manage.load();g=state.get('guest_gateway');t=state.get('guest_gateway_tunnel')
    try:
        if g and manage.owns(g) and manage.listeners(guest_gateway.PORT)==[g['pid']]:pass
        else:
            if manage.listeners(guest_gateway.PORT):raise RuntimeError('Gateway port occupied; no process stopped.')
            g=manage.start_managed('guest_gateway',[sys.executable,'-B',str(manage.ROOT/'tools/guest_gateway.py')])
            for _ in range(40):
                manage.child_running('guest_gateway',g)
                if manage.listeners(guest_gateway.PORT)==[g['pid']]:break
                time.sleep(.25)
            else:raise RuntimeError('Gateway did not bind expected loopback port.')
        reject_unauth(f'http://127.0.0.1:{guest_gateway.PORT}')
        if t and manage.owns(t) and t.get('url'):url=t['url']
        else:
            t=manage.start_managed('guest_gateway_tunnel',[cf,'tunnel','--url',f'http://127.0.0.1:{guest_gateway.PORT}'])
            for _ in range(90):
                manage.child_running('guest_gateway_tunnel',t)
                url=manage.extract_url(open(t['log']).read(),'cloudflare')
                if url:break
                time.sleep(.5)
            else:raise manage.failure(t,'Gateway tunnel URL unavailable.')
            state=manage.load();state['guest_gateway_tunnel'].update(url=url,verified=False,access='individual_invite_passwords');manage.save(state)
        print('Cloudflare issued a candidate hostname (not yet shareable): '+url,flush=True)
        wait_ready(url,t)
        print('Testing ordinary and staged sandboxes using two invited accounts...',flush=True)
        verify(url,creds)
        set_guest(url+'/');state=manage.load();state['guest_gateway_tunnel']['verified']=True;manage.save(state)
        print('\nVERIFIED GUEST URL: '+url+'\nThe public Launch Workspace button is updated. Guest isolation, staged and ordinary sandbox starts, sign-in, packages, audit and cross-sandbox rejection verified.\nSend each teammate ONLY their own password privately. Do not post all passwords together.\n',flush=True)
        for email,password in creds.items():print(email+' : '+password)
    except EndpointPending as e:
        # The local gateway already denied anonymous requests. Keep the pending tunnel alive
        # and reuse it on the next invocation, rather than repeatedly discarding DNS names.
        print(str(e)+'\nPending protected gateway and tunnel kept running. Re-run the same command to resume verification. Public link is unchanged.',file=sys.stderr,flush=True)
        print(manage.log_tail(t,12),file=sys.stderr);sys.exit(2)
    except BaseException:
        manage.stop_keys([k for k in ('guest_gateway_tunnel','guest_gateway') if k in manage.CHILDREN]);raise
if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,ValueError,AssertionError) as e:print('CONTINUUM GUEST FIX: '+str(e),file=sys.stderr);sys.exit(1)
