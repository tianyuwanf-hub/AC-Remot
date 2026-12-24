"""Export three phone previews from the APK. Uses only in-app controls, a test clock and offline data."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from zipfile import ZipFile
import sys
apk,bin_,dest=Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])
dest.mkdir(parents=True,exist_ok=True)
with ZipFile(apk) as f:
    doc=f.read('assets/index.html')
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=bin_)
    page=browser.new_page(viewport=dict(width=390,height=844),device_scale_factor=3,
                          locale='zh-CN',timezone_id='Asia/Shanghai',is_mobile=True,has_touch=True,
                          service_workers='block',offline=True,reduced_motion='reduce')
    home="https://appassets.androidplatform.net/assets/index.html"
    page.route("**/*",lambda r:r.fulfill(body=doc,content_type='text/html; charset=utf-8') if r.request.url==home else r.abort())
    page.clock.install(time='2026-12-15T11:25:00+08:00')
    page.goto(home)
    page.set_default_timeout(2500)
    def tap(*ids):
        for name in ids:page.locator('#'+name).tap()
    def capture(name):
        page.clock.fast_forward(2800)
        page.evaluate("scrollTo(0,0)")
        assert page.evaluate("document.fonts.status==='loaded' && !document.body.querySelector('#toast:not([hidden]),#shade:not([hidden]),#conflictModal:not([hidden])')")
        path=dest/('R6-Remote-0.4.0-'+name+'.png')
        page.screenshot(path=path,animations='disabled')
        print(path.name,path.stat().st_size)
    tap('mode-cool','fan-high','verticalPosition','extra-3','sleep','extra-1','display','extra-2')
    capture('Remote')
    tap('verticalPosition','extra-0','verticalSwing','extra-0','sleep','extra-0','display','extra-0')
    tap('nav-timer')
    def add(a,b,mode,temp,fan,days=None):
        tap('addTimer')
        page.fill('#onTime',a);page.fill('#offTime',b);page.select_option('#timerMode',mode)
        if mode!='fan':page.select_option('#timerTemp',str(temp))
        page.select_option('#timerFan',fan)
        if days:
            page.select_option('#repeat','weekly')
            for i,k in enumerate(page.locator('#weekly .days button').all(),1):
                if i not in days:k.tap()
        tap('save')
    add('07:30','09:00','heat',26,'low',(1,2,3,4,5))
    add('13:00','15:00','fan',24,'high')
    add('22:30','07:00','cool',24,'auto')
    capture('Timer')
    tap('nav-auto')
    for kind,value,mode in [('below','21','heat'),('above','23','cool')]:
        tap('addRule')
        page.select_option('#condition',kind);page.fill('#ruleThreshold',value)
        page.select_option('#ruleMode',mode);page.select_option('#ruleTarget','22');tap('save')
    tap('automation')
    page.fill('#sample','25')
    capture('Auto')
    assert not page.evaluate('R6.getState().history.length')
    browser.close()
