from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/workspace/shared/r6-qa-browser/chromium',args=['--no-sandbox'])
    a=b.new_page(viewport={'width':352,'height':762},is_mobile=True,has_touch=True,device_scale_factor=1,locale='zh-CN')
    a.on('pageerror',lambda x:print('Error:',x))
    a.goto(Path('repo/app/src/main/assets/index.html').resolve().as_uri())
    a.wait_for_function("!!window.R6")
    for w,h in [(352,762),(320,568),(430,932),(844,390)]:
        a.set_viewport_size({'width':w,'height':h})
        for m in ['mode-heat','mode-fan','mode-cool','power','power']:
            a.locator('#'+m).tap()
            a.wait_for_timeout(55)
            if w==352: print(m,a.evaluate("document.querySelector('#hero').getAnimations({subtree:true}).map(x=>x.animationName||x.transitionProperty).filter((v,i,a)=>a.indexOf(v)==i)"))
            a.screenshot(path=f'screens/{w}-{m if m!="power" else a.evaluate("document.body.dataset.mode")}.png',animations='disabled')
        a.evaluate("document.querySelector('#dial').focus()")
        for k in ['Home','End','PageDown','PageDown','PageDown']:
            a.keyboard.press(k)
            a.screenshot(animations='disabled',path=f'screens/{w}-knob.png')
            d=a.evaluate("""() => {
            const t=Number(document.getElementById('temp').textContent),
                 r=document.querySelector('#knob').getBoundingClientRect(),
                 svg=document.querySelector('#dial>svg'), pt=svg.createSVGPoint(),
                 a=(150+(t-16)/14*240)*Math.PI/180;
            pt.x=150+123*Math.cos(a);pt.y=125.5+123*Math.sin(a);
            const q=pt.matrixTransform(svg.getScreenCTM());
            return Math.hypot(q.x-r.x-r.width/2,q.y-r.y-r.height/2)
            }""")
            assert d < 1.0, (w,k,d)
    b.close()
