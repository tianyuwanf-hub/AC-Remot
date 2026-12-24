from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
from zipfile import ZipFile
apk,dest=map(Path,sys.argv[1:3])
with ZipFile(apk) as f: html=f.read('assets/index.html')
url='https://appassets.androidplatform.net/assets/index.html'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/workspace/shared/r6-qa-browser/chromium',args=['--no-sandbox'])
    page=b.new_page(viewport={'width':390,'height':844},device_scale_factor=2,locale='zh-CN',is_mobile=True,has_touch=True,timezone_id='Asia/Shanghai',offline=True,reduced_motion='reduce')
    page.route('**/*',lambda r:r.fulfill(body=html,content_type='text/html; charset=utf-8') if r.request.url==url else r.abort())
    page.goto(url)
    tap=lambda s:page.locator('#'+s).tap()
    def preview(name):
        page.evaluate('scrollTo(0,0)')
        page.screenshot(path=str(dest/f'R6-Remote-0.5.0-{name}.png'),animations='disabled')
    assert page.locator('header:visible').count()==0
    tap('mode-cool');tap('fan-low');tap('verticalSwing');tap('extra-1')
    tap('mode-heat');tap('fan-high');tap('verticalPosition');tap('extra-3')
    tap('mode-cool')
    assert page.evaluate('R6.getState().draft.verticalSwing===true && R6.getState().draft.fan==="low"')
    preview('Cooling')
    tap('mode-heat')
    assert page.evaluate('R6.getState().draft.verticalPosition==="step2" && R6.getState().draft.fan==="high"')
    preview('Heating')
    tap('power')
    assert page.evaluate('!R6.getState().draft.power && R6.getState().history.length===0')
    preview('Off')
    tap('power')
    assert page.evaluate('R6.getState().draft.power && R6.getState().history.length===0')
    b.close()
