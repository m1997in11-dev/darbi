import test_api
from test_api import KEY
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from app import TZ, ApiError, Store
import unittest

# Reuse setup/helpers without collecting the previous suite twice.
class TripTests(unittest.TestCase):
 setUp=test_api.ApiTests.setUp;tearDown=test_api.ApiTests.tearDown;call=test_api.ApiTests.call;login=test_api.ApiTests.login;err=test_api.ApiTests.err;register=test_api.ApiTests.register;approve=test_api.ApiTests.approve
 def setup_trip(self,**kw):
  t=self.login();self.register(t);a=self.approve(t);v=a['vehicles'][0]['id'];return t,self.trip(v,**kw),a
 def trip(self,v,**kw):
  day=(datetime.now(TZ)+timedelta(days=5)).date().isoformat();return dict({'from':'صنعاء','to':'عدن','date':day,'time':'08:00','arrivalDate':day,'arrivalTime':'17:00','mode':'مشترك','vehicleId':v,'seats':3,'price':'100.25','currency':'SAR','stops':['تعز'],'notes':''},**kw)
 def publish(self,t,data):return self.call('/trips',data,t)['trips'][0]['id']
 def book(self,t,tid,seats,**kw):return self.call('/customer/bookings',dict({'tripId':tid,'passenger':'راكب اختبار','seats':seats},**kw),t)
 def test_pending_driver(self):
  t=self.login();r=self.register(t);self.err(403,'/trips',self.trip(r['vehicles'][0]['id']),t)
 def test_vehicle_ownership_and_approval(self):
  t,d,a=self.setup_trip();other=self.login('700000002');r=self.register(other,'700000002','TEST 2');self.err(403,'/trips',dict(d,vehicleId=r['vehicles'][0]['id']),t);self.call('/admin/vehicle/'+d['vehicleId'],{'status':'pending'},KEY);self.err(403,'/trips',d,t)
 def test_international_permit(self):
  t,d,a=self.setup_trip(to='الرياض',stops=['نجران']);self.call('/admin/vehicle/'+d['vehicleId'],{'status':'approved'},KEY);self.err(403,'/trips',d,t)
 def test_invalid_routes_dates_stops_price_capacity(self):
  t,d,a=self.setup_trip()
  for change in [dict(seats=13),dict(price='0'),dict(price='nan'),dict(price='1.001'),dict(arrivalTime='07:00'),dict(date='2020-01-01'),dict(to='صنعاء'),dict(stops=['تعز','تعز']),dict(stops=['الرياض']),dict(mode='خاص'),dict(date='2027-02-30'),dict(currency='USD')]:self.err(400,'/trips',dict(d,**change),t)
 def test_overlap_and_persistence(self):
  t,d,a=self.setup_trip();tid=self.publish(t,d);self.err(409,'/trips',dict(d,time='10:00'),t);self.s=Store(self.path,KEY);self.assertEqual(self.call('/me',t=t)['trips'][0]['id'],tid)
 def test_public_listing_and_booking_total(self):
  t,d,a=self.setup_trip();tid=self.publish(t,d);c=self.login('700000002');r=self.call('/customer/trips',t=c)['trips'][0];self.assertEqual(r['availableSeats'],3);self.assertNotIn('bookings',r);b=self.book(c,tid,[1,3],pickup='تعز',dropoff='عدن');self.assertEqual(b['total'],'200.50');self.assertEqual(self.call('/me',t=t)['trips'][0]['occupiedSeats'],[1,3]);self.assertEqual(self.call('/customer/bookings',t=c)['bookings'][0]['id'],b['id'])
 def test_duplicate_and_invalid_seats(self):
  t,d,a=self.setup_trip();tid=self.publish(t,d);c=self.login('700000002');self.err(400,'/customer/bookings',{'tripId':tid,'passenger':'Test','seats':[1,1]},c);self.err(400,'/customer/bookings',{'tripId':tid,'passenger':'Test','seats':[4]},c);self.err(400,'/customer/bookings',{'tripId':tid,'passenger':'Test','seats':[1],'pickup':'عدن','dropoff':'صنعاء'},c);self.book(c,tid,[1]);self.err(409,'/customer/bookings',{'tripId':tid,'passenger':'Test','seats':[2]},c);self.err(403,'/customer/bookings',{'tripId':tid,'passenger':'Test','seats':[2]},t)
 def test_concurrent_booking_atomic(self):
  t,d,a=self.setup_trip();tid=self.publish(t,d);c1=self.login('700000002');c2=self.login('700000003');barrier=Barrier(2)
  def race(c):
   barrier.wait(timeout=5)
   try:self.book(c,tid,[1,2]);return 200
   except ApiError as e:return e.status
  with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(race,[c1,c2]))
  self.assertEqual(sorted(results),[200,409]);r=self.call('/me',t=t)['trips'][0];self.assertEqual(len(r['bookings']),1);self.assertEqual(r['availableSeats'],1)
 def test_cancellation_releases_seats(self):
  t,d,a=self.setup_trip();tid=self.publish(t,d);c=self.login('700000002');c2=self.login('700000003');b=self.book(c,tid,[1]);self.err(404,'/customer/bookings/'+b['id']+'/cancel',{},c2);self.call('/customer/bookings/'+b['id']+'/cancel',{},c);self.book(c2,tid,[1]);r=self.call('/me',t=t)['trips'][0];self.assertEqual(r['availableSeats'],2);self.call('/trips/'+tid+'/cancel',{},t);self.assertEqual(self.call('/customer/bookings',t=c2)['bookings'][0]['status'],'canceled');self.assertEqual(self.call('/customer/trips',t=c)['trips'],[])
 def test_lifecycle_and_owner_permissions(self):
  t,d,a=self.setup_trip();tid=self.publish(t,d);c=self.login('700000002');c2=self.login('700000003');b=self.book(c,tid,[1]);b2=self.book(c2,tid,[2]);self.err(403,'/trips/'+tid+'/start',{},c);self.err(409,'/bookings/'+b['id']+'/board',{},t);self.call('/trips/'+tid+'/start',{},t);self.err(409,'/trips/'+tid+'/finish',{},t);self.err(409,'/customer/bookings/'+b['id']+'/cancel',{},c);self.call('/bookings/'+b['id']+'/board',{},t);self.call('/bookings/'+b2['id']+'/no-show',{},t);self.call('/trips/'+tid+'/finish',{},t);self.assertEqual(self.call('/customer/bookings',t=c)['bookings'][0]['status'],'completed');self.assertEqual(self.call('/customer/bookings',t=c2)['bookings'][0]['status'],'no_show');self.err(409,'/trips/'+tid+'/cancel',{},t)
 def test_private_whole_vehicle_price(self):
  t,d,a=self.setup_trip(mode='خاص',seats=12,price='400');tid=self.publish(t,d);c=self.login('700000002');self.err(400,'/customer/bookings',{'tripId':tid,'passenger':'Test','seats':[1]},c);b=self.book(c,tid,list(range(1,13)));self.assertEqual(b['total'],'400.00');self.assertEqual(self.call('/customer/trips',t=c)['trips'],[])
 def test_suspension_hides_trip_blocks_start_admin_cancel(self):
  t,d,a=self.setup_trip();tid=self.publish(t,d);c=self.login('700000002');self.book(c,tid,[1]);self.call('/admin/driver/'+str(a['id']),{'status':'suspended','reason':'test'},KEY);self.assertEqual(self.call('/customer/trips',t=c)['trips'],[]);self.err(403,'/trips/'+tid+'/start',{},t);self.err(403,'/admin/trips',t=c);self.call('/admin/trips/'+tid+'/cancel',{},KEY);self.assertEqual(self.call('/customer/bookings',t=c)['bookings'][0]['status'],'canceled')
 def test_international_reverse_and_border_order(self):
  t,d,a=self.setup_trip(**{'from':'الرياض','to':'صنعاء','stops':['نجران','صعدة']});self.err(400,'/trips',dict(d,stops=['صعدة','نجران']),t);self.publish(t,d)
