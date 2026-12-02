import unittest
from unittest.mock import patch
from contextlib import closing
import app, test_api, test_trips
from test_api import KEY
P={'lat':15.35,'lng':44.2,'accuracy':20}
class TrackingTests(unittest.TestCase):
 setUp=test_api.ApiTests.setUp;tearDown=test_api.ApiTests.tearDown;call=test_api.ApiTests.call;login=test_api.ApiTests.login;err=test_api.ApiTests.err;register=test_api.ApiTests.register;approve=test_api.ApiTests.approve
 setup_trip=test_trips.TripTests.setup_trip;trip=test_trips.TripTests.trip;publish=test_trips.TripTests.publish;book=test_trips.TripTests.book
 def setup_live(self, start=True):
  d,data,a=self.setup_trip(destinationPoint={'lat':12.8,'lng':45.0});tid=self.publish(d,data);c=self.login('700000002');b=self.book(c,tid,[1]);u=self.login('700000003');path='/trips/'+tid+'/tracking';cust='/customer/bookings/'+b['id']+'/tracking';
  if start:self.call('/trips/'+tid+'/start',{},d)
  return d,c,u,a,tid,b,path,cust
 def test_consent_and_running(self):
  d,c,u,a,tid,b,p,q=self.setup_live(False);self.err(403,p+'/start',{'consent':True,'point':P},d);self.call('/trips/'+tid+'/start',{},d);self.err(400,p+'/start',{'point':P},d);self.assertFalse(self.call(q,t=c)['active']);self.assertTrue(self.call(p+'/start',{'consent':True,'point':P},d)['active'])
 def test_auth_and_scope(self):
  d,c,u,a,tid,b,p,q=self.setup_live();v=self.call(p+'/start',{'consent':True,'point':P},d);self.assertEqual(self.call(q,t=c),v);self.err(404,q,t=u);self.err(403,p,t=c);self.err(403,p+'/update',{'point':P},c);self.err(401,q);self.assertEqual(self.call('/admin/trips',t=KEY)['trips'][0]['tracking'],v);self.err(403,'/admin/trips',t=u);self.assertNotIn('tracking',self.call('/me',t=d)['trips'][0]);self.assertGreater(v['directKm'],250)
 def test_stop_and_expiry(self):
  d,c,u,a,tid,b,p,q=self.setup_live();v=self.call(p+'/start',{'consent':True,'point':P},d);self.assertFalse(self.call(p+'/stop',{},d)['active']);self.assertIsNone(self.call(q,t=c)['point']);self.call(p+'/start',{'consent':True,'point':P},d)
  with closing(self.s.connect()) as db:db.execute('UPDATE trip_tracking SET updated=updated-121');db.commit()
  self.assertFalse(self.call(q,t=c)['active']);self.err(409,p+'/update',{'point':P},d)
 def test_update_interval_and_replaces_last_point(self):
  d,c,u,a,tid,b,p,q=self.setup_live();self.call(p+'/start',{'consent':True,'point':P},d);self.err(429,p+'/update',{'point':P},d)
  with closing(self.s.connect()) as db:db.execute('UPDATE trip_tracking SET updated=updated-20');db.commit()
  nextpoint={**P,'lat':15.25};v=self.call(p+'/update',{'point':nextpoint},d);self.assertEqual(v['point'],nextpoint);self.assertEqual(self.call(q,t=c)['point'],nextpoint)
  with closing(self.s.connect()) as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM trip_tracking').fetchone()[0],1)
 def test_invalid_gps(self):
  d,c,u,a,tid,b,p,q=self.setup_live()
  for point in (None,{'lat':91,'lng':0},{'lat':0,'lng':181},{'lat':True,'lng':0},{'lat':0,'lng':0,'accuracy':-1},{'lat':0,'lng':0,'accuracy':float('inf')}, {'lat':float('nan'),'lng':0}):self.err(400,p+'/start',{'consent':True,'point':point},d)
 def test_finish_and_no_show(self):
  d,c,u,a,tid,b,p,q=self.setup_live(False);other=self.book(u,tid,[2]);self.call('/trips/'+tid+'/start',{},d);self.call(p+'/start',{'consent':True,'point':P},d);self.call('/bookings/'+other['id']+'/no-show',{},d);self.err(403,'/customer/bookings/'+other['id']+'/tracking',t=u);self.call('/bookings/'+b['id']+'/board',{},d);self.assertTrue(self.call(q,t=c)['active']);self.call('/trips/'+tid+'/finish',{},d);self.err(403,q,t=c);self.assertFalse(self.call(p,t=d)['active'])
 def test_admin_suspension_and_reapproval(self):
  d,c,u,a,tid,b,p,q=self.setup_live();self.call(p+'/start',{'consent':True,'point':P},d);self.call('/admin/driver/'+str(a['id']),{'status':'suspended','reason':'test'},KEY);self.assertFalse(self.call(q,t=c)['active']);self.call('/admin/driver/'+str(a['id']),{'status':'approved'},KEY);self.assertFalse(self.call(q,t=c)['active']);self.err(409,p+'/update',{'point':P},d)
 def test_logout_revokes(self):
  d,c,u,a,tid,b,p,q=self.setup_live();self.call(p+'/start',{'consent':True,'point':P},d);self.call('/logout',{},d);self.assertFalse(self.call(q,t=c)['active']);self.err(401,p,t=d)
 def test_pickup_dropoff_validation_and_persistence(self):
  d,data,a=self.setup_trip();tid=self.publish(d,data);c=self.login('700000002');self.err(400,'/customer/bookings',{'tripId':tid,'seats':[1],'passenger':'Test','pickupPoint':{'lat':91,'lng':0}},c);b=self.book(c,tid,[1],pickupPoint={'lat':15.1,'lng':44.1},dropoffPoint={'lat':12.8,'lng':45.0});self.assertEqual(self.call('/me',t=d)['trips'][0]['bookings'][0]['pickupPoint'],b['pickupPoint']);self.assertNotIn('destinationPoint',self.call('/customer/trips',t=c)['trips'][0]);self.assertNotIn('bookings',self.call('/customer/trips',t=c)['trips'][0])
 def test_expired_session(self):
  d,c,u,a,tid,b,p,q=self.setup_live();self.call(p+'/start',{'consent':True,'point':P},d)
  with closing(self.s.connect()) as db:db.execute('UPDATE sessions SET expires=0 WHERE digest=?',(app.digest(d),));db.commit()
  self.assertFalse(self.call(q,t=c)['active'])
