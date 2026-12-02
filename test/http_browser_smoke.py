"""Real loopback HTTP browser smoke test; independent from the in-process browser shim."""
from pathlib import Path
import os
import sys,tempfile,threading
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'server'))
from app import Store,make_server
from test_api import KEY
with tempfile.TemporaryDirectory() as temp:
 codes=[];store=Store(Path(temp)/'browser.sqlite3',KEY,codes.append);server=make_server(store,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--no-proxy-server']);page=browser.new_page();page.set_default_timeout(5000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(url+'/customer',timeout=8000);page.locator('#phone').fill('700000002');page.locator('[data-action="request"]').click();page.locator('#code').fill(codes[-1].split()[-1]);page.locator('[data-action="verify"]').click();page.get_by_text('إلى أين تريد السفر؟',exact=True).wait_for();page.goto(url+'/admin',timeout=8000);page.locator('#key').fill(KEY);page.locator('#enter').click();page.locator('#panel').wait_for(state='visible');assert not errors,errors;browser.close()
  print('HTTP browser smoke PASS: customer login and admin login under CSP; actual loopback HTTP.')
 finally:server.shutdown();server.server_close();thread.join()
