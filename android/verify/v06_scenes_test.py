from pathlib import Path
from playwright.sync_api import sync_playwright
from zipfile import ZipFile
import sys
apk=Path(sys.argv[1])
with ZipFile(apk) as f: html=f.read('assets/index.html')
url='https://appassets.androidplatform.net/assets/index.html'
with sync_playwright() as s:
 b=s.chromium.launch(executable_path='/workspace/shared/r6-qa-browser/chromium',args=['--no-sandbox'])
 p=b.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,offline=True)
 errors=[];bad=[];p.on('pageerror',lambda e:errors.append(str(e)))
 p.route('**/*',lambda r:r.fulfill(body=html,content_type='text/html; charset=utf-8') if r.request.url==url else (bad.append(r.request.url),r.abort()))
 p.goto(url)
 def tap(*ids):
  for i in ids:p.locator('#'+i).tap()
 def val(k):return p.locator('#scene').get_attribute('data-'+k)
 for name in ('heat','auto','dry','fan','cool'):
  tap('mode-'+name)
  assert val('scene')==name and p.locator('#scene .sceneView.current').count()==1
  assert 'view-'+name in p.locator('#scene .sceneView.current').get_attribute('class')
 tap('minus')
 assert val('temp')=='23'
 tap('fan-high')
 assert val('speed')=='high' and p.eval_on_selector('#scene',"(n)=>getComputedStyle(n).getPropertyValue('--streak').trim()")=='1.36s'
 tap('display','extra-1')
 assert val('display')=='true' and p.locator('#sceneDigits').text_content()=='23°'
 tap('display','extra-2')
 assert val('display')=='false'
 tap('sleep','extra-1')
 assert val('sleep')=='true'
 tap('verticalSwing','extra-1')
 assert val('swing')=='true'
 tap('power')
 assert val('scene')=='off' and val('display')=='false' and val('speed')=='off'
 p.emulate_media(reduced_motion='reduce')
 tap('power');tap('mode-fan');tap('fan-high')
 assert val('speed')=='high'
 rotor=p.locator('#scene .rotor').first
 assert rotor.evaluate("(n)=>getComputedStyle(n).animationName")=='none'
 assert p.evaluate("R6.getState().history.length")==0 and not errors and not bad
 print('PASS: five landscapes, measured CSS response, temperature, wind, LED on/off, sleep, swing, inactive power, reduced-motion, no preview sends, no network or JS errors.')
 b.close()
