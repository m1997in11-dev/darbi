"""Loopback HTTP integration: tests the actual request handler, not a Store shim."""
import http.client,json,tempfile,threading,unittest
from pathlib import Path
from app import Store,make_server
from test_api import KEY

class HttpTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.codes=[];self.store=Store(Path(self.temp.name)/'http.sqlite3',KEY,self.codes.append);self.server=make_server(self.store,0);self.port=self.server.server_port;self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
 def tearDown(self):
  self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
 def request(self,path,body=None,token='',headers=None,raw=None):
  c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=5);h={'Content-Type':'application/json'};h.update(headers or {})
  if token:h['Authorization']='Bearer '+token
  try:
   c.request('POST' if body is not None or raw is not None else 'GET',path,body=raw if raw is not None else json.dumps(body) if body is not None else None,headers=h);r=c.getresponse();return r.status,dict(r.getheaders()),r.read()
  finally:c.close()
 def test_pages_and_security_headers(self):
  for p in ['/','/customer','/admin','/customer-test']:
   status,h,body=self.request(p);self.assertEqual(status,200);self.assertIn(b'<html',body.lower());self.assertIn('sha256-',h['Content-Security-Policy']);self.assertNotIn("script-src 'unsafe-inline'",h['Content-Security-Policy']);self.assertEqual(h['X-Frame-Options'],'DENY');self.assertEqual(h['Cache-Control'],'no-store')
 def test_foreign_host(self):self.assertEqual(self.request('/',headers={'Host':'outside.example'})[0],403)
 def test_foreign_origin(self):self.assertEqual(self.request('/api/auth/request',{'country':'YE','phone':'700000001'},headers={'Origin':'https://outside.example'})[0],403);self.assertFalse(self.codes)
 def test_cross_site(self):self.assertEqual(self.request('/',headers={'Sec-Fetch-Site':'cross-site'})[0],403)
 def test_same_origin_otp_and_session(self):
  h={'Origin':f'http://127.0.0.1:{self.port}'};data={'country':'YE','phone':'700000001'};self.assertEqual(self.request('/api/auth/request',data,headers=h)[0],200);code=self.codes[-1].split()[-1];status,_,body=self.request('/api/auth/verify',{**data,'code':code},headers=h);self.assertEqual(status,200);token=json.loads(body)['token'];self.assertEqual(self.request('/api/customer/profile',token=token)[0],200);self.assertEqual(self.request('/api/admin/drivers',token=token)[0],403);self.assertEqual(self.request('/api/logout',{},token=token)[0],200);self.assertEqual(self.request('/api/me',token=token)[0],401);self.assertEqual(self.request('/api/auth/verify',{**data,'code':code})[0],401)
 def test_admin_key(self):self.assertEqual(self.request('/api/admin/drivers',token='wrong')[0],403);self.assertEqual(self.request('/api/admin/drivers',token=KEY)[0],200);self.assertEqual(self.request('/api/admin/drivers',token='a'*150)[0],401)
 def test_malformed_json(self):
  for raw in ['[]','{"country":"YE","country":"SA"}','{"lat":NaN}','{invalid']:
   self.assertEqual(self.request('/api/auth/request',raw=raw)[0],400)
 def test_request_type(self):self.assertEqual(self.request('/api/auth/request',{},headers={'Content-Type':'text/plain'})[0],415)
 def test_chunked_denied(self):self.assertEqual(self.request('/api/auth/request',raw='{}',headers={'Transfer-Encoding':'chunked'})[0],400)
 def test_oversized_request(self):self.assertEqual(self.request('/api/auth/request',raw='{}',headers={'Content-Length':str(30*1024*1024)})[0],413)
