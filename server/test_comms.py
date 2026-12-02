from unittest import TestCase
from app import Store,now
import test_api
from test_api import KEY,IMG
import test_trips
class CommsTests(TestCase):
 setUp=test_api.ApiTests.setUp;tearDown=test_api.ApiTests.tearDown;call=test_api.ApiTests.call;login=test_api.ApiTests.login;err=test_api.ApiTests.err;register=test_api.ApiTests.register;approve=test_api.ApiTests.approve;setup_trip=test_trips.TripTests.setup_trip;trip=test_trips.TripTests.trip;publish=test_trips.TripTests.publish;book=test_trips.TripTests.book
 def fixture(self):
  d,details,a=self.setup_trip();tid=self.publish(d,details);c=self.login('700000002');x=self.login('700000003');b=self.book(c,tid,[1]);return d,c,x,tid,b['id']
 def test_chat_participants_and_persistence(self):
  d,c,x,tid,bid=self.fixture();path='/chats/'+bid;self.assertEqual(self.call('/chats',t=d)['chats'][0]['id'],bid);self.assertEqual(self.call('/chats',t=x)['chats'],[]);self.err(403,path,t=x);self.err(403,path,{'body':'bad'},x);self.err(401,path,t=KEY);self.call(path,{'body':'مرحبا'},c);self.call(path,{'body':'أهلا'},d);self.s=Store(self.path,KEY);r=self.call(path,t=c);self.assertEqual([m['sender'] for m in r['messages']],['customer','driver']);self.assertTrue(r['writable']);self.assertNotIn('phone',r['messages'][0])
 def test_image_auth(self):
  d,c,x,tid,bid=self.fixture();r=self.call('/chats/'+bid,{'image':IMG},d);m=r['messages'][0];self.assertTrue(m['hasImage']);self.assertNotIn('image',m);path='/message-image/'+m['id'];self.assertEqual(self.call(path,t=c)['image'],IMG);self.err(403,path,t=x);self.err(403,'/admin'+path,t=KEY);self.err(400,'/chats/'+bid,{'image':'data:text/html;base64,YQ=='},c)
 def test_chat_readonly_cancel(self):
  d,c,x,tid,bid=self.fixture();path='/chats/'+bid;self.call(path,{'body':'hi'},d);self.call('/customer/bookings/'+bid+'/cancel',{},c);self.assertFalse(self.call(path,t=c)['writable']);self.err(409,path,{'body':'bye'},d);self.assertEqual(len(self.call(path,t=d)['messages']),1)
 def test_chat_readonly_completed(self):
  d,c,x,tid,bid=self.fixture();self.call('/trips/'+tid+'/start',{},d);self.call('/bookings/'+bid+'/board',{},d);self.call('/trips/'+tid+'/finish',{},d);self.err(409,'/chats/'+bid,{'body':'bye'},c);self.assertIn('اكتملت رحلتك',[n['title'] for n in self.call('/notifications',t=c)['items']])
 def test_chat_suspend_and_validation(self):
  d,c,x,tid,bid=self.fixture();path='/chats/'+bid;self.err(400,path,{'body':'   '},d);self.err(400,path,{'body':'x'*2001},c);self.call('/admin/driver/1',{'status':'suspended','reason':'test'},KEY);self.err(409,path,{'body':'hi'},c)
 def test_notification_events_isolation_read(self):
  d,c,x,tid,bid=self.fixture();n=self.call('/notifications',t=d);self.assertIn('حجز جديد',[i['title'] for i in n['items']]);self.assertEqual(self.call('/notifications',t=x)['unread'],0);ids=[i['id'] for i in n['items']];self.call('/notifications/read',{'ids':ids},x);self.assertEqual(self.call('/notifications',t=d)['unread'],n['unread']);self.call('/notifications/read',{'ids':ids},d);self.assertEqual(self.call('/notifications',t=d)['unread'],0);self.call('/chats/'+bid,{'body':'hi'},c);self.assertEqual(self.call('/notifications',t=d)['unread'],1);self.call('/trips/'+tid+'/cancel',{},d);self.assertIn('تم إلغاء الرحلة وحجزك',[i['title'] for i in self.call('/notifications',t=c)['items']])
 def test_reminder_idempotent_and_scoped(self):
  d,c,x,tid,bid=self.fixture();t=now()
  # Shift only the scheduled time in fixture, not session expiry.
  import json
  with self.s.connect() as db:
   details=json.loads(db.execute('SELECT details FROM trips WHERE id=?',(tid,)).fetchone()[0]);details['departureTs']=t+3600;db.execute('UPDATE trips SET details=? WHERE id=?',(json.dumps(details),tid));db.commit()
  for token in (d,c,x):
   self.call('/notifications/sync',{},token);self.call('/notifications/sync',{},token)
  for token,expected in [(d,1),(c,1),(x,0)]:self.assertEqual(sum(i['kind']=='reminder' for i in self.call('/notifications',t=token)['items']),expected)
 def test_support_workflow_privacy(self):
  d,c,x,tid,bid=self.fixture();r=self.call('/support',{'subject':'test','body':'مساعدة','image':IMG},d);p='/support/'+r['id'];self.err(403,p,t=c);self.err(403,'/admin/support',t=d);self.err(403,p+'/close',{},d);self.assertEqual(len(self.call('/admin/support',t=KEY)['tickets']),1);res=self.call('/admin'+p,{'body':'رد الدعم'},KEY);mid=res['messages'][0]['id'];self.assertEqual(self.call('/admin/message-image/'+mid,t=KEY)['image'],IMG);self.err(403,'/message-image/'+mid,t=x);self.assertIn('رد جديد من الدعم',[n['title'] for n in self.call('/notifications',t=d)['items']]);self.call('/admin'+p+'/close',{},KEY);self.err(409,p,{'body':'reply'},d);self.assertFalse(self.call(p,t=d)['writable'])
 def test_pending_support_and_limits(self):
  t=self.login();self.call('/support',{'subject':'help','body':'x'},t);self.assertEqual(len(self.call('/support',t=t)['tickets']),1)
  for i in range(4):self.call('/support',{'subject':str(i),'body':'x'},t)
  self.err(409,'/support',{'subject':'extra','body':'x'},t)
 def test_atomic_invalid_message_and_rate(self):
  d,c,x,tid,bid=self.fixture();self.err(400,'/support',{'subject':'bad','body':''},d);self.assertEqual(self.call('/support',t=d)['tickets'],[]);path='/chats/'+bid
  for i in range(30):self.call(path,{'body':str(i)},d)
  self.err(429,path,{'body':'limit'},d);self.assertEqual(len(self.call(path,t=c)['messages']),30)
