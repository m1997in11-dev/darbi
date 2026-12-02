import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from contextlib import closing
from datetime import datetime,timedelta
from app import ApiError,Store,TZ
from test_api import KEY
import test_finance

class RatingTests(unittest.TestCase):
 setUp=test_finance.FinanceTests.setUp;tearDown=test_finance.FinanceTests.tearDown;call=test_finance.FinanceTests.call;login=test_finance.FinanceTests.login;err=test_finance.FinanceTests.err;register=test_finance.FinanceTests.register;approve=test_finance.FinanceTests.approve;setup_trip=test_finance.FinanceTests.setup_trip;trip=test_finance.FinanceTests.trip;publish=test_finance.FinanceTests.publish;book=test_finance.FinanceTests.book;setup_booking=test_finance.FinanceTests.setup_booking;finish=test_finance.FinanceTests.finish;verify=test_finance.FinanceTests.verify
 def completed(self):
  d,c,a,tid,b=self.setup_booking();self.finish(d,tid,b);return d,c,a,tid,b
 def customer_rate(self,c,b,**kw):return self.call('/customer/ratings/'+b['id'],dict({'overall':5,'cleanliness':4,'comfort':5,'punctuality':3,'comment':'Good trip'},**kw),c)
 def driver_rate(self,d,b,**kw):return self.call('/ratings/'+b['id'],dict({'overall':4,'comment':'On time'},**kw),d)
 def test_mutual_completed_and_summary(self):
  d,c,a,tid,b=self.completed();self.assertEqual(len(self.call('/ratings',t=d)['eligible']),1);self.assertEqual(len(self.call('/customer/ratings',t=c)['eligible']),1);self.customer_rate(c,b);self.driver_rate(d,b);r=self.call('/ratings',t=d);self.assertEqual(r['summary'],{'count':1,'average':5.0,'cleanliness':4.0,'comfort':5.0,'punctuality':3.0});self.assertEqual(r['eligible'],[]);self.assertEqual(r['received'][0]['comment'],'Good trip');self.assertNotIn('author_id',r['received'][0]);self.assertEqual(self.call('/customer/ratings',t=c)['summary']['average'],4.0);self.assertEqual(self.call('/customer/ratings',t=c)['eligible'],[]);self.assertEqual(len(self.call('/admin/ratings',t=KEY)['ratings']),2)
 def test_only_completed(self):
  d,c,a,tid,b=self.setup_booking();self.err(409,'/customer/ratings/'+b['id'],{'overall':5},c);self.err(409,'/ratings/'+b['id'],{'overall':5},d);self.call('/trips/'+tid+'/start',{},d);self.call('/bookings/'+b['id']+'/board',{},d);self.err(409,'/ratings/'+b['id'],{'overall':5},d)
 def test_no_show_canceled_excluded(self):
  d,c,a,tid,b=self.setup_booking();c2=self.login('700000003');b2=self.book(c2,tid,[2]);self.call('/customer/bookings/'+b['id']+'/cancel',{},c);self.call('/trips/'+tid+'/start',{},d);self.call('/bookings/'+b2['id']+'/no-show',{},d);self.call('/trips/'+tid+'/finish',{},d);self.err(409,'/customer/ratings/'+b['id'],{},c);self.err(409,'/customer/ratings/'+b2['id'],{},c2);self.assertEqual(self.call('/ratings',t=d)['eligible'],[]);self.assertEqual(self.call('/ratings',t=d)['performance']['points'],0)
 def test_access_role_and_privacy(self):
  d,c,a,tid,b=self.completed();other=self.login('700000003');self.err(403,'/customer/ratings/'+b['id'],{},other);self.err(403,'/ratings/'+b['id'],{},c);self.err(403,'/customer/ratings/'+b['id'],{},d);self.err(403,'/ratings',t=other);self.customer_rate(c,b);r=self.call('/ratings',t=d)['received'][0];self.err(403,'/ratings/'+str(r['id'])+'/report',{'reason':'x'},other);self.err(403,'/admin/ratings',t=d);self.assertEqual(self.call('/customer/ratings',t=other)['received'],[])
 def test_validation(self):
  d,c,a,tid,b=self.completed();path='/customer/ratings/'+b['id'];base={'overall':5,'cleanliness':4,'comfort':5,'punctuality':3};
  for data in (dict(base,overall=0),dict(base,overall=6),dict(base,comfort=2.5),dict(base,cleanliness=True),dict(base,punctuality=None),dict(base,comment='x'*501),dict(base,comment=3)):self.err(400,path,data,c)
  self.assertEqual(len(self.call('/ratings',t=d)['received']),0)
 def test_duplicate_concurrency(self):
  d,c,a,tid,b=self.completed();barrier=Barrier(2)
  def race(i):
   barrier.wait(timeout=5)
   try:self.customer_rate(c,b);return 200
   except ApiError as e:return e.status
  with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual(sorted(pool.map(race,[1,2])),[200,409])
  self.assertEqual(self.call('/ratings',t=d)['summary']['count'],1);self.driver_rate(d,b);self.err(409,'/ratings/'+b['id'],{'overall':5},d)
 def test_report_moderation_reinstatement(self):
  d,c,a,tid,b=self.completed();self.customer_rate(c,b);rid=self.call('/ratings',t=d)['received'][0]['id'];report='/ratings/'+str(rid)+'/report';self.call(report,{'reason':'test report'},d);self.err(409,report,{'reason':'test again'},d);self.assertTrue(self.call('/ratings',t=d)['received'][0]['reported']);admin=self.call('/admin/ratings',t=KEY);report_id=admin['reports'][0]['id'];path='/admin/ratings/'+str(rid)+'/moderate';self.err(403,path,{'visible':False,'reason':'test'},d);self.err(400,path,{'visible':False,'reason':''},KEY);self.call(path,{'visible':False,'reason':'reviewed'},KEY);r=self.call('/ratings',t=d);self.assertEqual(r['summary']['count'],0);self.assertEqual(r['received'],[]);self.assertFalse(self.call('/customer/ratings',t=c)['sent'][0]['visible']);rp='/admin/ratings/reports/'+str(report_id);self.call(rp,{'status':'resolved','decision':'reviewed'},KEY);self.err(409,rp,{'status':'resolved','decision':'again'},KEY);self.call(path,{'visible':True,'reason':'restored'},KEY);self.assertEqual(self.call('/ratings',t=d)['summary']['count'],1)
 def test_verified_points_once_per_trip_and_persistence(self):
  d,c,a,tid,b=self.setup_booking();c2=self.login('700000003');b2=self.book(c2,tid,[2]);self.call('/trips/'+tid+'/start',{},d)
  for x in (b,b2):self.call('/bookings/'+x['id']+'/board',{},d)
  self.call('/trips/'+tid+'/finish',{},d);self.assertEqual(self.call('/ratings',t=d)['performance']['points'],0);self.verify(b);self.assertEqual(self.call('/ratings',t=d)['performance']['points'],20);self.verify(b2,'TEST-PAYMENT-02');self.assertEqual(self.call('/ratings',t=d)['performance']['points'],20);self.s=Store(self.path,KEY);p=self.call('/ratings',t=d)['performance'];self.assertEqual((p['points'],p['verifiedTrips'],p['completedSeats'],p['level']),(20,1,2,'bronze'))
 def test_public_summary_only(self):
  d,c,a,tid,b=self.completed();self.customer_rate(c,b);new=self.trip(a['vehicles'][0]['id']);new['date']=new['arrivalDate']=(datetime.now(TZ)+timedelta(days=6)).date().isoformat();self.publish(d,new);r=self.call('/customer/trips',t=c)['trips'][0]['driverRating'];self.assertEqual(r,{'average':5.0,'count':1,'distinguished':False})
 def test_level_thresholds_and_distinguished(self):
  d,c,a,tid,b=self.completed();self.customer_rate(c,b);self.verify(b);aid=a['id'];
  # Synthetic historical, verified completed trips (only test fixture, never live data).
  with closing(self.s.connect()) as db:
   t=db.execute('SELECT * FROM trips WHERE id=?',(tid,)).fetchone();booking=db.execute('SELECT * FROM bookings WHERE id=?',(b['id'],)).fetchone()
   for i in range(1,30):
    nt=db.execute('INSERT INTO trips(account_id,vehicle_id,details,status) VALUES(?,?,?,?)',(aid,t['vehicle_id'],t['details'],t['status'])).lastrowid;nb=db.execute('INSERT INTO bookings(trip_id,account_id,details,status,created) VALUES(?,?,?,?,?)',(nt,booking['account_id'],booking['details'],'completed',booking['created'])).lastrowid;db.execute('INSERT INTO finance_bookings(booking_id,currency,gross,fee,bps,method,verified_at) VALUES(?,?,?,?,?,?,?)',(nb,'SAR',100,10,1000,'cash',1));db.execute('INSERT INTO ratings(booking_id,author_id,recipient_id,role,overall,created) VALUES(?,?,?,?,?,?)',(nb,booking['account_id'],aid,'driver',5,1))
    if i==9:
     p=self.s.driver_performance(db,aid);self.assertEqual((p['level'],p['points'],p['distinguished']),('silver',200,True))
   db.commit()
  p=self.call('/ratings',t=d)['performance'];self.assertEqual((p['level'],p['points'],p['distinguished']),('gold',600,True));self.call('/admin/driver/'+str(aid),{'status':'suspended','reason':'test'},KEY);self.assertFalse(self.call('/ratings',t=d)['performance']['distinguished'])
