"""Private, disposable localhost demo for two installed Darbi test APKs."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta
import json
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from app import Store, make_server, DOCS, PHOTOS, TZ

DRIVER = '700000001'
CUSTOMER = '700000002'
IMG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+kvSAAAAAASUVORK5CYII='

def seed(store):
    """Only called on a newly created disposable database."""
    with closing(store.connect()) as db:
        if db.execute('SELECT COUNT(*) FROM accounts').fetchone()[0]:
            raise ValueError('Refusing to seed a nonempty database')
    def call(path, data=None, token=''):
        return store.api('POST' if data is not None else 'GET', '/api'+path, data or {}, token)
    codes = []
    sink = store.otp_sink
    store.otp_sink = codes.append
    try:
        phone = {'country':'YE','phone':DRIVER}
        call('/auth/request', phone)
        token = call('/auth/verify', {**phone,'code':codes[-1].split()[-1]})['token']
        r = call('/registration', {'profile':{**phone,'name':'سائق تجربة محلية','city':'صنعاء','docs':dict.fromkeys(DOCS,IMG)},'vehicle':{'make':'تويوتا','model':'هايس','year':'2022','plate':'DEMO 001','color':'أبيض','type':'باص صغير','seats':'12','ac':True,'photos':dict.fromkeys(PHOTOS,IMG)}},token)
        vid = r['vehicles'][0]['id']
        aid = call('/admin/drivers',token=store.admin_key)['drivers'][0]['id']
        call('/admin/driver/'+str(aid),{'status':'approved'},store.admin_key)
        call('/admin/vehicle/'+vid,{'status':'approved','internationalPermit':True},store.admin_key)
        today = datetime.now(TZ).date()
        for days,dest,price,stops in [(1,'عدن','100',['تعز']),(3,'الرياض','350',['نجران'])]:
            day = (today+timedelta(days=days)).isoformat()
            arrival = (today+timedelta(days=days+(dest=='الرياض'))).isoformat()
            call('/trips',{'from':'صنعاء','to':dest,'date':day,'time':'08:00','arrivalDate':arrival,'arrivalTime':'17:00','mode':'مشترك','vehicleId':vid,'seats':6,'price':price,'currency':'SAR','stops':stops,'notes':'رحلة وهمية للاختبار فقط'},token)
        call('/logout',{},token)
        # Remove only the initial seed OTP; later logins retain normal rate limits.
        with closing(store.connect()) as db, db:
            db.execute('DELETE FROM otp WHERE country=? AND phone=?',('YE',DRIVER))
    finally:
        store.otp_sink = sink


def check(store, http, codes):
    """Exercise the seeded demo over real HTTP without an Android device."""
    thread = Thread(target=http.serve_forever,daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{http.server_port}'
    def call(path,data=None,token=''):
        req = Request(base+'/api'+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json',**({'Authorization':'Bearer '+token} if token else {})})
        with urlopen(req,timeout=5) as response:
            return json.load(response)
    def login(number):
        p={'country':'YE','phone':number}
        call('/auth/request',p)
        return call('/auth/verify',{**p,'code':codes[-1].split()[-1]})['token']
    try:
        assert http.server_address[0]=='127.0.0.1'
        driver=login(DRIVER); customer=login(CUSTOMER)
        assert call('/me',token=driver)['driver']['status']=='approved'
        trips=call('/customer/trips',token=customer)['trips']
        assert len(trips)==2 and {t['to'] for t in trips}=={'عدن','الرياض'}
        trip=next(t for t in trips if t['to']=='عدن')
        call('/customer/profile',{'name':'راكب تجربة محلية'},customer)
        booking=call('/customer/bookings',{'tripId':trip['id'],'passenger':'راكب اختبار','seats':[1],'paymentMethod':'cash'},customer)
        visible=next(t for t in call('/me',token=driver)['trips'] if t['id']==trip['id'])
        assert visible['occupiedSeats']==[1]
        call('/customer/bookings/'+booking['id']+'/cancel',{},customer)
        visible=next(t for t in call('/me',token=driver)['trips'] if t['id']==trip['id'])
        assert visible['occupiedSeats']==[]
        try:
            call('/admin/drivers',token=customer)
        except HTTPError as e:
            assert e.code==403
        else:
            raise AssertionError('Unauthorized admin request accepted')
        print('PASS: loopback, OTP, driver approval, two routes, booking sync, cancellation, admin isolation')
    finally:
        http.shutdown();thread.join(timeout=5)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Run HTTP smoke test and exit')
    args=parser.parse_args()
    codes=[]
    key=secrets.token_urlsafe(32)
    with TemporaryDirectory(prefix='darbi-phone-demo-') as tmp:
        store=Store(Path(tmp)/'demo.sqlite3',key,codes.append if args.check else lambda line: print(line,flush=True))
        seed(store)
        with make_server(store,0 if args.check else 8765) as http:
            if args.check:
                check(store,http,codes)
            else:
                print('DARBI LOCAL DEMO ONLY - fake data only; database is discarded on normal exit.',flush=True)
                print(f'Driver: +967 {DRIVER} | Customer: +967 {CUSTOMER}',flush=True)
                print('OTP codes appear below when requested. No SMS is sent.',flush=True)
                print('Admin: http://127.0.0.1:8765/admin\nAdmin key: '+key,flush=True)
                print('Do not enter real documents, phone numbers, payments or GPS locations.',flush=True)
                try:
                    http.serve_forever()
                except KeyboardInterrupt:
                    print('\nDemo stopped.',flush=True)

if __name__=='__main__':
    main()
