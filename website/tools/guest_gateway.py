#!/usr/bin/env python3
"""Temporary invite-only HTTPS tunnel origin. Proxies ONLY existing guest :8001.
Cloudflare's protected Quick Tunnel broker currently expires sessions prematurely.
No application changes, no credential logging, no filesystem routes.
"""
import base64, hashlib, hmac, http.client, ipaddress, json, os, re, threading, time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

PORT=8101
ORIGIN_PORT=8001
CREDENTIALS=Path(__file__).resolve().parents[2]/'.continuum-runtime'/'guest-gateway-credentials.json'
MAX_BODY=65536

def authorised(header, credentials):
    try:
        scheme, encoded=header.split(' ',1)
        if scheme.lower()!='basic' or len(encoded)>1024:return False
        email,password=base64.b64decode(encoded,validate=True).decode('utf-8').split(':',1)
        expected=credentials.get(email.lower())
        return expected is not None and hmac.compare_digest(hashlib.sha256(password.encode()).digest(),hashlib.sha256(expected.encode()).digest())
    except (ValueError,UnicodeError,AttributeError):return False

def allowed_path(path):
    try:p=urlsplit(path)
    except ValueError:return False
    return not p.scheme and not p.netloc and not p.fragment and not path.startswith('//') and (p.path=='/' or p.path=='/favicon.ico' or p.path.startswith(('/api/','/static/'))) and not re.search(r'(?i)(?:\.\.|%2e|%2f|%5c|\\)',p.path)

class FailureLimiter:
    def __init__(self):self.lock=threading.Lock();self.failures=deque()
    def limited(self):
        with self.lock:
            now=time.monotonic()
            while self.failures and self.failures[0]<now-60:self.failures.popleft()
            if len(self.failures)>=120:return True
            self.failures.append(now);return False

class Gateway(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*args):pass
    def reply(self,status,message,challenge=False):
        body=message.encode();self.send_response(status)
        if challenge:self.send_header('WWW-Authenticate','Basic realm="CONTINUUM Team AJAX", charset="UTF-8"')
        if status==429:self.send_header('Retry-After','60')
        self.send_header('Content-Type','text/plain; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(body)));self.send_header('Connection','close');self.end_headers();self.close_connection=True
        if self.command!='HEAD':self.wfile.write(body)
    def dispatch(self):
        if not authorised(self.headers.get('Authorization',''),self.server.credentials):
            if self.server.limiter.limited():return self.reply(429,'Too many failed access attempts. Try again in one minute.')
            return self.reply(401,'Enter your invited email and individual access password.',True)
        if not allowed_path(self.path):return self.reply(404,'Not found')
        host=self.headers.get('Host','')
        if not re.fullmatch(r'[a-zA-Z0-9.-]+(?::[0-9]{1,5})?',host):return self.reply(400,'Invalid host')
        if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))>1:return self.reply(400,'Unsupported request framing')
        try:n=int(self.headers.get('Content-Length','0'))
        except ValueError:return self.reply(400,'Invalid body length')
        if n<0 or n>MAX_BODY:return self.reply(413,'Request too large')
        self.connection.settimeout(20)
        headers={k:self.headers[k] for k in ('Cookie','Origin','X-CSRF-Token','Content-Type','Accept','User-Agent') if k in self.headers}
        headers.update({'Host':host,'X-Forwarded-Host':host,'X-Forwarded-Proto':'https'})
        # Cloudflare's tunnel supplies the verified client address. Never pass an arbitrary forwarded chain.
        try:headers['CF-Connecting-IP']=str(ipaddress.ip_address(self.headers.get('CF-Connecting-IP','127.0.0.1')))
        except ValueError:headers['CF-Connecting-IP']='127.0.0.1'
        conn=http.client.HTTPConnection('127.0.0.1',ORIGIN_PORT,timeout=20)
        try:
            body=self.rfile.read(n) if n else None
            if n and len(body)!=n:return self.reply(400,'Incomplete body')
            conn.request(self.command,self.path,body=body,headers=headers);r=conn.getresponse();payload=r.read()
            self.send_response(r.status)
            for k,v in r.getheaders():
                if k.lower() not in {'connection','transfer-encoding','content-length','server','date','cache-control','keep-alive','upgrade','proxy-authenticate','proxy-authorization','trailer','te'}:self.send_header(k,v)
            self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(payload)));self.send_header('Connection','close');self.end_headers();self.close_connection=True
            if self.command!='HEAD':self.wfile.write(payload)
        except (OSError,http.client.HTTPException):
            self.close_connection=True
            try:self.reply(502,'Guest Workspace is temporarily unavailable.')
            except OSError:pass
        finally:conn.close()
    do_GET=do_HEAD=do_POST=do_PUT=do_PATCH=do_DELETE=dispatch

def main():
    if CREDENTIALS.stat().st_mode & 0o077:raise RuntimeError('Guest credentials file must be private (0600).')
    creds=json.loads(CREDENTIALS.read_text())
    if not isinstance(creds,dict) or not creds or not all(isinstance(k,str) and isinstance(v,str) and len(v)>=32 for k,v in creds.items()):raise RuntimeError('Invalid guest credentials')
    server=ThreadingHTTPServer(('127.0.0.1',PORT),Gateway);server.credentials=creds;server.limiter=FailureLimiter()
    print(f'CONTINUUM invite-only gateway: loopback {PORT} -> guest {ORIGIN_PORT}; {len(creds)} individual credentials; no request logging.',flush=True)
    server.serve_forever()
if __name__=='__main__':main()
