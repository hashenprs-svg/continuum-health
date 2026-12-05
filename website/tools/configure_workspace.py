#!/usr/bin/env python3
"""Set an explicitly authorised guest HTTPS URL without rebuilding the site."""
from pathlib import Path
import argparse,json,re,ipaddress
from urllib.parse import urlsplit,urlunsplit
from build_public import ROOT,PUBLIC,config_text,audit
def validate_guest(value):
    u=urlsplit(value)
    host=(u.hostname or '').lower().rstrip('.')
    if u.scheme!='https' or u.username or u.password or u.query or u.fragment or u.port or not '.' in host or ':' in host:
        raise ValueError('Provide a public HTTPS hostname (no embedded credentials, port, query or fragment).')
    try:ipaddress.ip_address(host)
    except ValueError:pass
    else:raise ValueError('Literal IP addresses are not permitted.')
    if re.match(r'^\d+(?:\.\d+)*$',host) or not re.fullmatch(r'[a-z0-9.-]+',host) or any(host.endswith('.'+s) for s in ['localhost','local','internal','test','invalid','home','lan','onion']):
        raise ValueError('Private, local or invalid hostnames are not allowed.')
    return urlunsplit(('https',host,u.path or '/','',''))
def write_atomic(path,t):
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(t);tmp.replace(path)
def set_guest(value):
    if PUBLIC.exists():audit(PUBLIC)
    write_atomic(ROOT/'data/workspace-settings.js','window.CONTINUUM_WORKSPACE_SETTINGS = '+json.dumps({'mode':'auto','guestUrl':value})+';\n')
    if PUBLIC.exists():
        write_atomic(PUBLIC/'data/workspace-settings.js',config_text(value));audit(PUBLIC)
    print('Guest Workspace: '+(value or 'not configured (remote Launch Workspace disabled)'))
    print('Private Workspace remains local only. No tunnel started.')
if __name__=='__main__':
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group();g.add_argument('--guest-url');g.add_argument('--clear',action='store_true')
    a=p.parse_args()
    try:
        if a.clear:set_guest('')
        else:
            value=a.guest_url or input('Enter independently authorised guest Workspace HTTPS URL (blank cancels): ').strip()
            if not value:raise SystemExit('No change.')
            set_guest(validate_guest(value))
    except ValueError as e:p.error(str(e))
