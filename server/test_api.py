import base64, tempfile, unittest
from pathlib import Path
from contextlib import closing
from app import Store, ApiError, DOCS, PHOTOS

IMG='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+kvSAAAAAASUVORK5CYII='
KEY='test-admin-key-with-more-than-24-chars'
def payload(p='700000001',plate='TEST 123'):
 return {'profile':{'name':'سائق اختبار محلي','country':'YE','phone':p,'city':'صنعاء','docs':dict.fromkeys(DOCS,IMG),'location':None},'vehicle':{'make':'تويوتا','model':'هايس','year':'2022','plate':plate,'color':'أبيض','type':'باص صغير','seats':'12','ac':True,'photos':dict.fromkeys(PHOTOS,IMG)}}
class ApiTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'test.db';self.codes=[];self.s=Store(self.path,KEY,self.codes.append)
 def tearDown(self):self.temp.cleanup()
 def call(self,path,data=None,t='',method=None):return self.s.api(method or ('GET' if data is None else 'POST'),'/api'+path,data or {},t)
 def login(self,p='700000001'):
  self.call('/auth/request',{'country':'YE','phone':p});return self.call('/auth/verify',{'country':'YE','phone':p,'code':self.codes[-1].split()[-1]})['token']
 def err(self,status,path,data=None,t=''):
  with self.assertRaises(ApiError) as x:self.call(path,data,t)
  self.assertEqual(x.exception.status,status)
 def register(self,t,p='700000001',plate='TEST 123'):return self.call('/registration',payload(p,plate),t)
 def approve(self,t):
  a=self.call('/admin/drivers',t=KEY)['drivers'][0];self.call('/admin/driver/'+str(a['id']),{'status':'approved'},KEY);self.call('/admin/vehicle/'+a['vehicles'][0]['id'],{'status':'approved','internationalPermit':True},KEY);return a
 def test_otp_rate_reuse(self):
  p={'country':'YE','phone':'700000001'};self.call('/auth/request',p);self.err(429,'/auth/request',p);c=self.codes[-1].split()[-1];self.call('/auth/verify',{**p,'code':c});self.err(401,'/auth/verify',{**p,'code':c})
 def test_otp_attempts(self):
  p={'country':'YE','phone':'700000001'};self.call('/auth/request',p);c=self.codes[-1].split()[-1];wrong='000000' if c!='000000' else '111111'
  for _ in range(5):self.err(401,'/auth/verify',{**p,'code':wrong})
  self.err(401,'/auth/verify',{**p,'code':c})
 def test_pending_no_self_approval(self):
  t=self.login();p=payload();p['profile']['status']='approved';p['vehicle'].update(status='approved',internationalPermit=True);r=self.call('/registration',p,t);self.assertEqual(r['driver']['status'],'pending');self.assertEqual(r['vehicles'][0]['status'],'pending');self.assertFalse(r['vehicles'][0]['internationalPermit']);self.err(403,'/online',{'online':True},t);self.err(403,'/admin/driver/1',{'status':'approved'},t)
 def test_phone_mismatch(self):self.err(400,'/registration',payload('700000002'),self.login())
 def test_duplicate_plate_transaction(self):
  a=self.login();self.register(a);b=self.login('700000002');self.err(409,'/registration',payload('700000002','test-123'),b);self.assertIsNone(self.call('/me',t=b)['driver'])
 def test_persistence(self):
  t=self.login();self.register(t);self.s=Store(self.path,KEY);r=self.call('/me',t=t);self.assertEqual(r['driver']['status'],'pending');self.assertEqual(len(r['vehicles']),1)
 def test_document_permissions(self):
  t=self.login();self.register(t);row=self.call('/admin/drivers',t=KEY)['drivers'][0];self.assertEqual(len(row['documents']),8);doc=row['documents'][0]['id'];
  with self.assertRaises(ApiError):self.s.document(doc,t)
  self.assertEqual(self.s.document(doc,KEY)[0],'image/png');self.assertNotIn('docs',self.call('/me',t=t)['driver'])
 def test_approval_and_suspension(self):
  t=self.login();self.register(t);a=self.approve(t);self.assertTrue(self.call('/online',{'online':True},t)['driver']['online']);self.call('/admin/driver/'+str(a['id']),{'status':'suspended','reason':'اختبار'},KEY);self.assertFalse(self.call('/me',t=t)['driver']['online']);self.err(403,'/online',{'online':True},t)
 def test_vehicle_independent_review(self):
  t=self.login();self.register(t);a=self.approve(t);v=payload(plate='SECOND')['vehicle'];r=self.call('/vehicles',{'vehicle':v},t);self.assertEqual(r['vehicles'][-1]['status'],'pending');self.assertFalse(r['vehicles'][-1]['internationalPermit'])
 def test_location_validation_clear(self):
  t=self.login();self.register(t);self.approve(t);self.err(400,'/location',{'location':{'lat':999,'lng':0}},t);r=self.call('/location',{'location':{'lat':12.0,'lng':45.0}},t);self.assertEqual(r['driver']['workLocation']['lat'],12);self.assertIsNone(self.call('/location',{'location':None},t)['driver']['workLocation'])
 def test_rejection_reason(self):
  t=self.login();self.register(t);self.err(400,'/admin/driver/1',{'status':'rejected'},KEY);self.call('/admin/driver/1',{'status':'rejected','reason':'وثيقة غير واضحة'},KEY);self.assertEqual(self.call('/me',t=t)['driver']['reason'],'وثيقة غير واضحة')
 def test_logout(self):
  t=self.login();self.call('/logout',{},t);self.err(401,'/me',t=t)
 def test_isolation(self):
  t=self.login();self.register(t);b=self.login('700000002');self.assertIsNone(self.call('/me',t=b)['driver']);self.err(403,'/admin/drivers',t=b)
 def test_invalid_image(self):
  t=self.login();p=payload();p['profile']['docs'][DOCS[0]]='sample';self.err(400,'/registration',p,t)
 def test_audit(self):
  t=self.login();self.register(t);self.approve(t);events=self.call('/admin/audit',t=KEY)['events'];self.assertEqual(len(events),4);self.assertEqual(events[0]['actor'],'admin')
if __name__=='__main__':unittest.main()
