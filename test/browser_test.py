from playwright.sync_api import sync_playwright
from pathlib import Path
import datetime, os
root=Path(__file__).resolve().parent.parent
out=Path(os.environ.get('DARBI_SCREENSHOTS',str(root/'screenshots')));out.mkdir(exist_ok=True,parents=True)
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
 page=b.new_page(viewport={'width':390,'height':844},device_scale_factor=1)
 page.set_default_timeout(5000)
 errs=[];page.on('pageerror',lambda e:errs.append(str(e)))
 page.set_content((root/'preview.html').read_text());page.get_by_text('رحلات أكثر.').wait_for();page.screenshot(path=str(out/'welcome.png'),full_page=True)
 def click(a):page.locator('button[data-action="'+a+'"]').first.click()
 def fill(s,k,v):page.locator(f'[data-scope="{s}"][data-key="{k}"]').fill(v)
 def select(s,k,v):page.locator(f'[data-scope="{s}"][data-key="{k}"]').select_option(v)
 click('register');click('next');assert 'أدخل اسمك' in page.locator('.error').inner_text();click('sample-profile');page.screenshot(path=str(out/'registration.png'),full_page=True);click('next');click('sample-docs');click('next');click('sample-vehicle');click('next');assert 'مراجعة الطلب' in page.locator('h1').inner_text();click('next');assert 'قيد المراجعة' in page.locator('h1').inner_text();assert page.locator('[data-action="new-trip"]').count()==0
 click('demo');page.screenshot(path=str(out/'dashboard.png'),full_page=True);click('online');assert 'متاح للعمل' in page.locator('.hero').inner_text();click('new-trip');click('publish');assert page.locator('.error').count()==1
 select('trip','to','الرياض');select('trip','vehicleId','demo-v1');fill('trip','date',(datetime.date.today()+datetime.timedelta(days=5)).isoformat());fill('trip','time','09:30');fill('trip','seats','13');fill('trip','price','300');select('trip','currency','SAR');click('publish');assert 'يتجاوز السعة' in page.locator('.error').inner_text();fill('trip','seats','3');click('publish');assert page.locator('.route').inner_text().strip().startswith('صنعاء');page.locator('button[data-action^="trip-start:"]').click();assert 'جارية' in page.locator('.pill').inner_text();page.locator('button[data-action^="trip-finish:"]').click();assert 'مكتملة' in page.locator('.pill').inner_text()
 click('tab:requests');click('offer');assert page.locator('.error').count();page.locator('#offer').fill('٢٥٠');click('offer');assert '250' in page.locator('.card').inner_text();click('tab:wallet');assert '0.00 SAR' in page.locator('.hero').inner_text();click('tab:profile');click('vehicles');click('new-vehicle');click('sample-vehicle');click('save-vehicle');assert 'مسجل مسبقاً' in page.locator('.error').inner_text();fill('vehicle','plate','تجريبي 002');click('save-vehicle');assert 'قيد المراجعة' in page.locator('main').inner_text();click('tab:profile');click('reset');assert 'رحلات أكثر.' in page.locator('h1').inner_text();assert not errs,errs
 print('Browser flow PASS: onboarding, validation, pending gate, demo driver, online status, trip validation, international publish/start/finish, request offer, wallet, vehicle review, reset; no JS errors.')
 b.close()
