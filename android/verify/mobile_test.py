#!/usr/bin/env python3
"""R6 v0.4 mobile regression: legacy screenshots, wraparound and access methods."""
from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path
from zipfile import ZipFile
from playwright.sync_api import sync_playwright

ap = ArgumentParser()
ap.add_argument('asset', type=Path, help='APK or standalone index.html')
ap.add_argument('--browser')
ap.add_argument('--screens', type=Path)
ap.add_argument('--old-apk', type=Path, help='optional 0.3.0 APK for real same-origin UI migration')
args=ap.parse_args()
if args.screens:
    args.screens.mkdir(parents=True,exist_ok=True)
def extract(f):
    if f.suffix == '.apk':
        with ZipFile(f) as z:
            return z.read('assets/index.html')
    return f.read_bytes()

asset=extract(args.asset)
print('HTML SHA-256:',sha256(asset).hexdigest(),flush=True)
HOME='https://appassets.androidplatform.net/assets/index.html'
CSP="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'"
HEAT=dict(power=True,mode='heat',tempC=28,fan='low',verticalPosition='step1',verticalSwing=False,sleep=False,display=False)
FAN=dict(HEAT,mode='fan',fan='high')
COOL=dict(power=True,mode='cool',tempC=24,fan='auto')
def plan(i,t=HEAT,**overrides):
    return dict(dict(id='p'+str(i),repeat='daily',enabled=True,onTime='00:00',offTime='01:00',onTarget=t),**overrides)
def rule(i,condition='above',threshold=22,mode='cool',enabled=True):
    return dict(id=i,condition=condition,threshold=threshold,target=dict(COOL,tempC=26,mode=mode),enabled=enabled)
def fixture():
    p1=plan(1,COOL,onTime='23:30',enabled=False);p1.pop('offTime')
    return dict(draft=dict(FAN,mode='cool',tempC=20,verticalPosition='step2'),
                timerPlans=[p1,plan(2,FAN,repeat='weekly',weekdays=[1,2,3,4,5],onTime='22:30',offTime='07:00',enabled=False),plan(3),plan(4,FAN)],
                schedules=[],automationEnabled=True,manualHold=False,
                rules=[rule(5,'below',22,'heat'),rule(6,threshold=28,enabled=False),rule(7)],
                seq=7,history=[],latched=5,relayChosen=False)

failed_requests=[];errors=[];checks=[]
def check(value,desc):
    if not value: raise AssertionError(desc)
    checks.append(desc);print('PASS',desc,flush=True)

class UI:
    def __init__(self,browser,seed=None,width=352,height=762,start='2026-12-15T23:59:42+08:00',old=False):
        self.asset=extract(args.old_apk) if old else asset
        self.ctx=browser.new_context(viewport=dict(width=width,height=height),device_scale_factor=1,
           is_mobile=True,has_touch=True,offline=True,service_workers='block',locale='zh-CN',
           timezone_id='America/New_York',reduced_motion='reduce')
        self.ctx.route('**/*',self.route)
        self.page=p=self.ctx.new_page()
        p.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('websocket',lambda ws:failed_requests.append(ws.url))
        p.set_default_timeout(3500)
        p.add_init_script("""window.log={commands:[],syncs:[]};window.R6Relay={
          submit(raw){log.commands.push(JSON.parse(raw))},
          syncPlans(raw){log.syncs.push(JSON.parse(raw))},status(){},configure(){}};
          window.touches=[];
          document.addEventListener('pointerdown',e=>touches.push([e.pointerType,e.isTrusted]),true);
        """)
        if seed:
            p.add_init_script("if(localStorage.getItem('r6.demo.v1')==null)localStorage.setItem('r6.demo.v1',JSON.stringify("+json.dumps(seed)+"));")
        p.clock.install(time=start)
        p.goto(HOME)
        p.wait_for_function('!!window.R6')
        self.cdp=self.ctx.new_cdp_session(p)

    def route(self,r):
        if r.request.url==HOME and r.request.method=='GET':
            r.fulfill(body=self.asset,content_type='text/html; charset=utf-8',headers={'Content-Security-Policy':CSP,'Cache-Control':'no-store'})
        else:
            failed_requests.append(r.request.url);r.abort()
    def reload(self):
        self.page.reload();self.page.wait_for_function('!!window.R6')
    def close(self): self.ctx.close()
    def el(self,selector): return self.page.locator(selector).first
    def tap(self,*selectors):
        for s in selectors: self.el(s).tap()
    def text(self,s): return self.el(s).inner_text()
    def js(self,code): return self.page.evaluate(code)
    def state(self): return self.js('R6.getState()')
    def shot(self,name):
        if args.screens:
            self.page.screenshot(path=args.screens/(name+'.png'),animations='disabled')
    def row(self,id,n,part='.toggle'):
        return f'#{id} > .line:nth-child({n}) {part}'
    def modal(self,title,contains):
        return (self.el('#conflictModal').is_visible() and self.text('#conflictTitle')==title and
          all(word in self.text('#conflictDialog') for word in contains))
    def timer(self,on,off,mode='heat',fan='low',new=True,kind='pair',repeat='daily',day=None):
        if new:self.tap('#addTimer')
        p=self.page
        p.select_option('#timerKind',kind)
        if kind!='off':
            p.fill('#onTime',on);p.select_option('#timerMode',mode)
            if mode!='fan':p.select_option('#timerTemp','28')
            p.select_option('#timerFan',fan)
        if kind!='on':p.fill('#offTime',off)
        p.select_option('#repeat',repeat)
        if repeat=='once':p.fill('#date',day)
        if repeat=='weekly':
            for i,b in enumerate(p.locator('#weekly .days button').all(),1):
                if (b.get_attribute('aria-pressed')=='true')!=(i in day):b.tap()
        self.tap('#save')
    def rule(self,condition,threshold,mode,new=True,aim=None):
        if new:self.tap('#addRule')
        self.page.select_option('#condition',condition)
        self.page.fill('#ruleThreshold',str(threshold))
        self.page.select_option('#ruleMode',mode)
        if aim is not None:self.page.select_option('#ruleTarget',str(aim))
        self.tap('#save')
    def sample(self,val):
        self.page.fill('#sample',str(val));self.tap('#simulate')
        return self.text('#result')

def legacy(browser):
    f=fixture()
    u=UI(browser,f)
    check(u.state()['timerPlans']==f['timerPlans'] and u.state()['rules']==f['rules'],'四条定时、三条温控逐项保留，包括停用的两条定时和高于 28°C 的规则')
    check(u.el('#oldWarnings').is_visible() and u.js("document.querySelectorAll('nav .flagged').length===2"),'旧版有两种冲突，遥控页和两个导航入口均有提示')
    check(u.state()['latched'] is None,'升级时旧温控锁存不越过冲突保护')
    check(u.js('R6Timer.nextEvent()===null'),'不存在可执行的冲突定时预览')
    u.tap('#checkTime')
    check(u.modal('指令时间冲突',['计划 3','计划 4','每天','00:00','01:00','制热 28°C','低风','送风','高风']),'四条截图定时原例，精确指出第 3、4 条及两条设置')
    u.shot('legacy-timer-modal')
    check(u.js("R6.back()") and u.el('#timerWarning').is_visible(),'安卓返回优先关闭冲突警告，保留定时页及常驻提示')
    check(u.js("document.querySelectorAll('#timers .issueTag').length===2"),'仅两个启用的冲突计划标注暂停')
    u.shot('legacy-timer-list')
    u.js("R6Timer.setSyncAvailable(true)")
    check(u.el('#timerSync').is_disabled() and '指令时间冲突' in u.text('#timerSyncStatus'),'启用桥接后整包同步依然禁止')
    check(u.js("!R6Timer.canSync(R6Timer.exportPlans()) && !R6Timer.setSyncStatus('confirmed',R6Timer.exportPlans())"),'确认前复检和过时确认也不能放行冲突快照')
    u.js("""()=>{const detail=R6Timer.exportPlans();
        dispatchEvent(new CustomEvent('r6:timer-sync-request',{detail}));
        detail.plans.pop(); dispatchEvent(new CustomEvent('r6:timer-sync-request',{detail}))}""")
    check(u.js('log.syncs.length===0'),'手动触发事件和伪造无冲突载荷均不会绕过同步防线')
    u.page.clock.run_for(29000)
    check(not u.state()['history'] and not u.js('log.commands.length'),'冲突开机到点不择一执行，不借桥接真发')
    u.reload()
    check(u.state()['timerPlans']==f['timerPlans'] and not u.state()['history'],'跨过午夜重开，冲突仍保留且无重播')
    u.tap('#nav-auto')
    check(u.modal('指令温度冲突',['规则 1','规则 3','低于 22°C','高于 22°C','制热 26°C','制冷 26°C','0.5°C','1°C']),'自动截图原例：仅规则 1 和 3 在 22°C 冲突，弹窗与定时区分')
    u.shot('legacy-rule-modal')
    u.tap('#conflictOK');u.shot('legacy-rule-list')
    check(u.js("document.querySelectorAll('#rules .issueTag').length===2"),'停用的高于 28°C 规则不影响检查')
    u.sample(30)
    check(u.modal('指令温度冲突',['规则 1','规则 3']) and not u.state()['history'],'旧冲突规则禁止试算，即使当前温度只匹配一个方向')
    u.tap('#conflictOK','#automation')
    check(not u.state()['automationEnabled'],'存在冲突仍可主动关闭温控总开关')
    u.tap('#automation')
    check(u.modal('指令温度冲突',['规则 1','规则 3']) and not u.state()['automationEnabled'],'启用总开关前拦截，不静默切换')
    u.tap('#conflictOK',u.row('rules',3))
    check(not u.el('#ruleWarning').is_visible() and not u.state()['rules'][2]['enabled'],'停用一条解除标记')
    u.tap(u.row('rules',3))
    check(u.modal('指令温度冲突',['22°C']) and not u.state()['rules'][2]['enabled'],'重新启用冲突单条时回滚')
    u.tap('#conflictOK',u.row('rules',3,'.entry'))
    u.rule('above',27,'cool',new=False,aim=26)
    check(not u.state()['rules'][2]['enabled'],'编辑停用规则不擅自启用')
    u.tap(u.row('rules',3),'#automation')
    check(u.state()['automationEnabled'] and u.state()['rules'][2]['enabled'],'保留旧制热目标 26°C，把制冷阈值改到 27°C，双方目标均合法时允许启用')
    u.tap('#nav-timer','#conflictOK')
    u.page.clock.fast_forward(3570000)
    u.page.clock.run_for(30000)
    check(not u.state()['history'],'冲突计划的关机也不执行，不取关机优先')
    u.tap(u.row('timers',4))
    check(not u.el('#timerWarning').is_visible() and u.js('R6Timer.nextEvent().action')=='on','停用送风后，制热计划恢复预览且不立即补发')
    u.tap(u.row('timers',4))
    check(u.modal('指令时间冲突',['计划 3','计划 4']) and not u.state()['timerPlans'][3]['enabled'],'重新启用送风仍拦截，原记录保持停用')
    u.tap('#conflictOK',u.row('timers',4,'.entry'))
    u.timer('01:01','02:00','fan','high',new=False)
    u.tap(u.row('timers',4))
    check(u.state()['timerPlans'][3]['enabled'] and not u.state()['history'],'编辑错开一分钟后可重新启用，不补发')
    u.js("R6Timer.setSyncAvailable(true)")
    u.tap('#timerSync')
    check(u.js('log.syncs.length===1 && JSON.stringify(log.syncs[0])===JSON.stringify(R6Timer.exportPlans())'),'解决冲突后才允许一次显式全量同步，包含停用的计划')
    check(not u.js("R6Timer.canSync({...R6Timer.exportPlans(),plans:[]})"),'确认前拒绝与当前数据不同的旧快照')
    u.close()

def edit_cases(browser):
    u=UI(browser,start='2026-12-15T12:00:00+08:00')
    u.tap('#nav-timer')
    u.timer('00:00','01:00')
    u.timer('00:00','01:00','fan','high')
    check(u.modal('指令时间冲突',['计划 1','计划 2','00:00–01:00','低风','送风','高风']) and len(u.state()['timerPlans'])==1,
        '新建用户原例的第二条不入库')
    u.shot('timer-rejected')
    check(u.js("document.activeElement.id==='conflictOK'"),'警告获得焦点')
    u.page.keyboard.press('Tab')
    check(u.js("document.activeElement.id==='conflictOK'"),'模态内键盘焦点不会逃到背景')
    u.page.keyboard.press('Escape')
    check(u.el('#sheet').is_visible() and u.el('#timerMode').input_value()=='fan' and u.el('#timerFan').input_value()=='high','关闭冲突弹窗保留未保存草稿')
    u.timer('00:30','02:00','fan','high',new=False)
    check(u.modal('指令时间冲突',['00:30–01:00']),'起点不同显示真实交集')
    u.tap('#conflictOK')
    u.timer('01:00','02:00',new=False)
    check(u.modal('指令时间冲突',['每天 01:00']),'相邻关机和开机动作同分钟冲突')
    u.tap('#conflictOK')
    u.timer('01:01','02:00',new=False)
    before=u.state()['timerPlans']
    check(len(before)==2,'同目标但不重叠可以保存')
    u.tap(u.row('timers',2,'.entry'))
    u.timer('00:10','00:15',new=False)
    check(u.modal('指令时间冲突',['00:10–00:15']) and before==u.state()['timerPlans'],'编辑成被包含的时段时保留原始数据')
    u.tap('#conflictOK','#close')
    for kind in ['on','off']:
        u.timer('00:10','00:10',kind=kind)
        check(u.modal('指令时间冲突',['00:10']) and before==u.state()['timerPlans'],'单独动作 '+kind+' 插入成对窗口被拦')
        u.tap('#conflictOK','#close')
    u.timer('23:30','07:00',repeat='weekly',day=(5,))
    check(u.modal('指令时间冲突',['周六','00:00–01:00']),'周五跨夜与每天凌晨相撞，指出周六')
    u.tap('#conflictOK','#close')
    u.close()

    u=UI(browser,start='2026-12-15T12:00:00+08:00')
    u.tap('#nav-timer')
    u.timer('23:30','07:00',repeat='weekly',day=(5,))
    u.timer('05:00','06:00',repeat='once',day='2026-12-19')
    check(u.modal('指令时间冲突',['2026-12-19 05:00–06:00','次日']),'单次周六与每周五跨夜的具体日期相撞')
    u.tap('#conflictOK')
    u.timer('05:00','06:00',repeat='once',day='2026-12-18',new=False)
    u.timer('05:00','06:00',repeat='weekly',day=(1,))
    check(len(u.state()['timerPlans'])==3,'同一时间不重合的日期与星期分别通过')
    u.close()

def auto_cases(browser):
    u=UI(browser)
    u.tap('#nav-auto')
    u.rule('below',22,'heat',aim=22)
    u.rule('above',22,'cool')
    check(u.modal('指令温度冲突',['低于 22°C','高于 22°C','1°C']) and len(u.state()['rules'])==1,'即使总开关关闭，新增启用规则照样拦截')
    u.tap('#conflictOK')
    u.rule('above',22.9,'cool',new=False)
    check(u.modal('指令温度冲突',['0.9°C']),'小数输入相隔 0.9°C 不足')
    u.tap('#conflictOK')
    u.rule('above',23,'cool',new=False,aim=23)
    u.tap(u.row('rules',1,'.entry'));u.rule('below',21,'heat',new=False,aim=22)
    u.tap(u.row('rules',2,'.entry'));u.rule('above',23,'cool',new=False,aim=22)
    check([r['threshold'] for r in u.state()['rules']]==[21,23],'低于 21°C 与高于 23°C 能共存')
    u.rule('above',28,'off')
    check(u.modal('指令温度冲突',['规则 2','规则 3','重叠','关机']),'相同方向不同阈值、不同动作的规则也拦截')
    u.tap('#conflictOK','#close',u.row('rules',1,'.entry'))
    u.rule('below',24,'heat',new=False,aim=24)
    check(u.modal('指令温度冲突',['重叠']) and u.state()['rules'][0]['threshold']==21,'编辑成直接重叠范围时拒绝写入')
    u.tap('#conflictOK','#close','#automation')
    check('没有符合' in u.sample(21) and '没有符合' in u.sample(23),'未锁存时两个边界均不触发')
    check('已模拟' in u.sample(20.9) and u.state()['history'][0]['target']['mode']=='heat','低温触发制热')
    check('同一温区' in u.sample(21.4) and len(u.state()['history'])==1,'制热侧回差内不重复')
    check('没有符合' in u.sample(21.5) and u.state()['latched'] is None,'制热侧达到 0.5°C 释放')
    check('不足 5 分钟' in u.sample(23.1),'短周期内阻止反向调温')
    u.page.clock.fast_forward(300500)
    check('已模拟' in u.sample(23.1) and u.state()['history'][0]['target']['mode']=='cool','五分钟后允许制冷')
    check('同一温区' in u.sample(22.6) and '没有符合' in u.sample(22.5),'制冷侧回差边界准确')
    u.tap('#nav-remote','#send','#nav-auto')
    check('手动暂停' in u.sample(28) and u.state()['manualHold'],'手动发送后不试算')
    u.reload();u.tap('#nav-auto')
    check('手动暂停' in u.sample(29),'重启后保留手动暂停')
    u.tap('#resume')
    check(u.js('log.commands.length===0&&log.syncs.length===0'),'温控不触发网络指令或计划同步')
    u.close()

def focus_layout(browser):
    u=UI(browser)
    p=u.page
    d=u.cdp
    d.send('DOM.enable');d.send('CSS.enable')
    def pseudo(sel,force=True):
        node=d.send('DOM.querySelector',{'nodeId':d.send('DOM.getDocument')['root']['nodeId'],'selector':sel})['nodeId']
        d.send('CSS.forcePseudoState',{'nodeId':node,'forcedPseudoClasses':['focus','focus-visible'] if force else []})
    def outline(sel):return u.el(sel).evaluate("el=>getComputedStyle(el).outlineStyle")
    # Draw a touch arc with the same coordinate system as the WebView.
    points=u.el('#dial>svg').evaluate("""svg=>[205,235,270,308].map(deg=>{
        const p=svg.createSVGPoint();p.x=150+123*Math.cos(deg*Math.PI/180);p.y=125.5+123*Math.sin(deg*Math.PI/180);
        const m=p.matrixTransform(svg.getScreenCTM());return {x:m.x,y:m.y,id:1}})""")
    for i,q in enumerate(points):
        d.send('Input.dispatchTouchEvent',{'type':'touchMove' if i else 'touchStart','touchPoints':[q]})
    d.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
    pseudo('#dial')
    check(u.state()['draft']['tempC']==25 and u.js("touches[0][0]==='touch' && touches[0][1]") and outline('#dial')=='none' and u.js("document.documentElement.dataset.input==='pointer'"),'可信触摸拖动生效，强制 :focus-visible 仍无表盘红框')
    u.shot('touch-dial')
    pseudo('#dial',False)
    u.el('#dial').focus()
    p.keyboard.press('ArrowRight')
    check(u.state()['draft']['tempC']==26 and u.js("""document.documentElement.dataset.input==='keys' && getComputedStyle(document.querySelector('#dial'),'::before').boxShadow.includes('22, 105, 149')"""),'键盘方向键调温并恢复圆形焦点环')
    u.tap('#nav-timer','#addTimer','#timerKind')
    pseudo('#timerKind')
    check(outline('#timerKind')=='none' and u.js("document.documentElement.dataset.input==='pointer'"),'原生下拉触按时强制 :focus-visible 仍无红框')
    u.shot('touch-picker')
    pseudo('#timerKind',False)
    p.keyboard.press('Enter')
    u.el('#timerKind').focus()
    p.keyboard.press('Tab')
    check(u.js("document.documentElement.dataset.input==='keys' && getComputedStyle(document.activeElement).outlineStyle==='solid'"),'Tab 切换时保留表单焦点提示')
    if u.el('#shade').is_visible():u.tap('#close')
    u.tap('#nav-remote')
    ratios=[]
    for mode in ('heat','cool','fan','auto','dry'):
        u.tap('#mode-'+mode)
        values=u.js("""()=>{
          const v=getComputedStyle(document.body);
          const lum=hex=>{let rgb=[1,3,5].map(i=>parseInt(hex.trim().slice(i,i+2),16)/255)
            .map(c=>c<=.04045?c/12.92:Math.pow((c+.055)/1.055,2.4));
            return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]};
          const contrast=(x,y)=>{let L=[x,y].map(t=>lum(t[0]==='-'?v.getPropertyValue(t):t));return (Math.max(...L)+.05)/(Math.min(...L)+.05)};
          return [['--mute','--paper'],['--ink','--paper'],['--accent','#ffffff'],['--accent','--tone'],['--brand','#ffffff'],['--arcStart','--dialTop'],['#ffffff','--dialTop']].map(a=>contrast(...a));
        }""")
        ratios+=values
        check(min(values)>=4.5,mode+' 主要文字、表盘读数、模式和选中状态 7 组颜色对比度均 ≥4.5:1，最低 %.2f:1'%min(values))
    print('Minimum of 35 representative foreground/background pairs:',round(min(ratios),2))
    for w,h in [(320,568),(352,762),(360,720),(390,844),(430,932),(844,390)]:
        p.set_viewport_size(dict(width=w,height=h))
        u.tap('#nav-remote')
        check(u.js("""()=>{
          const box=id=>document.querySelector(id).getBoundingClientRect();
          return box('#send').bottom<=box('nav').top && box('#additional').bottom<box('#send').top &&
          document.body.scrollWidth<=innerWidth && [...document.querySelectorAll('#additional button,#modes button,#fans button,#minus,#plus,#send')].every(b=>b.clientWidth>=44 && b.clientHeight>=44)
        }"""),f'{w}×{h} 默认视口确认键和 5 个附加键无遮挡，主要控件触控区 ≥44px')
        if w in (320,430):u.shot(f'phone-{w}')
        u.tap('#nav-timer','#addTimer')
        check(u.js("document.body.scrollWidth<=innerWidth && document.querySelector('#sheet').scrollWidth<=innerWidth && document.querySelector('#onTime').getBoundingClientRect().width>=125"),f'{w}×{h} 定时编辑器和时间输入不水平溢出')
        if w==320:u.shot('small-screen-editor')
        u.tap('#close')
    u.close()


def upgrade(browser):
    if not args.old_apk:return
    u=UI(browser,old=True,start='2026-12-15T23:59:00+08:00')
    u.tap('#nav-timer')
    u.timer('00:00','01:00');u.timer('00:00','01:00','fan','high')
    u.tap('#nav-auto')
    u.rule('below',22,'heat');u.rule('above',22,'cool');u.tap('#automation')
    old=u.state()
    check(len(old['timerPlans'])==2 and len(old['rules'])==2,'用 0.3.0 APK 解出的原页面亲自保存两组冲突')
    u.asset=asset;u.reload()
    check(u.state()['timerPlans']==old['timerPlans'] and u.state()['rules']==old['rules'] and u.el('#oldWarnings').is_visible(),'替换同源页面为 0.6.0，旧记录与冲突标志均在')
    u.page.clock.run_for(72000)
    check(not u.state()['history'] and u.js('!log.syncs.length&&!log.commands.length'),'同源升级跨过到点分钟无冲突执行或重发')
    u.close()

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=args.browser,headless=True)
    try:
        focus_layout(browser)
        upgrade(browser)
        legacy(browser)
        edit_cases(browser)
        auto_cases(browser)
        check(not failed_requests and not errors,'无网络请求、JS 或控制台错误')
        print(f'PASS: {len(checks)} mobile checks. Chromium only, no Android or hardware.')
    finally:
        print('Unexpected requests:',failed_requests,'Errors:',errors)
        browser.close()
