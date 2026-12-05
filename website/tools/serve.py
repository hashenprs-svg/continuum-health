#!/usr/bin/env python3
"""Loopback-only, allowlisted static server. No directory listing or write routes."""
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import argparse, mimetypes, os
from urllib.parse import urlsplit, unquote
from build_public import ROOT, PUBLIC, ALLOW, audit
LOCAL_ALLOW=ALLOW|{'CONTENT_SOURCES.md'}
def allowed_request(raw,root,allow):
    try:
        u=urlsplit(raw)
        if u.scheme or u.netloc:return None
        key=unquote(u.path).lstrip('/')
        if not key:key='index.html'
        if key not in allow:return None
        candidate=root/key
        if candidate.is_symlink() or not candidate.is_file() or root.resolve() not in candidate.resolve().parents:return None
        return candidate
    except (ValueError,OSError):return None
class Handler(BaseHTTPRequestHandler):
    server_version='CONTINUUM'
    def log_message(self,*args):pass
    def send_static(self,head=False):
        p=allowed_request(self.path,self.server.root,self.server.allow)
        if not p:
            self.send_error(404,'Not found');return
        try: data=p.read_bytes()
        except OSError:self.send_error(404);return
        self.send_response(200)
        self.send_header('Content-Type',mimetypes.guess_type(str(p))[0] or 'application/octet-stream')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'none'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        if not head:self.wfile.write(data)
    def do_GET(self):self.send_static()
    def do_HEAD(self):self.send_static(True)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--mode',choices=['local','public'],required=True);parser.add_argument('--port',type=int,required=True);parser.add_argument('--instance',required=True);a=parser.parse_args()
    if (a.mode,a.port) not in [('local',8080),('public',8090)]:parser.error('Unapproved port/mode')
    root=ROOT if a.mode=='local' else PUBLIC
    if a.mode=='public':audit(root)
    os.chdir(root)
    with ThreadingHTTPServer(('127.0.0.1',a.port),Handler) as httpd:
        httpd.root=root;httpd.allow=LOCAL_ALLOW if a.mode=='local' else ALLOW
        print(f'CONTINUUM {a.mode} server: http://127.0.0.1:{a.port}/',flush=True)
        httpd.serve_forever()
