import json, urllib.request, http.cookiejar, sys
import os
B=os.environ.get('ODOO_URL','http://localhost:8069')+'/api/jabjob'
cj=http.cookiejar.CookieJar()
op=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(cj))
def call(path,data=None,method=None):
    req=urllib.request.Request(B+path,data=json.dumps(data).encode() if data is not None else None,method=method or ('POST' if data is not None else 'GET'),headers={'Content-Type':'application/json','X-JabJob':'1'})
    try: r=op.open(req); return json.loads(r.read())
    except urllib.error.HTTPError as e: print('ERR',path,e.code,e.read()[:300]); raise
phone='+97150'+sys.argv[1]
code=call('/auth/otp/request',{'phone':phone})['debug_code']
print(call('/auth/otp/verify',{'phone':phone,'code':code,'role':'candidate','name':'Smoke','consent':True}))
cat=call('/catalog'); rid=cat['roles'][0]['id']
out=call('/candidate/videos',{'kind':'vesume','role_id':rid,'script':'Hello I am smoke test and I welcome guests at the front desk every day.'})
print(out['upload']['url'][:90])
r=op.open(urllib.request.Request(out['upload']['url'],data=b'video-bytes',method='PUT',headers={'Content-Type':'video/webm'})); print('PUT',r.status)
vid=out['video']['id']
v=call(f'/candidate/videos/{vid}/complete',{'duration':33})['video']; print(v['state'],v['hints'])
v=call(f'/candidate/videos/{vid}/publish',{})['video']
print('play', op.open(v['play_url']).read())
