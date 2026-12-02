import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from contextlib import closing
from app import ApiError,Store
from test_api import KEY
import test_trips

class FinanceTests(unittest.TestCase):
 setUp=test_trips.TripTests.setUp;tearDown=test_trips.TripTests.tearDown;call=test_trips.TripTests.call;login=test_trips.TripTests.login;err=test_trips.TripTests.err;register=test_trips.TripTests.register;approve=test_trips.TripTests.approve;setup_trip=test_trips.TripTests.setup_trip;trip=test_trips.TripTests.trip;publish=test_trips.TripTests.publish;book=test_trips.TripTests.book
 def setup_booking(self,method='electronic',currency='SAR',price='100.25'):
  d,data,a=self.setup_trip(currency=currency,price=price);tid=self.publish(d,data);c=self.login('700000002');b=self.book(c,tid,[1],paymentMethod=method);return d,c,a,tid,b
 def finish(self,d,tid,b):
  self.call('/trips/'+tid+'/start',{},d);self.call('/bookings/'+b['id']+'/board',{},d);self.call('/trips/'+tid+'/finish',{},d)
 def verify(self,b,ref='TEST-PAYMENT-01',amount=None):return self.call('/admin/finance/bookings/'+b['id']+'/verify',{'amount':amount or b['total'],'reference':ref},KEY)
 def summary(self,d,c='SAR'):return self.call('/finance',t=d)['currencies'][c]
 def payout(self,d,amount='50',currency='SAR'):return self.call('/finance/payouts',{'currency':currency,'amount':amount},d)['payouts'][0]
 def ready(self,**kw):
  d,c,a,tid,b=self.setup_booking(**kw);self.finish(d,tid,b);self.verify(b);return d,c,a,tid,b
 def test_completed_pending_then_verified_rounded(self):
  d,c,a,tid,b=self.setup_booking();s=self.summary(d);self.assertEqual(s['upcomingGross'],10025);self.assertEqual(s['gross'],0);self.err(409,'/admin/finance/bookings/'+b['id']+'/verify',{'amount':'100.25','reference':'X'},KEY);self.finish(d,tid,b);s=self.summary(d);self.assertEqual(s['pendingGross'],10025);self.assertEqual(s['withdrawable'],0);self.verify(b);s=self.summary(d);self.assertEqual((s['gross'],s['commission'],s['net'],s['withdrawable'],s['pendingGross']),(10025,1003,9022,9022,0));self.assertEqual(s['reports']['day']['net'],9022);self.assertEqual(s['reports']['week']['count'],1);self.assertEqual(s['reports']['month']['gross'],10025);self.err(409,'/admin/finance/bookings/'+b['id']+'/verify',{'amount':b['total'],'reference':'OTHER'},KEY)
 def test_cash_is_not_withdrawable_and_settlement(self):
  d,c,a,tid,b=self.ready(method='cash');s=self.summary(d);self.assertEqual((s['cashReceived'],s['cashDebt'],s['withdrawable']),(10025,1003,0));p='/admin/finance/drivers/'+str(a['id'])+'/settle';self.err(409,p,{'currency':'SAR','amount':'10.04','reference':'X'},KEY);self.call(p,{'currency':'SAR','amount':'5','reference':'CASH1'},KEY);self.assertEqual(self.summary(d)['cashDebt'],503);self.call(p,{'currency':'SAR','amount':'5.03','reference':'CASH2'},KEY);self.assertEqual(self.summary(d)['cashDebt'],0);self.assertEqual(self.summary(d)['cashSettled'],1003);self.err(409,p,{'currency':'SAR','amount':'1','reference':'CASH3'},KEY)
 def test_policy_snapshot_and_validation(self):
  d,c,a,tid,b=self.setup_booking();self.call('/admin/finance/policy',{'currency':'SAR','bps':2500},KEY);b2=self.book(self.login('700000003'),tid,[2]);self.assertEqual([r['bps'] for r in self.call('/finance',t=d)['bookings']],[2500,1000]);self.err(400,'/admin/finance/policy',{'currency':'SAR','bps':10001},KEY);self.err(403,'/admin/finance/policy',{'currency':'SAR','bps':0},d)
 def test_currency_separation(self):
  d,c,a,tid,b=self.ready(currency='YER',price='5000');self.assertEqual(self.summary(d,'YER')['withdrawable'],450000);self.assertEqual(self.summary(d)['withdrawable'],0);self.err(409,'/finance/payouts',{'currency':'SAR','amount':'1'},d);self.payout(d,'2000','YER');self.assertEqual(self.summary(d,'YER')['reserved'],200000)
 def test_payout_reservation_paid_and_rejected(self):
  d,c,a,tid,b=self.ready();p=self.payout(d);self.assertEqual(self.summary(d)['withdrawable'],4022);self.err(409,'/finance/payouts',{'currency':'SAR','amount':'41'},d);path='/admin/finance/payouts/'+str(p['id']);self.call(path,{'status':'rejected','reason':'test'},KEY);self.assertEqual(self.summary(d)['withdrawable'],9022);p=self.payout(d);path='/admin/finance/payouts/'+str(p['id']);self.call(path,{'status':'paid','reference':'PAYOUT1'},KEY);s=self.summary(d);self.assertEqual((s['reserved'],s['paid'],s['withdrawable']),(0,5000,4022));self.err(409,path,{'status':'paid','reference':'PAYOUT2'},KEY)
 def test_concurrent_payout_atomic(self):
  d,c,a,tid,b=self.ready();barrier=Barrier(2)
  def race(i):
   barrier.wait(timeout=5)
   try:self.payout(d,'70');return 200
   except ApiError as e:return e.status
  with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual(sorted(pool.map(race,[1,2])),[200,409]);self.assertEqual(self.summary(d)['reserved'],7000)
 def test_wrong_amount_reference_and_permissions(self):
  d,c,a,tid,b=self.setup_booking();self.finish(d,tid,b);path='/admin/finance/bookings/'+b['id']+'/verify';self.err(403,path,{'amount':b['total'],'reference':'X'},d);self.err(403,'/finance',t=c);self.err(409,path,{'amount':'100','reference':'X'},KEY);self.verify(b,'  shared-ref  ');p=self.payout(d);self.err(409,'/admin/finance/payouts/'+str(p['id']),{'status':'paid','reference':'SHARED-REF'},KEY);self.assertEqual(self.summary(d)['reserved'],5000)
 def test_cancel_no_show_and_invalid_method(self):
  d,c,a,tid,b=self.setup_booking();c2=self.login('700000003');self.err(400,'/customer/bookings',{'tripId':tid,'passenger':'Test','seats':[2],'paymentMethod':'free'},c2);b2=self.book(c2,tid,[2]);self.call('/customer/bookings/'+b['id']+'/cancel',{},c);self.call('/trips/'+tid+'/start',{},d);self.call('/bookings/'+b2['id']+'/no-show',{},d);self.call('/trips/'+tid+'/finish',{},d);self.assertEqual(self.summary(d)['gross'],0);self.assertEqual(self.summary(d)['pendingGross'],0);self.err(409,'/admin/finance/bookings/'+b2['id']+'/verify',{'amount':b2['total'],'reference':'X'},KEY)
 def test_old_bookings_not_retroactively_credited(self):
  d,c,a,tid,b=self.setup_booking();self.finish(d,tid,b)
  with closing(self.s.connect()) as db:db.execute('DELETE FROM finance_bookings');db.commit()
  self.s=Store(self.path,KEY);self.assertEqual(self.call('/finance',t=d)['legacyCount'],1);self.assertEqual(self.summary(d)['withdrawable'],0)
 def test_cash_debt_blocks_payout_and_processing(self):
  d,c,a,tid,b=self.setup_booking();c2=self.login('700000003');cash=self.book(c2,tid,[2],paymentMethod='cash');self.call('/trips/'+tid+'/start',{},d)
  for x in (b,cash):self.call('/bookings/'+x['id']+'/board',{},d)
  self.call('/trips/'+tid+'/finish',{},d);self.verify(b);p=self.payout(d);self.verify(cash,'CASHREC');self.assertEqual(self.summary(d)['withdrawable'],0);self.err(409,'/finance/payouts',{'currency':'SAR','amount':'1'},d);self.err(409,'/admin/finance/payouts/'+str(p['id']),{'status':'paid','reference':'PAYOUT'},KEY);self.call('/admin/finance/drivers/'+str(a['id'])+'/settle',{'currency':'SAR','amount':'10.03','reference':'SETTLE'},KEY);self.call('/admin/finance/payouts/'+str(p['id']),{'status':'paid','reference':'PAYOUT'},KEY)
 def test_suspended_driver_and_other_driver_isolation(self):
  d,c,a,tid,b=self.ready();other=self.login('700000003');self.register(other,'700000003','OTHER-PLATE');row=next(x for x in self.call('/admin/drivers',t=KEY)['drivers'] if x['account']['phone']=='700000003');self.call('/admin/driver/'+str(row['id']),{'status':'approved'},KEY);self.assertEqual(self.summary(other)['gross'],0);self.err(409,'/finance/payouts',{'currency':'SAR','amount':'1'},other);p=self.payout(d);self.call('/admin/driver/'+str(a['id']),{'status':'suspended','reason':'test'},KEY);self.err(403,'/finance/payouts',{'currency':'SAR','amount':'1'},d);self.err(409,'/admin/finance/payouts/'+str(p['id']),{'status':'paid','reference':'X'},KEY)
 def test_invalid_amounts(self):
  d,c,a,tid,b=self.ready();
  for amount in ['0','-1','NaN','1e2','1.001','1000000000000000',True,None]:self.err(400,'/finance/payouts',{'currency':'SAR','amount':amount},d)
