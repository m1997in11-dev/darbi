"""Local development server only. Never expose to the Internet or upload real documents."""
import math, base64, binascii, hashlib, hmac, json, os, re, secrets, sqlite3, time, unicodedata, socket, threading
from contextlib import closing
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation

ROOT=Path(__file__).resolve().parents[1]
YE='صنعاء عدن تعز إب الحديدة ذمار مأرب سيئون المكلا عتق لحج أبين الضالع حجة عمران صعدة البيضاء المهرة'.split()
SA=['الرياض','الدمام','جدة','مكة','المدينة المنورة','الطائف','نجران','جازان','أبها','خميس مشيط']
CITIES={'YE':YE,'SA':SA}
DOCS=['الصورة الشخصية','الهوية أو جواز السفر','رخصة القيادة']
PHOTOS=['الأمامية','الخلفية','الجانبية','المقاعد الداخلية','ملكية المركبة']
TYPES=['سيارة صغيرة','دفع رباعي','باص صغير','باص كبير']
LIMIT=28*1024*1024
SCHEMA='''
CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY, country TEXT NOT NULL, phone TEXT NOT NULL, UNIQUE(country,phone));
CREATE TABLE IF NOT EXISTS otp(country TEXT,phone TEXT,digest TEXT,expires INTEGER,attempts INTEGER,issued INTEGER,PRIMARY KEY(country,phone));
CREATE TABLE IF NOT EXISTS sessions(digest TEXT PRIMARY KEY,account_id INTEGER REFERENCES accounts(id),expires INTEGER);
CREATE TABLE IF NOT EXISTS drivers(account_id INTEGER PRIMARY KEY REFERENCES accounts(id),profile TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',reason TEXT NOT NULL DEFAULT '',online INTEGER NOT NULL DEFAULT 0,location TEXT,updated INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS vehicles(id INTEGER PRIMARY KEY,account_id INTEGER NOT NULL REFERENCES drivers(account_id),country TEXT NOT NULL,plate_key TEXT NOT NULL,details TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',reason TEXT NOT NULL DEFAULT '',permit INTEGER NOT NULL DEFAULT 0,UNIQUE(country,plate_key));
CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY,account_id INTEGER NOT NULL REFERENCES accounts(id),vehicle_id INTEGER REFERENCES vehicles(id),kind TEXT NOT NULL,mime TEXT NOT NULL,content BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor TEXT NOT NULL,action TEXT NOT NULL,target TEXT NOT NULL,details TEXT NOT NULL,at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS trips(id INTEGER PRIMARY KEY,account_id INTEGER NOT NULL REFERENCES drivers(account_id),vehicle_id INTEGER NOT NULL REFERENCES vehicles(id),details TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'مجدولة');
CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY,trip_id INTEGER NOT NULL REFERENCES trips(id),account_id INTEGER NOT NULL REFERENCES accounts(id),details TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'confirmed',created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS booking_trip_idx ON bookings(trip_id,status);
CREATE UNIQUE INDEX IF NOT EXISTS booking_active_customer ON bookings(trip_id,account_id) WHERE status IN ('confirmed','boarded','completed');
CREATE TABLE IF NOT EXISTS seat_claims(trip_id INTEGER NOT NULL REFERENCES trips(id),seat INTEGER NOT NULL,booking_id INTEGER NOT NULL REFERENCES bookings(id),PRIMARY KEY(trip_id,seat));
CREATE INDEX IF NOT EXISTS booking_account_idx ON bookings(account_id);
CREATE TABLE IF NOT EXISTS trip_tracking(trip_id INTEGER PRIMARY KEY REFERENCES trips(id),session TEXT NOT NULL,point TEXT NOT NULL,updated INTEGER NOT NULL);

CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY,account_id INTEGER NOT NULL REFERENCES accounts(id),kind TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,event_key TEXT NOT NULL,created INTEGER NOT NULL,read_at INTEGER,UNIQUE(account_id,event_key));
CREATE INDEX IF NOT EXISTS notifications_account_idx ON notifications(account_id,id);
CREATE TABLE IF NOT EXISTS support_tickets(id INTEGER PRIMARY KEY,account_id INTEGER NOT NULL REFERENCES accounts(id),subject TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open',created INTEGER NOT NULL,updated INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS comm_messages(id INTEGER PRIMARY KEY,booking_id INTEGER REFERENCES bookings(id),ticket_id INTEGER REFERENCES support_tickets(id),sender TEXT NOT NULL,sender_account INTEGER REFERENCES accounts(id),body TEXT NOT NULL,mime TEXT,content BLOB,created INTEGER NOT NULL,CHECK((booking_id IS NULL) != (ticket_id IS NULL)));
CREATE INDEX IF NOT EXISTS comm_booking_idx ON comm_messages(booking_id,id);
CREATE INDEX IF NOT EXISTS comm_ticket_idx ON comm_messages(ticket_id,id);

CREATE TABLE IF NOT EXISTS finance_policy(currency TEXT PRIMARY KEY,bps INTEGER NOT NULL CHECK(bps BETWEEN 0 AND 10000));
INSERT OR IGNORE INTO finance_policy VALUES('SAR',1000),('YER',1000);
CREATE TABLE IF NOT EXISTS finance_refs(ref TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS finance_bookings(booking_id INTEGER PRIMARY KEY REFERENCES bookings(id),currency TEXT NOT NULL CHECK(currency IN ('SAR','YER')),gross INTEGER NOT NULL CHECK(gross>0),fee INTEGER NOT NULL CHECK(fee>=0 AND fee<=gross),bps INTEGER NOT NULL,method TEXT NOT NULL CHECK(method IN ('cash','electronic')),verified_at INTEGER,reference TEXT REFERENCES finance_refs(ref));
CREATE TABLE IF NOT EXISTS finance_payouts(id INTEGER PRIMARY KEY,driver_id INTEGER NOT NULL REFERENCES drivers(account_id),currency TEXT NOT NULL CHECK(currency IN ('SAR','YER')),amount INTEGER NOT NULL CHECK(amount>0),status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','paid','rejected')),created INTEGER NOT NULL,resolved INTEGER,reference TEXT REFERENCES finance_refs(ref),reason TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS finance_payout_driver ON finance_payouts(driver_id,currency,status);
CREATE TABLE IF NOT EXISTS finance_settlements(id INTEGER PRIMARY KEY,driver_id INTEGER NOT NULL REFERENCES drivers(account_id),currency TEXT NOT NULL CHECK(currency IN ('SAR','YER')),amount INTEGER NOT NULL CHECK(amount>0),reference TEXT NOT NULL REFERENCES finance_refs(ref),created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS finance_settle_driver ON finance_settlements(driver_id,currency);

CREATE TABLE IF NOT EXISTS ratings(id INTEGER PRIMARY KEY,booking_id INTEGER NOT NULL REFERENCES bookings(id),author_id INTEGER NOT NULL REFERENCES accounts(id),recipient_id INTEGER NOT NULL REFERENCES accounts(id),role TEXT NOT NULL CHECK(role IN ('driver','customer')),overall INTEGER NOT NULL CHECK(overall BETWEEN 1 AND 5),cleanliness INTEGER CHECK(cleanliness BETWEEN 1 AND 5),comfort INTEGER CHECK(comfort BETWEEN 1 AND 5),punctuality INTEGER CHECK(punctuality BETWEEN 1 AND 5),comment TEXT NOT NULL DEFAULT '',created INTEGER NOT NULL,visible INTEGER NOT NULL DEFAULT 1 CHECK(visible IN (0,1)),moderation_reason TEXT NOT NULL DEFAULT '',UNIQUE(booking_id,author_id),CHECK(author_id<>recipient_id));
CREATE INDEX IF NOT EXISTS ratings_recipient ON ratings(recipient_id,role,visible);
CREATE TABLE IF NOT EXISTS rating_reports(id INTEGER PRIMARY KEY,rating_id INTEGER NOT NULL REFERENCES ratings(id),reporter_id INTEGER NOT NULL REFERENCES accounts(id),reason TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','resolved','dismissed')),created INTEGER NOT NULL,resolved INTEGER,decision TEXT NOT NULL DEFAULT '',UNIQUE(rating_id,reporter_id));

CREATE TABLE IF NOT EXISTS customer_profiles(account_id INTEGER PRIMARY KEY REFERENCES accounts(id),name TEXT NOT NULL DEFAULT '',referral_code TEXT NOT NULL UNIQUE,referrer_id INTEGER REFERENCES accounts(id),created INTEGER NOT NULL,CHECK(referrer_id IS NULL OR referrer_id<>account_id));
CREATE INDEX IF NOT EXISTS customer_referrer ON customer_profiles(referrer_id);
'''
class ApiError(Exception):
 def __init__(self,status,message): self.status=status; self.message=message

def need(cond,msg,status=400):
 if not cond: raise ApiError(status,msg)
def digits(v): return str(v or '').translate(str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹','01234567890123456789')).strip()
def text(v,limit=120):
 need(isinstance(v,str) and 0<len(v.strip())<=limit,'بيانات نصية غير صالحة');return v.strip()
def num(v,lo,hi):
 v=digits(v);need(bool(re.fullmatch(r'[0-9]{1,19}',v)),'قيمة رقمية غير صالحة');i=int(v);need(lo<=i<=hi,'قيمة خارج النطاق');return i
def phone(data):
 c=data.get('country');p=digits(data.get('phone'));need(c in CITIES and re.fullmatch(('7' if c=='YE' else '5')+r'\d{8}',p,flags=re.ASCII),'رقم هاتف غير صالح');return c,p
def loc(v):
 if v is None:return None
 need(isinstance(v,dict),'موقع غير صالح');a,b=v.get('lat'),v.get('lng');need(type(a) in (float,int) and type(b) in (float,int) and -90<=a<=90 and -180<=b<=180,'موقع غير صالح');return {'lat':a,'lng':b}
TRACK_TTL=120
TRACK_INTERVAL=10
def gps_point(data):
 need(isinstance(data,dict),'موقع غير صالح');p=loc(data);accuracy=data.get('accuracy');need(accuracy is None or (type(accuracy) in (float,int) and math.isfinite(accuracy) and 0<=accuracy<=100000),'دقة غير صالحة');p['accuracy']=accuracy;return p
def distance_km(a,b):
 if not a or not b:return None
 p,q=math.radians(a['lat']),math.radians(b['lat']);dp=q-p;dl=math.radians(b['lng']-a['lng']);h=math.sin(dp/2)**2+math.cos(p)*math.cos(q)*math.sin(dl/2)**2;return round(6371*2*math.asin(min(1,math.sqrt(max(0,h)))),1)
def image(v):
 need(isinstance(v,str) and len(v)<2_800_000,'حجم الصورة يتجاوز الحد (2 MB)')
 m=re.fullmatch(r'data:(image/(?:png|jpeg|webp));base64,([A-Za-z0-9+/=]+)',v);need(m,'صورة غير صالحة')
 try:b=base64.b64decode(m[2],validate=True)
 except (ValueError,binascii.Error):raise ApiError(400,'صورة غير صالحة')
 mime=m[1];need(0<len(b)<=2*1024*1024 and ((mime=='image/png' and b.startswith(b'\x89PNG\r\n\x1a\n')) or (mime=='image/jpeg' and b.startswith(b'\xff\xd8\xff')) or (mime=='image/webp' and b[:4]==b'RIFF' and b[8:12]==b'WEBP')),'صيغة الصورة غير صالحة');return mime,b
def images(v,keys):
 need(isinstance(v,dict) and set(v)==set(keys),'أكمل جميع الصور المطلوبة');return [(k,*image(v[k])) for k in keys]
def profile(data,account):
 need(isinstance(data,dict),'بيانات السائق غير صالحة');c,p=phone(data);need((c,p)==(account['country'],account['phone']),'رقم الهاتف لا يطابق الحساب المؤكد');n=text(data.get('name'));need(len(n.split())>=3,'أدخل الاسم الثلاثي على الأقل');city=data.get('city');need(city in CITIES[c],'مدينة غير صالحة');return {'name':n,'country':c,'phone':p,'city':city,'location':loc(data.get('location'))},images(data.get('docs'),DOCS)
def vehicle(data,country):
 need(isinstance(data,dict),'بيانات المركبة غير صالحة');typ=data.get('type');need(typ in TYPES,'نوع مركبة غير صالح');plate=text(data.get('plate'),40);key=''.join(ch for ch in unicodedata.normalize('NFKC',digits(plate)).casefold() if ch.isalnum());need(key,'رقم لوحة غير صالح');d={k:text(data.get(k),80) for k in ('make','model','color')};d.update(plate=plate,type=typ,year=num(data.get('year'),1990,datetime.now().year+1),seats=num(data.get('seats'),1,60),ac=data.get('ac') is True);return d,key,images(data.get('photos'),PHOTOS)
TZ=timezone(timedelta(hours=3))
def trip_time(day,hour):
 need(isinstance(day,str) and isinstance(hour,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',day) and re.fullmatch(r'\d{2}:\d{2}',hour),'تاريخ أو وقت غير صالح')
 try:return int(datetime.fromisoformat(day+'T'+hour).replace(tzinfo=TZ).timestamp())
 except (ValueError,OverflowError):raise ApiError(400,'تاريخ أو وقت غير صالح')
def city_country(city):return next((c for c,cs in CITIES.items() if city in cs),None)
def valid_trip(data,v):
 origin,dest=data.get('from'),data.get('to');a,b=city_country(origin),city_country(dest)
 need(a and b and origin!=dest and (a!=b or a=='YE'),'مسار غير مدعوم')
 need(a==b or v['permit'],'الرحلات الدولية تحتاج تصريحاً معتمداً',403)
 start=trip_time(data.get('date'),data.get('time'));end=trip_time(data.get('arrivalDate'),data.get('arrivalTime'))
 need(now()<start<=now()+366*86400 and start<end<=start+14*86400,'اختر وقت مغادرة مستقبلي ووصولاً بعده خلال 14 يوماً')
 mode=data.get('mode');need(mode in ('مشترك','خاص'),'نوع الحجز غير صالح');capacity=json.loads(v['details'])['seats'];seats=num(data.get('seats'),1,capacity)
 need(mode!='خاص' or seats==capacity,'الحجز الخاص يتطلب كامل سعة المركبة')
 currency=data.get('currency');need(currency in ('YER','SAR'),'عملة غير صالحة')
 raw=digits(data.get('price'));need(re.fullmatch(r'[0-9]{1,8}(?:\.[0-9]{1,2})?',raw),'السعر غير صالح');price=Decimal(raw);need(Decimal('0')<price<=Decimal('10000000'),'السعر خارج النطاق')
 stops=data.get('stops',[]);need(isinstance(stops,list) and len(stops)<=8 and all(isinstance(x,str) and city_country(x) for x in stops),'محطات غير صالحة');route=[origin,*stops,dest];need(len(set(route))==len(route),'لا تكرر مدينة في المسار');need(a!=b or all(city_country(x)==a for x in route),'المحطات المحلية داخل اليمن فقط');need(a==b or all(city_country(route[i])==a or city_country(route[i+1])==b for i in range(len(route)-1)),'لا يمكن إعادة عبور الحدود في الرحلة نفسها')
 notes=data.get('notes','');need(isinstance(notes,str) and len(notes)<=500,'الملاحظات طويلة أو غير صالحة')
 return {'from':origin,'to':dest,'date':data['date'],'time':data['time'],'arrivalDate':data['arrivalDate'],'arrivalTime':data['arrivalTime'],'departureTs':start,'arrivalTs':end,'mode':mode,'vehicleId':str(v['id']),'seats':seats,'price':float(price),'currency':currency,'notes':notes.strip(),'stops':stops,'kind':'international' if a!=b else 'local','destinationPoint':loc(data.get('destinationPoint'))}
def dump(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def digest(v):return hashlib.sha256(v.encode()).hexdigest()
def valid_token(token):return isinstance(token,str) and bool(re.fullmatch(r'[!-~]{1,128}',token))
def reject_constant(value):raise ValueError('Non-finite JSON number')
def unique_object(pairs):
 result={}
 for k,v in pairs:
  if k in result:raise ValueError('Duplicate JSON field')
  result[k]=v
 return result
def page_csp(html):
 hashes=["'sha256-"+base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()+"'" for code in re.findall(r'<script(?:\s[^>]*)?>(.*?)</script\s*>',html,re.I|re.S)]
 return "default-src 'none'; script-src "+' '.join(hashes)+"; style-src 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; base-uri 'none'; object-src 'none'; form-action 'none'; frame-ancestors 'none'"

def now():return int(time.time())
class Store:
 def __init__(self,path,admin_key,otp_sink=print):
  self.path=Path(path);self.admin_key=admin_key;self.otp_secret=secrets.token_bytes(32);self.otp_sink=otp_sink
  self.path.parent.mkdir(parents=True,exist_ok=True)
  with closing(self.connect()) as db:db.executescript(SCHEMA)
  os.chmod(self.path,0o600)
 def connect(self):
  db=sqlite3.connect(self.path,timeout=10);db.row_factory=sqlite3.Row;db.execute('PRAGMA foreign_keys=ON');return db
 def otp_digest(self,c,p,code):return hmac.new(self.otp_secret,(c+p+code).encode(),hashlib.sha256).hexdigest()
 def audit(self,db,actor,action,target,details=''):
  db.execute('INSERT INTO audit(actor,action,target,details,at) VALUES(?,?,?,?,?)',(actor,action,str(target),details,now()))
 def auth(self,db,token):
  need(valid_token(token),'سجل الدخول مجدداً',401)
  row=db.execute('SELECT a.* FROM accounts a JOIN sessions s ON s.account_id=a.id WHERE s.digest=? AND s.expires>?',(digest(token),now())).fetchone();need(row,'سجل الدخول مجدداً',401);return row
 def driver(self,db,aid):return db.execute('SELECT * FROM drivers WHERE account_id=?',(aid,)).fetchone()
 def vehicle_out(self,row):return {**json.loads(row['details']),'id':str(row['id']),'status':row['status'],'reason':row['reason'],'internationalPermit':bool(row['permit'])}
 def snapshot(self,db,a):
  d=self.driver(db,a['id']);result={'account':{'country':a['country'],'phone':a['phone']},'driver':None,'vehicles':[],'trips':[]}
  if d:
   result.update(driver={**json.loads(d['profile']),'status':d['status'],'reason':d['reason'],'online':bool(d['online']),'workLocation':json.loads(d['location']) if d['location'] else None},vehicles=[self.vehicle_out(v) for v in db.execute('SELECT * FROM vehicles WHERE account_id=? ORDER BY id',(a['id'],))],trips=[self.trip_out(db,t,include_bookings=True) for t in db.execute('SELECT * FROM trips WHERE account_id=? ORDER BY id DESC',(a['id'],))])
  return result
 def add_vehicle(self,db,a,v):
  d,key,photos=vehicle(v,a['country'])
  try:vid=db.execute('INSERT INTO vehicles(account_id,country,plate_key,details) VALUES(?,?,?,?)',(a['id'],a['country'],key,dump(d))).lastrowid
  except sqlite3.IntegrityError:raise ApiError(409,'رقم اللوحة مسجل مسبقاً في هذه الدولة')
  for k,m,b in photos:db.execute('INSERT INTO documents(account_id,vehicle_id,kind,mime,content) VALUES(?,?,?,?,?)',(a['id'],vid,k,m,b))
  self.audit(db,a['id'],'vehicle.submit',vid);return vid
 def trip_out(self,db,t,include_bookings=False):
  d=json.loads(t['details']);taken=[r[0] for r in db.execute('SELECT seat FROM seat_claims WHERE trip_id=? ORDER BY seat',(t['id'],))]
  r={**d,'id':str(t['id']),'status':t['status'],'occupiedSeats':taken,'availableSeats':max(0,d['seats']-len(taken))}
  if include_bookings:r['bookings']=[self.booking_out(b) for b in db.execute('SELECT * FROM bookings WHERE trip_id=? ORDER BY id',(t['id'],))]
  return r
 def booking_out(self,b):return {**json.loads(b['details']),'id':str(b['id']),'tripId':str(b['trip_id']),'status':b['status']}
 def trip_row(self,db,tid):
  t=db.execute('SELECT * FROM trips WHERE id=?',(tid,)).fetchone();need(t,'الرحلة غير موجودة',404);return t
 def operational(self,db,t):
  d=self.driver(db,t['account_id']);v=db.execute('SELECT * FROM vehicles WHERE id=?',(t['vehicle_id'],)).fetchone();details=json.loads(t['details']);return bool(d and d['status']=='approved' and v and v['status']=='approved' and (details.get('kind')!='international' or v['permit']))
 def tracking_view(self,db,t):
  empty={'active':False,'point':None,'updatedAt':None,'expiresAt':None,'directKm':None};r=db.execute('SELECT * FROM trip_tracking WHERE trip_id=?',(t['id'],)).fetchone()
  if not r or t['status']!='جارية' or not self.operational(db,t) or now()-r['updated']>=TRACK_TTL or not db.execute('SELECT 1 FROM sessions WHERE digest=? AND expires>?',(r['session'],now())).fetchone():return empty
  point=json.loads(r['point']);return {'active':True,'point':point,'updatedAt':r['updated'],'expiresAt':r['updated']+TRACK_TTL,'directKm':distance_km(point,json.loads(t['details']).get('destinationPoint'))}
 def tracking_api(self,db,t,aid,token,action,data):
  need(t['account_id']==aid,'الرحلة لا تخص حسابك',403)
  if action=='stop':db.execute('DELETE FROM trip_tracking WHERE trip_id=?',(t['id'],));return self.tracking_view(db,t)
  if action=='view':return self.tracking_view(db,t)
  need(t['status']=='جارية' and self.operational(db,t),'المشاركة متاحة للرحلات الجارية المعتمدة فقط',403)
  point=gps_point(data.get('point'));r=db.execute('SELECT * FROM trip_tracking WHERE trip_id=?',(t['id'],)).fetchone()
  if action=='start':need(data.get('consent') is True,'يلزم الموافقة الصريحة على مشاركة الموقع',400)
  else:
   need(r and r['session']==digest(token) and now()-r['updated']<TRACK_TTL,'انتهت مشاركة الموقع؛ ابدأ من جديد',409);need(now()-r['updated']>=TRACK_INTERVAL,'انتظر قليلاً قبل تحديث الموقع',429)
  db.execute('INSERT INTO trip_tracking VALUES(?,?,?,?) ON CONFLICT(trip_id) DO UPDATE SET session=excluded.session,point=excluded.point,updated=excluded.updated',(t['id'],digest(token),dump(point),now()))
  return self.tracking_view(db,t)
 def notify(self,db,aid,kind,title,body,key):
  db.execute('INSERT OR IGNORE INTO notifications(account_id,kind,title,body,event_key,created) VALUES(?,?,?,?,?,?)',(aid,kind,title,body,key,now()))
 def booking_event(self,db,b,kind):
  t=self.trip_row(db,b['trip_id']);d=json.loads(t['details']);route=d['from']+' — '+d['to'];bid=b['id'];events={'create':('حجز جديد','تم تأكيد حجزك'),'cancel':('إلغاء الحجز','تم إلغاء حجزك'),'trip_cancel':('إلغاء رحلة محجوزة','تم إلغاء الرحلة وحجزك'),'start':('بدأت الرحلة','بدأت رحلتك'),'finish':('انتهت الرحلة','اكتملت رحلتك')};driver_title,customer_title=events[kind]
  if kind in ('create','cancel'):self.notify(db,t['account_id'],'booking',driver_title,route+' · حجز '+str(bid),f'booking:{bid}:{kind}:driver')
  self.notify(db,b['account_id'],'booking',customer_title,route+' · حجز '+str(bid),f'booking:{bid}:{kind}:customer')
 def sync_reminders(self,db,aid):
  for t in db.execute("SELECT * FROM trips WHERE status='مجدولة'"):
   d=json.loads(t['details']);departure=d.get('departureTs',0)
   if not 0<departure-now()<=7200 or not self.operational(db,t):continue
   eligible=t['account_id']==aid or db.execute("SELECT 1 FROM bookings WHERE trip_id=? AND account_id=? AND status='confirmed'",(t['id'],aid)).fetchone()
   if eligible:self.notify(db,aid,'reminder','اقترب موعد المغادرة',d['from']+' — '+d['to']+' · '+d['date']+' '+d['time'],f'reminder:{t["id"]}:{aid}')
 def chat_context(self,db,bid,aid):
  b=db.execute('SELECT * FROM bookings WHERE id=?',(bid,)).fetchone();need(b,'الحجز غير موجود',404);t=self.trip_row(db,b['trip_id']);need(aid in (b['account_id'],t['account_id']),'المحادثة لا تخص حسابك',403);return b,t
 def ticket_context(self,db,tid,aid,admin=False):
  t=db.execute('SELECT * FROM support_tickets WHERE id=?',(tid,)).fetchone();need(t,'التذكرة غير موجودة',404);need(admin or t['account_id']==aid,'التذكرة لا تخص حسابك',403);return t
 def messages_out(self,db,field,id):
  assert field in ('booking_id','ticket_id')
  rows=db.execute(f'SELECT id,sender,body,mime,created FROM comm_messages WHERE {field}=? ORDER BY id DESC LIMIT 100',(id,)).fetchall();return [{'id':str(r['id']),'sender':r['sender'],'body':r['body'],'hasImage':bool(r['mime']),'created':r['created']} for r in reversed(rows)]
 def message_add(self,db,field,id,sender,aid,data):
  assert field in ('booking_id','ticket_id')
  body=data.get('body','');need(isinstance(body,str) and len(body)<=2000,'الرسالة طويلة أو غير صالحة');body=body.strip();attachment=data.get('image');need(body or attachment,'اكتب رسالة أو أرفق صورة');mime,content=image(attachment) if attachment else (None,None)
  count=db.execute('SELECT COUNT(*) FROM comm_messages WHERE sender_account IS ? AND created>?',(aid,now()-60)).fetchone()[0];need(count<30,'رسائل كثيرة، حاول بعد دقيقة',429)
  return db.execute(f'INSERT INTO comm_messages({field},sender,sender_account,body,mime,content,created) VALUES(?,?,?,?,?,?,?)',(id,sender,aid,body,mime,content,now())).lastrowid
 def message_image(self,db,mid,aid,admin=False):
  r=db.execute('SELECT * FROM comm_messages WHERE id=?',(mid,)).fetchone();need(r and r['mime'],'الصورة غير موجودة',404)
  if r['booking_id'] is not None:
   need(not admin,'صور المحادثات الخاصة ليست متاحة للإدارة في هذا الإصدار',403);self.chat_context(db,r['booking_id'],aid)
  else:self.ticket_context(db,r['ticket_id'],aid,admin)
  return {'image':'data:'+r['mime']+';base64,'+base64.b64encode(r['content']).decode()}
 def ticket_out(self,r):return {'id':str(r['id']),'subject':r['subject'],'status':r['status'],'created':r['created'],'updated':r['updated']}
 def comm_api(self,db,aid,method,path,data,admin=False):
  if not admin and path=='/api/notifications' and method=='GET':
   rows=db.execute('SELECT id,kind,title,body,created,read_at FROM notifications WHERE account_id=? ORDER BY id DESC LIMIT 100',(aid,)).fetchall();unread=db.execute('SELECT COUNT(*) FROM notifications WHERE account_id=? AND read_at IS NULL',(aid,)).fetchone()[0];return {'items':[dict(r) for r in rows],'unread':unread}
  if not admin and path=='/api/notifications/sync' and method=='POST':self.sync_reminders(db,aid);return {'ok':True}
  if not admin and path=='/api/notifications/read' and method=='POST':
   ids=data.get('ids');need(isinstance(ids,list) and 1<=len(ids)<=100,'حدد الإشعارات');ids=[num(i,1,2**63-1) for i in ids];db.executemany('UPDATE notifications SET read_at=COALESCE(read_at,?) WHERE account_id=? AND id=?',[(now(),aid,i) for i in ids]);return {'ok':True}
  if not admin and path=='/api/chats' and method=='GET':
   rows=[]
   for b in db.execute('SELECT b.* FROM bookings b JOIN trips t ON t.id=b.trip_id WHERE b.account_id=? OR t.account_id=? ORDER BY b.id DESC LIMIT 100',(aid,aid)):
    t=self.trip_row(db,b['trip_id']);d=json.loads(b['details']);role='customer' if b['account_id']==aid else 'driver';rows.append({'id':str(b['id']),'role':role,'name':d['passenger'] if role=='driver' else 'سائق الرحلة','route':d['from']+' — '+d['to'],'status':b['status'],'writable':b['status'] in ('confirmed','boarded') and t['status'] in ('مجدولة','جارية') and self.operational(db,t)})
   return {'chats':rows}
  m=re.fullmatch(r'/api/chats/(\d+)',path)
  if m and not admin:
   b,t=self.chat_context(db,int(m[1]),aid);role='customer' if b['account_id']==aid else 'driver';writable=b['status'] in ('confirmed','boarded') and t['status'] in ('مجدولة','جارية') and self.operational(db,t)
   if method=='POST':
    need(writable,'المحادثة للقراءة فقط بعد انتهاء الحجز أو إيقاف الرحلة',409);mid=self.message_add(db,'booking_id',b['id'],role,aid,data);other=t['account_id'] if role=='customer' else b['account_id'];self.notify(db,other,'chat','رسالة جديدة','رسالة في الحجز '+str(b['id']),f'message:{mid}')
   return {'messages':self.messages_out(db,'booking_id',b['id']),'role':role,'writable':writable}
  prefix='/api/admin/support' if admin else '/api/support'
  if path==prefix:
   if method=='POST':
    need(not admin,'غير مسموح',403);subject=text(data.get('subject'),120);need(db.execute("SELECT COUNT(*) FROM support_tickets WHERE account_id=? AND status='open'",(aid,)).fetchone()[0]<5,'لديك خمس تذاكر دعم مفتوحة',409);tid=db.execute('INSERT INTO support_tickets(account_id,subject,created,updated) VALUES(?,?,?,?)',(aid,subject,now(),now())).lastrowid;self.message_add(db,'ticket_id',tid,'user',aid,data);return {'id':str(tid)}
   rows=db.execute('SELECT * FROM support_tickets ORDER BY updated DESC,id DESC LIMIT 100') if admin else db.execute('SELECT * FROM support_tickets WHERE account_id=? ORDER BY updated DESC,id DESC LIMIT 100',(aid,));return {'tickets':[self.ticket_out(r) for r in rows]}
  m=re.fullmatch(re.escape(prefix)+r'/(\d+)(/close)?',path)
  if m:
   t=self.ticket_context(db,int(m[1]),aid,admin)
   if m[2]:
    need(admin and method=='POST','صلاحية الإدارة مطلوبة',403);need(t['status']=='open','التذكرة مغلقة',409);db.execute("UPDATE support_tickets SET status='closed',updated=? WHERE id=?",(now(),t['id']));self.notify(db,t['account_id'],'support','تم إغلاق تذكرة الدعم',t['subject'],f'ticket:{t["id"]}:closed');self.audit(db,'admin','support.close',t['id']);return {'ok':True}
   if method=='POST':
    need(t['status']=='open','التذكرة مغلقة',409);mid=self.message_add(db,'ticket_id',t['id'],'admin' if admin else 'user',None if admin else aid,data);db.execute('UPDATE support_tickets SET updated=? WHERE id=?',(now(),t['id']));
    if admin:self.notify(db,t['account_id'],'support','رد جديد من الدعم',t['subject'],f'message:{mid}');self.audit(db,'admin','support.reply',t['id'])
   return {'ticket':self.ticket_out(self.ticket_context(db,t['id'],aid,admin)),'messages':self.messages_out(db,'ticket_id',t['id']),'writable':t['status']=='open'}
  m=re.fullmatch(r'/api/'+('admin/' if admin else '')+r'message-image/(\d+)',path)
  if m and method=='GET':return self.message_image(db,int(m[1]),aid,admin)
  raise ApiError(404,'مسار غير موجود')
 def cancel_trip(self,db,t,actor):
  need(t['status']=='مجدولة','لا يمكن إلغاء رحلة بعد بدئها',409);
  for b in db.execute("SELECT * FROM bookings WHERE trip_id=? AND status='confirmed'",(t['id'],)):self.booking_event(db,b,'trip_cancel')
  db.execute("UPDATE trips SET status='ملغاة' WHERE id=?",(t['id'],));db.execute("UPDATE bookings SET status='canceled' WHERE trip_id=? AND status='confirmed'",(t['id'],));db.execute('DELETE FROM seat_claims WHERE trip_id=?',(t['id'],));self.audit(db,actor,'trip.cancel',t['id'])
 def publish_trip(self,db,aid,data,d):
  need(d and d['status']=='approved','حساب السائق غير معتمد',403)
  vid=num(data.get('vehicleId'),1,2**63-1);v=db.execute('SELECT * FROM vehicles WHERE id=? AND account_id=?',(vid,aid)).fetchone();need(v and v['status']=='approved','اختر مركبة تملكها ومعتمدة',403);details=valid_trip(data,v)
  for t in db.execute("SELECT * FROM trips WHERE (account_id=? OR vehicle_id=?) AND status IN ('مجدولة','جارية')",(aid,vid)):
   old=json.loads(t['details']);need('departureTs' in old and 'arrivalTs' in old,'توجد رحلة قديمة بحاجة لمراجعة الإدارة',409)
   need(not(details['departureTs']<old['arrivalTs'] and old['departureTs']<details['arrivalTs']),'الوقت يتعارض مع رحلة موجودة',409)
  tid=db.execute('INSERT INTO trips(account_id,vehicle_id,details) VALUES(?,?,?)',(aid,vid,dump(details))).lastrowid;self.audit(db,aid,'trip.publish',tid)
 def trip_transition(self,db,t,aid,action):
  need(t['account_id']==aid,'الرحلة لا تخص حسابك',403)
  if action=='cancel':self.cancel_trip(db,t,aid);return
  if action=='start':
   need(self.operational(db,t),'السائق أو المركبة أو التصريح غير معتمد',403);need(t['status']=='مجدولة','الرحلة غير مجدولة',409)
   need(not db.execute("SELECT 1 FROM trips WHERE account_id=? AND status='جارية'",(aid,)).fetchone(),'لديك رحلة جارية بالفعل',409)
   db.execute("UPDATE trips SET status='جارية' WHERE id=?",(t['id'],))
   for b in db.execute("SELECT * FROM bookings WHERE trip_id=? AND status='confirmed'",(t['id'],)):self.booking_event(db,b,'start')
  elif action=='finish':
   need(t['status']=='جارية','الرحلة غير جارية',409);need(not db.execute("SELECT 1 FROM bookings WHERE trip_id=? AND status='confirmed'",(t['id'],)).fetchone(),'حدد حالة جميع الركاب أولاً: صعد أو لم يحضر',409)
   
   for b in db.execute("SELECT * FROM bookings WHERE trip_id=? AND status='boarded'",(t['id'],)):self.booking_event(db,b,'finish')
   db.execute("UPDATE bookings SET status='completed' WHERE trip_id=? AND status='boarded'",(t['id'],));db.execute("UPDATE trips SET status='مكتملة' WHERE id=?",(t['id'],));db.execute('DELETE FROM trip_tracking WHERE trip_id=?',(t['id'],))
  self.audit(db,aid,'trip.'+action,t['id'])
 def finance_snapshot(self,db,bid,details,method):
  need(method in ('cash','electronic'),'طريقة دفع غير صالحة')
  gross=int(Decimal(details['total'])*100);rate=db.execute('SELECT bps FROM finance_policy WHERE currency=?',(details['currency'],)).fetchone()[0];fee=(gross*rate+5000)//10000
  db.execute('INSERT INTO finance_bookings(booking_id,currency,gross,fee,bps,method) VALUES(?,?,?,?,?,?)',(bid,details['currency'],gross,fee,rate,method))
 def finance_ref(self,db,data):
  r=unicodedata.normalize('NFKC',text(data.get('reference'),100)).strip().upper();need(bool(r),'أدخل مرجع التسوية');need(not db.execute('SELECT 1 FROM finance_refs WHERE ref=?',(r,)).fetchone(),'المرجع المالي مستخدم مسبقاً',409);db.execute('INSERT INTO finance_refs VALUES(?)',(r,));return r
 def finance_amount(self,v):
  v=digits(v);need(re.fullmatch(r'[0-9]{1,10}(?:\.[0-9]{1,2})?',v),'مبلغ غير صالح');n=int(Decimal(v)*100);need(n>0,'المبلغ يجب أن يكون أكبر من صفر');return n
 def finance_rows(self,db,aid=None):
  sql='SELECT f.*,b.status,b.trip_id,t.account_id AS driver_id FROM finance_bookings f JOIN bookings b ON b.id=f.booking_id JOIN trips t ON t.id=b.trip_id';return [dict(x) for x in db.execute(sql+(' WHERE t.account_id=?' if aid is not None else '')+' ORDER BY f.booking_id DESC', (aid,) if aid is not None else ())]
 def money_summary(self,db,aid):
  rows=self.finance_rows(db,aid);payouts=[dict(x) for x in db.execute('SELECT * FROM finance_payouts WHERE driver_id=? ORDER BY id DESC',(aid,))];settles=[dict(x) for x in db.execute('SELECT * FROM finance_settlements WHERE driver_id=? ORDER BY id DESC',(aid,))];out={};today=datetime.now(TZ).date();monday=today-timedelta(days=today.weekday());month=today.replace(day=1)
  for currency in ('SAR','YER'):
   r=[x for x in rows if x['currency']==currency];verified=[x for x in r if x['status']=='completed' and x['verified_at'] is not None];pending=[x for x in r if x['status']=='completed' and x['verified_at'] is None];cash=[x for x in verified if x['method']=='cash'];electronic=[x for x in verified if x['method']=='electronic'];sumk=lambda xs,k:sum(x[k] for x in xs);paid=sum(x['amount'] for x in payouts if x['currency']==currency and x['status']=='paid');reserved=sum(x['amount'] for x in payouts if x['currency']==currency and x['status']=='pending');settled=sum(x['amount'] for x in settles if x['currency']==currency);debt=sumk(cash,'fee')-settled;balance=sum(x['gross']-x['fee'] for x in electronic)-paid-reserved
   reports={}
   for label,start in [('day',today),('week',monday),('month',month)]:
    group=[x for x in verified if start<=datetime.fromtimestamp(x['verified_at'],TZ).date()<=today];reports[label]={'gross':sumk(group,'gross'),'commission':sumk(group,'fee'),'net':sum(x['gross']-x['fee'] for x in group),'count':len(group)}
   out[currency]={'gross':sumk(verified,'gross'),'commission':sumk(verified,'fee'),'net':sum(x['gross']-x['fee'] for x in verified),'cashReceived':sumk(cash,'gross'),'cashDebt':debt,'cashSettled':settled,'electronicBalance':balance,'withdrawable':max(0,balance) if debt==0 else 0,'reserved':reserved,'paid':paid,'pendingGross':sumk(pending,'gross'),'pendingCount':len(pending),'upcomingGross':sumk([x for x in r if x['status'] in ('confirmed','boarded')],'gross'),'reports':reports}
  legacy=db.execute("SELECT COUNT(*) FROM bookings b JOIN trips t ON t.id=b.trip_id LEFT JOIN finance_bookings f ON f.booking_id=b.id WHERE t.account_id=? AND f.booking_id IS NULL",(aid,)).fetchone()[0]
  return {'currencies':out,'bookings':rows,'payouts':payouts,'settlements':settles,'legacyCount':legacy,'unitScale':100,'demo':True}
 def finance_api(self,db,aid,method,path,data,admin=False):
  if not admin:
   if path=='/api/finance' and method=='GET':return self.money_summary(db,aid)
   if path=='/api/finance/payouts' and method=='POST':
    d=self.driver(db,aid);need(d and d['status']=='approved','يجب اعتماد حساب السائق',403);currency=data.get('currency');need(currency in ('SAR','YER'),'عملة غير صالحة');amount=self.finance_amount(data.get('amount'));summary=self.money_summary(db,aid)['currencies'][currency];need(amount<=summary['withdrawable'],'الرصيد القابل للسحب غير كافٍ أو توجد عمولة نقدية مستحقة',409);rid=db.execute('INSERT INTO finance_payouts(driver_id,currency,amount,created) VALUES(?,?,?,?)',(aid,currency,amount,now())).lastrowid;self.audit(db,aid,'finance.payout.request',rid);return self.money_summary(db,aid)
   raise ApiError(404,'مسار مالي غير موجود')
  if path=='/api/admin/finance' and method=='GET':
   policy={r['currency']:r['bps'] for r in db.execute('SELECT * FROM finance_policy')};drivers=[{'id':r['account_id'],'name':json.loads(r['profile'])['name'],'status':r['status'],**self.money_summary(db,r['account_id'])} for r in db.execute('SELECT * FROM drivers ORDER BY account_id')];return {'policy':policy,'drivers':drivers,'demo':True}
  if path=='/api/admin/finance/policy' and method=='POST':
   currency=data.get('currency');need(currency in ('SAR','YER'),'عملة غير صالحة');bps=num(data.get('bps'),0,10000);db.execute('UPDATE finance_policy SET bps=? WHERE currency=?',(bps,currency));self.audit(db,'admin','finance.policy',currency,str(bps));return {'ok':True}
  m=re.fullmatch(r'/api/admin/finance/bookings/(\d+)/verify',path)
  if m and method=='POST':
   bid=int(m[1]);f=db.execute('SELECT f.*,b.status,t.account_id AS driver_id FROM finance_bookings f JOIN bookings b ON b.id=f.booking_id JOIN trips t ON t.id=b.trip_id WHERE f.booking_id=?',(bid,)).fetchone();need(f,'الحجز المالي غير موجود أو قديم',404);need(f['status']=='completed' and f['verified_at'] is None,'الحجز غير مكتمل أو تم تأكيد تحصيله مسبقاً',409);need(self.finance_amount(data.get('amount'))==f['gross'],'المبلغ لا يطابق إجمالي الحجز',409);ref=self.finance_ref(db,data);db.execute('UPDATE finance_bookings SET verified_at=?,reference=? WHERE booking_id=?',(now(),ref,bid));self.audit(db,'admin','finance.payment.verify',bid,ref);self.notify(db,f['driver_id'],'finance','تأكيد تحصيل حجز','تم تسجيل تحصيل الحجز '+str(bid),f'finance:verify:{bid}');return {'ok':True}
  m=re.fullmatch(r'/api/admin/finance/drivers/(\d+)/settle',path)
  if m and method=='POST':
   driver=int(m[1]);need(self.driver(db,driver),'السائق غير موجود',404);currency=data.get('currency');need(currency in ('SAR','YER'),'عملة غير صالحة');amount=self.finance_amount(data.get('amount'));need(amount<=self.money_summary(db,driver)['currencies'][currency]['cashDebt'],'المبلغ يتجاوز العمولة المستحقة',409);ref=self.finance_ref(db,data);sid=db.execute('INSERT INTO finance_settlements(driver_id,currency,amount,reference,created) VALUES(?,?,?,?,?)',(driver,currency,amount,ref,now())).lastrowid;self.audit(db,'admin','finance.cash.settle',sid,ref);return {'ok':True}
  m=re.fullmatch(r'/api/admin/finance/payouts/(\d+)',path)
  if m and method=='POST':
   rid=int(m[1]);r=db.execute('SELECT * FROM finance_payouts WHERE id=?',(rid,)).fetchone();need(r,'طلب السحب غير موجود',404);need(r['status']=='pending','تمت معالجة الطلب مسبقاً',409);status=data.get('status');need(status in ('paid','rejected'),'حالة غير صالحة');ref=None;reason=''
   if status=='paid':
    d=self.driver(db,r['driver_id']);need(d and d['status']=='approved','حساب السائق غير معتمد حالياً',409);need(self.money_summary(db,r['driver_id'])['currencies'][r['currency']]['cashDebt']==0,'سوّ العمولة النقدية أولاً',409);ref=self.finance_ref(db,data)
   else:reason=text(data.get('reason'),500)
   db.execute('UPDATE finance_payouts SET status=?,reference=?,reason=?,resolved=? WHERE id=?',(status,ref,reason,now(),rid));self.audit(db,'admin','finance.payout.'+status,rid,ref or reason);self.notify(db,r['driver_id'],'finance','تحديث طلب السحب','تم تسجيل '+('تسوية السحب' if status=='paid' else 'رفض طلب السحب'),f'finance:payout:{rid}');return {'ok':True}
  raise ApiError(404,'مسار مالي غير موجود')
 def rating_summary(self,db,aid,role):
  r=db.execute('SELECT COUNT(*) AS count,AVG(overall) AS average,AVG(cleanliness) AS cleanliness,AVG(comfort) AS comfort,AVG(punctuality) AS punctuality FROM ratings WHERE recipient_id=? AND role=? AND visible=1',(aid,role)).fetchone()
  return {k:(round(r[k],2) if r[k] is not None and k!='count' else r[k]) for k in r.keys()}
 def driver_performance(self,db,aid):
  total=db.execute("SELECT COUNT(*) FROM trips WHERE account_id=? AND status='مكتملة'",(aid,)).fetchone()[0]
  verified=db.execute("SELECT COUNT(DISTINCT t.id) FROM trips t JOIN bookings b ON b.trip_id=t.id JOIN finance_bookings f ON f.booking_id=b.id WHERE t.account_id=? AND t.status='مكتملة' AND b.status='completed' AND f.verified_at IS NOT NULL",(aid,)).fetchone()[0]
  passengers=db.execute("SELECT b.details FROM bookings b JOIN trips t ON t.id=b.trip_id WHERE t.account_id=? AND t.status='مكتملة' AND b.status='completed'",(aid,)).fetchall()
  count=sum(len(json.loads(x['details']).get('seats',[])) for x in passengers)
  rating=self.rating_summary(db,aid,'driver');level='gold' if verified>=30 else 'silver' if verified>=10 else 'bronze';d=self.driver(db,aid)
  return {'completedTrips':total,'verifiedTrips':verified,'completedSeats':count,'points':verified*20,'level':level,'nextLevelTrips':10 if level=='bronze' else 30 if level=='silver' else None,'distinguished':bool(d and d['status']=='approved' and verified>=10 and rating['count']>=10 and rating['average']>=4.8),'rating':rating,'demo':True}
 def rating_out(self,r,admin=False):
  out={k:r[k] for k in ('id','role','overall','cleanliness','comfort','punctuality','comment','created','visible')}
  if admin:out.update({k:r[k] for k in ('booking_id','author_id','recipient_id','moderation_reason')})
  return out
 def rating_list(self,db,aid,role):
  is_driver=role=='driver';condition='t.account_id=?' if is_driver else 'b.account_id=?';role_out='customer' if is_driver else 'driver'
  eligible=[]
  for b in db.execute("SELECT b.*,t.details AS trip_details FROM bookings b JOIN trips t ON t.id=b.trip_id WHERE "+condition+" AND b.status='completed' AND t.status='مكتملة' AND b.account_id<>t.account_id AND NOT EXISTS (SELECT 1 FROM ratings r WHERE r.booking_id=b.id AND r.author_id=?) ORDER BY b.id DESC LIMIT 100",(aid,aid)):
   d=json.loads(b['trip_details']);eligible.append({'bookingId':str(b['id']),'route':d['from']+' — '+d['to'],'date':d['date']})
  received=[]
  for r in db.execute('SELECT * FROM ratings WHERE recipient_id=? AND role=? AND visible=1 ORDER BY id DESC LIMIT 100',(aid,role)):
   out=self.rating_out(r);out['reported']=bool(db.execute('SELECT 1 FROM rating_reports WHERE rating_id=? AND reporter_id=?',(r['id'],aid)).fetchone());received.append(out)
  sent=[self.rating_out(r) for r in db.execute('SELECT * FROM ratings WHERE author_id=? AND role=? ORDER BY id DESC LIMIT 100',(aid,role_out))]
  return {'summary':self.rating_summary(db,aid,role),'eligible':eligible,'received':received,'sent':sent,'performance':self.driver_performance(db,aid) if is_driver else None}
 def rating_api(self,db,aid,method,path,data,admin=False):
  if admin:
   if path=='/api/admin/ratings' and method=='GET':
    return {'ratings':[self.rating_out(r,True) for r in db.execute('SELECT * FROM ratings ORDER BY id DESC LIMIT 200')],'reports':[dict(r) for r in db.execute("SELECT * FROM rating_reports ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END,id DESC LIMIT 200")],'drivers':[{'id':d['account_id'],'name':json.loads(d['profile'])['name'],**self.driver_performance(db,d['account_id'])} for d in db.execute('SELECT * FROM drivers ORDER BY account_id')]}
   m=re.fullmatch(r'/api/admin/ratings/(\d+)/moderate',path)
   if m and method=='POST':
    rid=num(m[1],1,2**63-1);r=db.execute('SELECT * FROM ratings WHERE id=?',(rid,)).fetchone();need(r,'التقييم غير موجود',404);visible=data.get('visible');need(type(visible) is bool,'قرار غير صالح');reason=text(data.get('reason'),500);db.execute('UPDATE ratings SET visible=?,moderation_reason=? WHERE id=?',(int(visible),reason,rid));self.audit(db,'admin','rating.moderate',rid,reason);return {'ok':True}
   m=re.fullmatch(r'/api/admin/ratings/reports/(\d+)',path)
   if m and method=='POST':
    rid=num(m[1],1,2**63-1);r=db.execute('SELECT * FROM rating_reports WHERE id=?',(rid,)).fetchone();need(r,'البلاغ غير موجود',404);need(r['status']=='open','تمت معالجة البلاغ',409);status=data.get('status');need(status in ('resolved','dismissed'),'قرار غير صالح');decision=text(data.get('decision'),500);db.execute('UPDATE rating_reports SET status=?,resolved=?,decision=? WHERE id=?',(status,now(),decision,rid));self.audit(db,'admin','rating.report.'+status,rid,decision);return {'ok':True}
   raise ApiError(404,'مسار غير موجود')
  if path in ('/api/ratings','/api/customer/ratings') and method=='GET':
   role='customer' if path.startswith('/api/customer/') else 'driver';need(role=='customer' or self.driver(db,aid),'أكمل تسجيل السائق',403);return self.rating_list(db,aid,role)
  m=re.fullmatch(r'/api/ratings/(\d+)/report',path)
  if m and method=='POST':
   rid=num(m[1],1,2**63-1);r=db.execute('SELECT * FROM ratings WHERE id=?',(rid,)).fetchone();need(r,'التقييم غير موجود',404);need(r['recipient_id']==aid,'التقييم لا يخص حسابك',403);need(r['visible'],'التقييم مخفي',409);reason=text(data.get('reason'),500);need(not db.execute('SELECT 1 FROM rating_reports WHERE rating_id=? AND reporter_id=?',(rid,aid)).fetchone(),'تم الإبلاغ مسبقاً',409);db.execute('INSERT INTO rating_reports(rating_id,reporter_id,reason,created) VALUES(?,?,?,?)',(rid,aid,reason,now()));self.audit(db,aid,'rating.report',rid);return {'ok':True}
  m=re.fullmatch(r'/api/(customer/)?ratings/(\d+)',path)
  if m and method=='POST':
   bid=num(m[2],1,2**63-1);b,t=self.chat_context(db,bid,aid);need(b['status']=='completed' and t['status']=='مكتملة','التقييم متاح بعد اكتمال الحجز والرحلة فقط',409);customer=bool(m[1]);need((b['account_id'] if customer else t['account_id'])==aid,'الدور لا يطابق الحجز',403);recipient=t['account_id'] if customer else b['account_id'];need(recipient!=aid,'لا يمكن تقييم نفسك',403);need(not db.execute('SELECT 1 FROM ratings WHERE booking_id=? AND author_id=?',(bid,aid)).fetchone(),'تم تقييم هذا الحجز مسبقاً',409)
   overall=num(data.get('overall'),1,5);metrics=[num(data.get(k),1,5) for k in ('cleanliness','comfort','punctuality')] if customer else [None,None,None];comment=data.get('comment','');need(isinstance(comment,str) and len(comment)<=500,'التعليق غير صالح');role='driver' if customer else 'customer'
   rid=db.execute('INSERT INTO ratings(booking_id,author_id,recipient_id,role,overall,cleanliness,comfort,punctuality,comment,created) VALUES(?,?,?,?,?,?,?,?,?,?)',(bid,aid,recipient,role,overall,*metrics,comment.strip(),now())).lastrowid;self.audit(db,aid,'rating.create',rid);self.notify(db,recipient,'rating','تقييم جديد','تم تسجيل تقييم بعد رحلة مكتملة',f'rating:{rid}');return self.rating_list(db,aid,'customer' if customer else 'driver')
  raise ApiError(404,'مسار تقييم غير موجود')
 def customer_profile(self,db,aid):
  return db.execute('SELECT * FROM customer_profiles WHERE account_id=?',(aid,)).fetchone()
 def customer_profile_out(self,db,a):
  p=self.customer_profile(db,a['id']);return {'name':p['name'] if p else '', 'country':a['country'],'phone':a['phone'],'referralCode':p['referral_code'] if p else None,'referred':bool(p and p['referrer_id']),'canEnterReferral':not (p and p['referrer_id']) and not db.execute('SELECT 1 FROM bookings WHERE account_id=?',(a['id'],)).fetchone()}
 def customer_rewards(self,db,aid):
  # Derived only from verified, completed bookings; no client-provided balances.
  sql="SELECT b.id,b.account_id,t.details,f.verified_at FROM bookings b JOIN trips t ON t.id=b.trip_id JOIN finance_bookings f ON f.booking_id=b.id WHERE b.status='completed' AND t.status='مكتملة' AND f.verified_at IS NOT NULL"
  def eligible(account):return db.execute(sql+' AND b.account_id=? ORDER BY f.verified_at,b.id',(account,)).fetchall()
  own=eligible(aid);ledger=[]
  for i,r in enumerate(own):
   d=json.loads(r['details']);international=d.get('kind')=='international';ledger.append({'key':f'booking:{r["id"]}','label':'رحلة دولية مكتملة' if international else 'رحلة داخلية مكتملة','points':300 if international else 100,'at':r['verified_at']})
   if i==0:ledger.append({'key':'first-booking','label':'مكافأة أول رحلة','points':200,'at':r['verified_at']})
  referred=db.execute('SELECT account_id,referral_code FROM customer_profiles WHERE referrer_id=? ORDER BY account_id',(aid,)).fetchall();qualified=0
  for r in referred:
   first=eligible(r['account_id']);
   if first:
    qualified+=1;ledger.append({'key':'referral:'+digest(r['referral_code'])[:16],'label':'مكافأة إحالة صديق','points':250,'at':first[0]['verified_at']})
  balance=sum(x['points'] for x in ledger);level='diamond' if balance>=10000 else 'gold' if balance>=5000 else 'silver' if balance>=1000 else 'classic';p=self.customer_profile(db,aid)
  return {'balance':balance,'level':level,'nextLevelPoints':{'classic':1000,'silver':5000,'gold':10000,'diamond':None}[level],'ledger':sorted(ledger,key=lambda x:x['at'],reverse=True)[:100],'ledgerCount':len(ledger),'referralCode':p['referral_code'] if p else None,'qualifiedReferrals':qualified,'redemptionEnabled':False,'demo':True}
 def customer_api(self,db,a,method,path,data):
  aid=a['id']
  if path=='/api/customer/profile':
   if method=='POST':
    name=text(data.get('name'),120);p=self.customer_profile(db,aid)
    if not p:
     code=secrets.token_hex(6).upper();db.execute('INSERT INTO customer_profiles(account_id,name,referral_code,created) VALUES(?,?,?,?)',(aid,name,code,now()))
    else:db.execute('UPDATE customer_profiles SET name=? WHERE account_id=?',(name,aid))
    return self.customer_profile_out(db,a)
   if method=='GET':return self.customer_profile_out(db,a)
  if path=='/api/customer/referral' and method=='POST':
   p=self.customer_profile(db,aid);need(p,'أكمل الملف الشخصي أولاً',409);need(p['referrer_id'] is None,'تم تسجيل الإحالة مسبقاً',409);need(not db.execute('SELECT 1 FROM bookings WHERE account_id=?',(aid,)).fetchone(),'الإحالة متاحة قبل أول حجز فقط',409)
   code=text(data.get('code'),20).upper();ref=db.execute('SELECT account_id,created FROM customer_profiles WHERE referral_code=?',(code,)).fetchone();need(ref and ref['account_id']!=aid,'رمز إحالة غير صالح',400)
   # Require an existing referrer with an earlier account id to prevent referral cycles.
   need(ref['account_id']<aid,'رمز الإحالة يجب أن يعود إلى حساب أقدم',400);db.execute('UPDATE customer_profiles SET referrer_id=? WHERE account_id=?',(ref['account_id'],aid));self.audit(db,aid,'customer.referral',aid);return self.customer_profile_out(db,a)
  if path=='/api/customer/rewards' and method=='GET':return self.customer_rewards(db,aid)
  if path=='/api/customer/trips' and method=='GET':
   result=[]
   for t in db.execute("SELECT * FROM trips WHERE status='مجدولة' ORDER BY id DESC"):
    details=json.loads(t['details'])
    if t['account_id']==aid or details.get('departureTs',0)<=now() or not self.operational(db,t):continue
    out=self.trip_out(db,t);out.pop('vehicleId',None);out.pop('departureTs',None);out.pop('arrivalTs',None);out.pop('destinationPoint',None)
    if out['availableSeats']>0:
     v=json.loads(db.execute('SELECT details FROM vehicles WHERE id=?',(t['vehicle_id'],)).fetchone()['details']);out['vehicle']={k:v[k] for k in ('make','model','type','year','ac','color')};performance=self.driver_performance(db,t['account_id']);out['driverRating']={'average':performance['rating']['average'],'count':performance['rating']['count'],'distinguished':performance['distinguished']};result.append(out)
   return {'trips':result}
  mt=re.fullmatch(r'/api/customer/bookings/(\d+)/tracking',path)
  if mt and method=='GET':
   b=db.execute('SELECT * FROM bookings WHERE id=? AND account_id=?',(int(mt[1]),aid)).fetchone();need(b,'الحجز غير موجود',404);need(b['status'] in ('confirmed','boarded'),'الحجز غير مؤهل للتتبع',403);return self.tracking_view(db,self.trip_row(db,b['trip_id']))
  if path=='/api/customer/bookings' and method=='GET':return {'bookings':[self.booking_out(b) for b in db.execute('SELECT * FROM bookings WHERE account_id=? ORDER BY id DESC',(aid,))]}
  if path=='/api/customer/bookings' and method=='POST':
   tid=num(data.get('tripId'),1,2**63-1);t=self.trip_row(db,tid);d=json.loads(t['details']);need(t['account_id']!=aid,'لا يمكن حجز رحلتك الخاصة',403)
   need(t['status']=='مجدولة' and d.get('departureTs',0)>now() and self.operational(db,t),'الرحلة غير متاحة للحجز',409)
   need(not db.execute("SELECT 1 FROM bookings WHERE trip_id=? AND account_id=? AND status IN ('confirmed','boarded','completed')",(tid,aid)).fetchone(),'لديك حجز قائم لهذه الرحلة',409)
   route=[d['from'],*d.get('stops',[]),d['to']];pickup=data.get('pickup',route[0]);dropoff=data.get('dropoff',route[-1]);need(pickup in route and dropoff in route and route.index(pickup)<route.index(dropoff),'نقطتا الصعود والنزول غير صالحتين')
   passenger=text(data.get('passenger'),120);requested=data.get('seats');need(isinstance(requested,list) and 1<=len(requested)<=d['seats'],'اختر المقاعد المطلوبة');seats=[num(x,1,d['seats']) for x in requested];need(len(set(seats))==len(seats),'المقاعد مكررة')
   if d['mode']=='خاص':need(set(seats)==set(range(1,d['seats']+1)),'الحجز الخاص يشمل جميع المقاعد')
   total=Decimal(str(d['price']))*(1 if d['mode']=='خاص' else len(seats));details={'passenger':passenger,'seats':seats,'pickup':pickup,'dropoff':dropoff,'total':str(total.quantize(Decimal('.01'))),'currency':d['currency'],'from':d['from'],'to':d['to'],'date':d['date'],'time':d['time'],'pickupPoint':loc(data.get('pickupPoint')),'dropoffPoint':loc(data.get('dropoffPoint')),'paymentMethod':data.get('paymentMethod','cash')}
   bid=db.execute('INSERT INTO bookings(trip_id,account_id,details,created) VALUES(?,?,?,?)',(tid,aid,dump(details),now())).lastrowid
   try:db.executemany('INSERT INTO seat_claims(trip_id,seat,booking_id) VALUES(?,?,?)',[(tid,seat,bid) for seat in seats])
   except sqlite3.IntegrityError:raise ApiError(409,'أحد المقاعد محجوز بالفعل؛ اختر مقاعد أخرى')
   self.finance_snapshot(db,bid,details,data.get('paymentMethod','cash'));self.audit(db,aid,'booking.create',bid);b=db.execute('SELECT * FROM bookings WHERE id=?',(bid,)).fetchone();self.booking_event(db,b,'create');return self.booking_out(b)
  m=re.fullmatch(r'/api/customer/bookings/(\d+)/cancel',path)
  if m and method=='POST':
   b=db.execute('SELECT * FROM bookings WHERE id=? AND account_id=?',(int(m[1]),aid)).fetchone();need(b,'الحجز غير موجود',404);t=self.trip_row(db,b['trip_id']);need(b['status']=='confirmed' and t['status']=='مجدولة','لا يمكن إلغاء هذا الحجز',409);db.execute("UPDATE bookings SET status='canceled' WHERE id=?",(b['id'],));db.execute('DELETE FROM seat_claims WHERE booking_id=?',(b['id'],));self.audit(db,aid,'booking.cancel',b['id']);self.booking_event(db,b,'cancel');return {'ok':True}
  raise ApiError(404,'مسار غير موجود')
 def api(self,method,path,data,token):
  with closing(self.connect()) as db:
   with db:
    if method=='POST':
     db.execute('BEGIN IMMEDIATE');db.execute('DELETE FROM trip_tracking WHERE updated<=?',(now()-TRACK_TTL,))
    elif method=='GET' and path in ('/api/finance','/api/admin/finance','/api/ratings','/api/customer/ratings','/api/admin/ratings','/api/customer/trips','/api/customer/rewards','/api/admin/customer-rewards'):db.execute('BEGIN')
    if path=='/api/auth/request' and method=='POST':
     c,p=phone(data);r=db.execute('SELECT issued FROM otp WHERE country=? AND phone=?',(c,p)).fetchone();need(not r or now()-r['issued']>=60,'انتظر دقيقة قبل طلب رمز جديد',429)
     # Local demo only; global rate limit, no real SMS.
     count=db.execute('SELECT COUNT(*) FROM otp WHERE issued>?',(now()-60,)).fetchone()[0];need(count<20,'طلبات كثيرة، حاول لاحقاً',429)
     code=f'{secrets.randbelow(1000000):06d}';db.execute('INSERT INTO otp VALUES(?,?,?,?,?,?) ON CONFLICT(country,phone) DO UPDATE SET digest=excluded.digest,expires=excluded.expires,attempts=0,issued=excluded.issued',(c,p,self.otp_digest(c,p,code),now()+300,0,now()));self.otp_sink(f'DEV OTP {c} {p}: {code}');return {'message':'رمز الاختبار يظهر في طرفية الخادم فقط'}
    if path=='/api/auth/verify' and method=='POST':
     c,p=phone(data);code=digits(data.get('code'));r=db.execute('SELECT * FROM otp WHERE country=? AND phone=?',(c,p)).fetchone();need(r and r['expires']>now() and r['attempts']<5,'الرمز منتهي أو المحاولات مستنفدة',401)
     if not hmac.compare_digest(r['digest'],self.otp_digest(c,p,code)):
      db.execute('UPDATE otp SET attempts=attempts+1 WHERE country=? AND phone=?',(c,p));db.commit();raise ApiError(401,'رمز غير صحيح')
     db.execute('UPDATE otp SET expires=0 WHERE country=? AND phone=?',(c,p));db.execute('INSERT OR IGNORE INTO accounts(country,phone) VALUES(?,?)',(c,p));a=db.execute('SELECT * FROM accounts WHERE country=? AND phone=?',(c,p)).fetchone();session=secrets.token_urlsafe(32);db.execute('DELETE FROM sessions WHERE expires<=?',(now(),));db.execute('INSERT INTO sessions VALUES(?,?,?)',(digest(session),a['id'],now()+86400));return {'token':session,**self.snapshot(db,a)}
    if path.startswith('/api/admin/'):
     need(valid_token(token) and hmac.compare_digest(token,self.admin_key),'صلاحية الإدارة مطلوبة',403)
     if path=='/api/admin/customer-rewards' and method=='GET':
      rows=[]
      for p in db.execute('SELECT p.*,a.country,a.phone FROM customer_profiles p JOIN accounts a ON a.id=p.account_id ORDER BY p.account_id DESC LIMIT 200'):
       r=self.customer_rewards(db,p['account_id']);rows.append({'name':p['name'],'country':p['country'],'phone':p['phone'],'balance':r['balance'],'level':r['level'],'qualifiedReferrals':r['qualifiedReferrals']})
      return {'customers':rows,'demo':True,'redemptionEnabled':False}
     if path.startswith('/api/admin/ratings'):return self.rating_api(db,None,method,path,data,True)
     if path.startswith('/api/admin/finance'):return self.finance_api(db,None,method,path,data,True)
     if path.startswith(('/api/admin/support','/api/admin/message-image/')):return self.comm_api(db,None,method,path,data,True)
     if path=='/api/admin/drivers' and method=='GET':
      rows=[]
      for a in db.execute('SELECT a.* FROM accounts a JOIN drivers d ON d.account_id=a.id ORDER BY d.updated DESC'):
       s=self.snapshot(db,a);s['id']=a['id'];s['documents']=[dict(x) for x in db.execute('SELECT id,vehicle_id,kind FROM documents WHERE account_id=?',(a['id'],))];rows.append(s)
      return {'drivers':rows}
     if path=='/api/admin/trips' and method=='GET':return {'trips':[{**self.trip_out(db,t,True),'tracking':self.tracking_view(db,t)} for t in db.execute('SELECT * FROM trips ORDER BY id DESC')]}
     mtrip=re.fullmatch(r'/api/admin/trips/(\d+)/cancel',path)
     if mtrip and method=='POST':self.cancel_trip(db,self.trip_row(db,int(mtrip[1])),'admin');return {'ok':True}
     if path=='/api/admin/audit' and method=='GET':return {'events':[dict(x) for x in db.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 100')]}
     m=re.fullmatch(r'/api/admin/(driver|vehicle)/(\d+)',path)
     if m and method=='POST':
      typ,id=m[1],int(m[2]);status=data.get('status');need(status in ('approved','rejected','suspended','pending'),'حالة غير صالحة');reason=data.get('reason','');need(isinstance(reason,str) and len(reason)<=500,'سبب غير صالح');need(status not in ('rejected','suspended') or reason.strip(),'أدخل سبب القرار');
      if typ=='driver':
       need(self.driver(db,id),'السائق غير موجود',404);db.execute('UPDATE drivers SET status=?,reason=?,updated=?,online=0 WHERE account_id=?',(status,reason,now(),id))
      else:
       vrow=db.execute('SELECT account_id FROM vehicles WHERE id=?',(id,)).fetchone();need(vrow,'المركبة غير موجودة',404);permit=status=='approved' and data.get('internationalPermit') is True;db.execute('UPDATE vehicles SET status=?,reason=?,permit=? WHERE id=?',(status,reason,int(permit),id));db.execute("UPDATE drivers SET online=0 WHERE account_id=? AND NOT EXISTS (SELECT 1 FROM vehicles WHERE account_id=? AND status='approved')",(vrow['account_id'],vrow['account_id']))
      if typ=='driver':db.execute('DELETE FROM trip_tracking WHERE trip_id IN (SELECT id FROM trips WHERE account_id=?)',(id,))
      else:db.execute('DELETE FROM trip_tracking WHERE trip_id IN (SELECT id FROM trips WHERE vehicle_id=?)',(id,))
      self.audit(db,'admin',typ+'.'+status,id,reason);self.notify(db,id if typ=='driver' else vrow['account_id'],'review','تحديث حالة الاعتماد',('حساب السائق' if typ=='driver' else 'المركبة')+' · '+{'approved':'معتمد','rejected':'مرفوض','suspended':'موقوف','pending':'قيد المراجعة'}[status],f'review:{db.execute("SELECT last_insert_rowid()").fetchone()[0]}');return {'ok':True}
     raise ApiError(404,'مسار غير موجود')
    a=self.auth(db,token);aid=a['id'];d=self.driver(db,aid)
    if path.startswith(('/api/ratings','/api/customer/ratings')):return self.rating_api(db,aid,method,path,data)
    if path.startswith(('/api/notifications','/api/chats','/api/support','/api/message-image/')):return self.comm_api(db,aid,method,path,data)
    if path=='/api/me' and method=='GET':return self.snapshot(db,a)
    if path=='/api/logout' and method=='POST':db.execute('DELETE FROM trip_tracking WHERE session=?',(digest(token),));db.execute('DELETE FROM sessions WHERE digest=?',(digest(token),));return {'ok':True}
    if path=='/api/registration' and method=='POST':
     need(not d,'تم تقديم طلب تسجيل مسبقاً',409);p,docs=profile(data.get('profile'),a);db.execute('INSERT INTO drivers(account_id,profile,updated) VALUES(?,?,?)',(aid,dump(p),now()));
     for k,m,b in docs:db.execute('INSERT INTO documents(account_id,kind,mime,content) VALUES(?,?,?,?)',(aid,k,m,b))
     self.add_vehicle(db,a,data.get('vehicle'));self.audit(db,aid,'driver.submit',aid);return self.snapshot(db,a)
    if path.startswith('/api/customer/'):return self.customer_api(db,a,method,path,data)
    need(d,'أكمل التسجيل أولاً',403)
    if path.startswith('/api/finance'):return self.finance_api(db,aid,method,path,data)
    mt=re.fullmatch(r'/api/trips/(\d+)/tracking(?:/(start|update|stop))?',path)
    if mt and ((method=='GET' and not mt[2]) or (method=='POST' and mt[2])):return self.tracking_api(db,self.trip_row(db,int(mt[1])),aid,token,mt[2] or 'view',data)
    if path=='/api/trips' and method=='POST':self.publish_trip(db,aid,data,d);return self.snapshot(db,a)
    mtrip=re.fullmatch(r'/api/trips/(\d+)/(start|finish|cancel)',path)
    if mtrip and method=='POST':self.trip_transition(db,self.trip_row(db,int(mtrip[1])),aid,mtrip[2]);return self.snapshot(db,a)
    mb=re.fullmatch(r'/api/bookings/(\d+)/(board|no-show)',path)
    if mb and method=='POST':
     b=db.execute('SELECT * FROM bookings WHERE id=?',(int(mb[1]),)).fetchone();need(b,'الحجز غير موجود',404);t=self.trip_row(db,b['trip_id']);need(t['account_id']==aid,'الحجز لا يخص رحلتك',403);need(b['status']=='confirmed' and t['status']=='جارية','حدد حالة الركاب بعد بدء الرحلة',409);db.execute('UPDATE bookings SET status=? WHERE id=?',('boarded' if mb[2]=='board' else 'no_show',b['id']));self.audit(db,aid,'booking.'+mb[2],b['id']);return self.snapshot(db,a)

    if path=='/api/vehicles' and method=='POST':
     need(d['status']=='approved','حساب السائق غير معتمد',403);self.add_vehicle(db,a,data.get('vehicle'));return self.snapshot(db,a)
    if path=='/api/online' and method=='POST':
     need(d['status']=='approved','حساب السائق غير معتمد',403);need(type(data.get('online')) is bool,'حالة غير صالحة');need(not data['online'] or db.execute("SELECT id FROM vehicles WHERE account_id=? AND status='approved'",(aid,)).fetchone(),'اعتمد مركبة أولاً',403);db.execute('UPDATE drivers SET online=? WHERE account_id=?',(int(data['online']),aid));return self.snapshot(db,a)
    if path=='/api/location' and method=='POST':
     need(d['status']=='approved','حساب السائق غير معتمد',403);l=loc(data.get('location'));db.execute('UPDATE drivers SET location=? WHERE account_id=?',(dump(l) if l else None,aid));return self.snapshot(db,a)
    raise ApiError(404,'مسار غير موجود')
 def document(self,id,token):
  need(valid_token(token) and hmac.compare_digest(token,self.admin_key),'صلاحية الإدارة مطلوبة',403)
  with closing(self.connect()) as db:
   r=db.execute('SELECT mime,content FROM documents WHERE id=?',(id,)).fetchone();need(r,'الوثيقة غير موجودة',404);return r['mime'],r['content']

def make_server(store,port=8765):
 class LocalServer(ThreadingHTTPServer):
  daemon_threads=True
  def __init__(self,*args):
   self.slots=threading.BoundedSemaphore(16);super().__init__(*args)
  def process_request(self,request,address):
   if not self.slots.acquire(blocking=False):
    try:request.sendall(b'HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
    except OSError:pass
    self.shutdown_request(request);return
   try:super().process_request(request,address)
   except BaseException:self.slots.release();raise
  def process_request_thread(self,request,address):
   try:super().process_request_thread(request,address)
   finally:self.slots.release()
 class Handler(BaseHTTPRequestHandler):
  server_version='DarbiLocal';sys_version=''
  def setup(self):
   self.request.settimeout(15);super().setup()
  def log_message(self,*a):pass
  def send(self,status,body,mime='application/json; charset=utf-8',csp=None):
   self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Cross-Origin-Resource-Policy','same-origin');self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=(self)');self.send_header('Content-Security-Policy',csp or "default-src 'none'; frame-ancestors 'none'; base-uri 'none'");self.end_headers();self.wfile.write(body)
  def handle_request(self):
   try:
    hosts=(f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}');host=self.headers.get('Host')
    need(self.headers.get_all('Host')==[host] and host in hosts,'خادم محلي فقط',403)
    origin=self.headers.get('Origin');need(origin is None or origin=='http://'+host,'مصدر الطلب غير مسموح',403)
    need(self.headers.get('Sec-Fetch-Site')!='cross-site','مصدر الطلب غير مسموح',403)
    need(self.headers.get('Transfer-Encoding') is None,'ترميز طلب غير مدعوم',400)
    need(len(self.path)<=2048,'مسار طويل',414);url=urlsplit(self.path);need(not url.scheme and not url.netloc,'مسار غير صالح');path=url.path
    token=self.headers.get('Authorization','');need(len(token)<=135 and len(self.headers.get_all('Authorization') or [])<=1,'رمز جلسة غير صالح',401);token=token[7:] if token.startswith('Bearer ') else ''
    if self.command=='GET' and path in ('/','/admin','/customer-test','/customer'):
     html=(ROOT/'customer'/'preview.html').read_text() if path=='/customer' else (ROOT/'preview.html').read_text().replace('/*SERVER_MODE*/','true') if path=='/' else (ROOT/'server'/('admin.html' if path=='/admin' else 'customer-test.html')).read_text();return self.send(200,html.encode(),'text/html; charset=utf-8',page_csp(html))
    m=re.fullmatch(r'/api/admin/document/(\d+)',path)
    if m and self.command=='GET':mime,b=store.document(int(m[1]),token);return self.send(200,b,mime)
    data={}
    if self.command=='POST':
     need(self.headers.get('Content-Type','').split(';')[0].strip().lower()=='application/json','نوع الطلب غير صالح',415);length=self.headers.get_all('Content-Length') or [];need(len(length)==1 and bool(re.fullmatch(r'[0-9]{1,9}',length[0])),'طول الطلب غير صالح',400);n=int(length[0]);need(0<n<=LIMIT,'حجم الطلب غير صالح',413);raw=self.rfile.read(n);need(len(raw)==n,'طلب غير مكتمل');data=json.loads(raw,parse_constant=reject_constant,object_pairs_hook=unique_object);need(isinstance(data,dict),'طلب غير صالح')
    result=store.api(self.command,path,data,token);self.send(200,dump(result).encode())
   except (BrokenPipeError,ConnectionResetError,socket.timeout):self.close_connection=True
   except ApiError as e:self.send(e.status,dump({'error':e.message}).encode())
   except (ValueError,TypeError,KeyError,OverflowError,RecursionError):self.send(400,dump({'error':'بيانات غير صالحة'}).encode())
   except Exception:self.send(500,dump({'error':'خطأ داخلي في الخادم'}).encode())
  do_GET=do_POST=handle_request
 return LocalServer(('127.0.0.1',port),Handler)
if __name__=='__main__':
 key=os.environ.get('DARBI_ADMIN_KEY') or secrets.token_urlsafe(32)
 if len(key)<24:raise SystemExit('DARBI_ADMIN_KEY must be at least 24 characters')
 db=os.environ.get('DARBI_DB',str(ROOT/'server/data/darbi.sqlite3'));s=Store(db,key,lambda m:print(m,flush=True));http=make_server(s,int(os.environ.get('DARBI_PORT','8765')))
 print(f'LOCAL DEMO ONLY: http://127.0.0.1:{http.server_port}/  admin: /admin\nAdmin key: {key}\nUse fictitious data only. OTP codes are printed here.',flush=True);http.serve_forever()
