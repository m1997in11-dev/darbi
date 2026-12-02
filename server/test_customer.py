import unittest
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import datetime,timedelta
from app import ApiError,Store,TZ
from test_api import KEY
import test_finance
Helpers=test_finance.FinanceTests
class CustomerTests(unittest.TestCase):
 setUp=Helpers.setUp;tearDown=Helpers.tearDown;call=Helpers.call;login=Helpers.login;err=Helpers.err;register=Helpers.register;approve=Helpers.approve;setup_trip=Helpers.setup_trip;trip=Helpers.trip;publish=Helpers.publish;book=Helpers.book;finish=Helpers.finish;verify=Helpers.verify
 def profile(self,t,name='Test customer'):return self.call('/customer/profile',{'name':name},t)
 def rewards(self,t):return self.call('/customer/rewards',t=t)
 def test_profile_isolation_and_persistence(self):
  c=self.login();o=self.login('700000002');self.assertIsNone(self.call('/customer/profile',t=c)['referralCode']);r=self.profile(c);self.assertTrue(r['referralCode']);self.assertNotEqual(r['referralCode'],self.profile(o)['referralCode']);self.assertEqual(self.profile(c,'Edited')['referralCode'],r['referralCode']);self.s=Store(self.path,KEY);self.assertEqual(self.call('/customer/profile',t=c)['name'],'Edited');self.err(401,'/customer/profile',t='');self.err(400,'/customer/profile',{'name':''},c)
 def test_referral_once_before_booking(self):
  c=self.login();o=self.login('700000002');a=self.profile(c);b=self.profile(o);self.err(400,'/customer/referral',{'code':b['referralCode']},o);self.err(400,'/customer/referral',{'code':'UNKNOWN'},o);self.err(400,'/customer/referral',{'code':b['referralCode']},c);self.call('/customer/referral',{'code':a['referralCode'].lower()},o);self.err(409,'/customer/referral',{'code':a['referralCode']},o);self.assertEqual(self.rewards(c)['balance'],0);self.assertTrue(self.call('/customer/profile',t=o)['referred'])
 def test_referral_after_booking_denied(self):
  d,data,a=self.setup_trip();tid=self.publish(d,data);ref=self.login('700000002');c=self.login('700000003');p=self.profile(ref);self.profile(c);self.book(c,tid,[1]);self.err(409,'/customer/referral',{'code':p['referralCode']},c)
 def test_verified_trip_and_referral_once(self):
  ref=self.login('700000003');p=self.profile(ref);d,data,a=self.setup_trip();tid=self.publish(d,data);c=self.login('700000002');self.profile(c);self.call('/customer/referral',{'code':p['referralCode']},c);b=self.book(c,tid,[1,2]);self.assertEqual(self.rewards(c)['balance'],0);self.finish(d,tid,b);self.assertEqual(self.rewards(c)['balance'],0);self.verify(b);self.assertEqual(self.rewards(c)['balance'],300);self.assertEqual(self.rewards(ref)['balance'],250);self.assertEqual(self.rewards(ref)['qualifiedReferrals'],1);self.assertEqual(self.rewards(c)['ledgerCount'],2);self.s=Store(self.path,KEY);self.assertEqual(self.rewards(ref)['balance'],250);new=self.trip(a['vehicles'][0]['id'],from_ignored=True);new['date']=new['arrivalDate']=(datetime.now(TZ)+timedelta(days=6)).date().isoformat();tid=self.publish(d,new);b2=self.book(c,tid,[1]);self.finish(d,tid,b2);self.verify(b2,'SECOND');self.assertEqual(self.rewards(c)['balance'],400);self.assertEqual(self.rewards(ref)['balance'],250)
 def test_international_reward(self):
  d,data,a=self.setup_trip(to='الرياض',stops=['نجران']);tid=self.publish(d,data);c=self.login('700000002');b=self.book(c,tid,[1]);self.finish(d,tid,b);self.verify(b);r=self.rewards(c);self.assertEqual(r['balance'],500);self.assertFalse(r['redemptionEnabled']);self.assertEqual(r['level'],'classic')
 def test_cancel_no_show_no_reward(self):
  d,data,a=self.setup_trip();tid=self.publish(d,data);c=self.login('700000002');o=self.login('700000003');b=self.book(c,tid,[1]);b2=self.book(o,tid,[2]);self.call('/customer/bookings/'+b['id']+'/cancel',{},c);self.call('/trips/'+tid+'/start',{},d);self.call('/bookings/'+b2['id']+'/no-show',{},d);self.call('/trips/'+tid+'/finish',{},d);self.assertEqual(self.rewards(c)['balance'],0);self.assertEqual(self.rewards(o)['balance'],0)
 def test_concurrent_referral(self):
  a=self.login();b=self.login('700000002');c=self.login('700000003');pa=self.profile(a);pb=self.profile(b);self.profile(c);barrier=Barrier(2)
  def attempt(code):
   barrier.wait(timeout=5)
   try:self.call('/customer/referral',{'code':code},c);return 200
   except ApiError as e:return e.status
  with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual(sorted(pool.map(attempt,[pa['referralCode'],pb['referralCode']])),[200,409])
 def test_public_vehicle_fields_and_own_trip(self):
  d,data,a=self.setup_trip();tid=self.publish(d,data);c=self.login('700000002');r=self.call('/customer/trips',t=c)['trips'][0];self.assertEqual(r['vehicle']['model'],'هايس');self.assertNotIn('plate',r['vehicle']);self.assertNotIn('bookings',r);self.assertEqual(self.call('/customer/trips',t=d)['trips'],[])
 def test_admin_summary_permissions(self):
  c=self.login();self.profile(c);self.err(403,'/admin/customer-rewards',t=c);self.assertEqual(self.call('/admin/customer-rewards',t=KEY)['customers'][0]['balance'],0);self.err(404,'/customer/rewards',{'balance':1000},c);self.assertEqual(self.rewards(c)['balance'],0)
del Helpers
