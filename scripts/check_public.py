"""Read-only public HTTPS acceptance checks against your own deployed hostname. Validates trusted TLS by default."""
import argparse,json,ssl,urllib.request,urllib.error
from urllib.parse import urlsplit
from scripts.production_env import valid_domain

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('url');a=p.parse_args();u=urlsplit(a.url)
    if u.scheme!='https' or not u.hostname or not valid_domain(u.hostname) or u.username or u.password or u.query or u.fragment or u.path not in ('','/') or u.port not in (None,443):raise SystemExit('Use your own https://domain, without credentials or path.')
    base=a.url.rstrip('/'); context=ssl.create_default_context(); opener=urllib.request.build_opener(NoRedirect(),urllib.request.HTTPSHandler(context=context))
    def request(path,expected):
        try:
            with opener.open(base+path,timeout=15) as r:code=r.status; headers=r.headers; body=r.read(1000000)
        except urllib.error.HTTPError as e: code=e.code;headers=e.headers;body=e.read(1000000)
        assert code==expected,(path,code,expected)
        print('PASS',path,code);return headers,body
    h,b=request('/api/v1/ready',200);assert json.loads(b)['status']=='ready';assert h.get('Strict-Transport-Security');assert h.get('Content-Security-Policy')
    _,b=request('/api/v1/profile',200);assert json.loads(b)['environment']=='production' and not json.loads(b)['demo_enabled'] and json.loads(b)['mfa_required']
    request('/api/v1/auth/me',401);request('/api/v1/operations/model',401)
    for path in ('/docs','/openapi.json','/university/index.html','/media/legacy.mp4'):
        request(path,404)
    for path in ('/operations/index.html','/cinema/index.html','/studio','/command'):
        h,_=request(path,303); assert h.get('Location')=='/login' and h.get('Cache-Control')=='no-store'
    request('/login',200);request('/account-recovery/index.html',404)
    print('Read-only public smoke checks passed. This is not a penetration test, nor a production authorization.')
if __name__=='__main__':main()
