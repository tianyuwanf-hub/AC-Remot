#!/usr/bin/env python3
"""R6 0.5 browser tests. Actual packed HTML, intercepted secure origin and an inert bridge.
Usage: python3 verify/v05_test.py NEW.apk --browser /path/to/chromium --old-apk OLD.apk --screens out
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

parser = ArgumentParser()
parser.add_argument('asset', type=Path, help='APK or app/src/main/assets/index.html')
parser.add_argument('--browser')
parser.add_argument('--screens', type=Path)
parser.add_argument('--old-apk', type=Path, help='0.4.0 APK or its index.html, to check real same-origin upgrades')
parser.add_argument('--track', choices=['profiles', 'motion', 'relay', 'conflicts', 'upgrade', 'all'], default='all')
args = parser.parse_args()
if args.screens:
    args.screens.mkdir(parents=True, exist_ok=True)

def asset(path):
    if path.suffix.lower() == '.apk':
        with ZipFile(path) as src:
            return src.read('assets/index.html')
    return path.read_bytes()

doc = asset(args.asset)
origin = 'https://appassets.androidplatform.net/assets/index.html'
csp = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
       "connect-src 'none'; base-uri 'none'; form-action 'none'")
checks, errors, requests = [], [], []

def check(condition, title):
    if not condition:
        raise AssertionError(title)
    checks.append(title)
    print('PASS', title, flush=True)

class Phone:
    def __init__(self, browser, *, old=False, reduced=True, dpr=1):
        self.html = asset(args.old_apk) if old else doc
        self.ctx = browser.new_context(
            viewport={'width':390, 'height':844}, device_scale_factor=dpr, locale='zh-CN',
            timezone_id='Asia/Shanghai', offline=True, service_workers='block', is_mobile=True,
            has_touch=True, reduced_motion='reduce' if reduced else 'no-preference')
        self.ctx.route('**/*', self.route)
        self.p = p = self.ctx.new_page()
        p.set_default_timeout(4500)
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
        p.on('websocket', lambda w: requests.append(w.url))
        p.add_init_script("""window.bridgeLog={commands:[],queries:[],syncs:[]};
        window.R6Relay={
          submit(t){bridgeLog.commands.push(JSON.parse(t))},
          status(id){bridgeLog.queries.push(id)},
          syncPlans(t){bridgeLog.syncs.push(JSON.parse(t))},configure(){}};
        window.tapEvidence=[];window.motion=[];
        document.addEventListener('pointerdown',e=>tapEvidence.push([e.pointerType,e.isTrusted,e.target.id]),true);
        ['animationstart','transitionstart'].forEach(type=>document.addEventListener(type,e=>{
           if(e.target.closest('#hero'))motion.push({name:e.animationName||e.propertyName,id:e.target.id||e.target.tagName});
        },true));""")
        p.clock.install(time='2026-12-15T12:22:00+08:00')
        p.goto(origin)
        p.wait_for_function('!!window.R6')
        self.cdp = self.ctx.new_cdp_session(p)

    def route(self,r):
        if r.request.url==origin and r.request.method=='GET':
            r.fulfill(body=self.html, content_type='text/html; charset=utf-8',
                      headers={'Content-Security-Policy':csp,'Cache-Control':'no-store'})
        else:
            requests.append(r.request.url)
            r.abort()

    def reload(self):
        self.p.reload()
        self.p.wait_for_function('!!window.R6')

    def close(self):
        self.ctx.close()

    def el(self, name):
        return self.p.locator('#'+name)

    def tap(self,*names):
        for name in names:
            self.el(name).tap()

    def js(self, expression, arg=None):
        return self.p.evaluate(expression, arg)

    def state(self):
        return self.js('R6.getState()')

    def draft(self):
        return self.js('R6.getState().draft')

    def quiet(self):
        return self.js("""!bridgeLog.commands.length&&!bridgeLog.syncs.length&&!bridgeLog.queries.length&&
          !R6.getState().history.length && R6.getState().lastEmitted===null""")

    def shot(self,name):
        if args.screens:
            self.js('scrollTo(0,0)')
            self.p.wait_for_function("document.fonts.status==='loaded'")
            self.p.screenshot(path=args.screens / ('r6-v05-'+name+'.png'), animations='disabled')

    def gesture(self,points):
        self.el('dial').scroll_into_view_if_needed()
        coords=self.js("""points=>{
          const s=document.querySelector('#dial>svg'), m=s.getScreenCTM(),pt=s.createSVGPoint();
          return points.map(([x,y])=>{pt.x=x;pt.y=y;const p=pt.matrixTransform(m);return {x:p.x,y:p.y,id:1}})
        }""",points)
        for i,q in enumerate(coords):
            self.cdp.send('Input.dispatchTouchEvent',{'type':'touchMove' if i else 'touchStart','touchPoints':[q]})
            self.p.wait_for_timeout(52)
        # Lift at rest: instantaneous injected swipes can trigger Chromium's fling
        # suppression and swallow the first click of the following, unrelated tap.
        self.p.wait_for_timeout(100)
        self.cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
        self.p.wait_for_timeout(240)

    def profile(self,mode,expected):
        """Compare every field, including absence; verify the visible button state too."""
        d=self.draft()
        if d != dict(power=True,mode=mode,tempC=d['tempC'],**expected):
            raise AssertionError(f'{mode} {expected=} {d=}')
        return self.js("""({mode,p})=>{
          const b=id=>document.getElementById(id),pressed=id=>b(id).getAttribute('aria-pressed')==='true';
          return pressed('mode-'+mode) && pressed('fan-'+p.fan)
             && document.querySelectorAll('#modes [aria-pressed=true]').length===1
             && document.querySelectorAll('#fans [aria-pressed=true]').length===1
             && b('auxHeat').disabled===(mode!=='heat')
             && ['sleep','display','auxHeat','verticalPosition','verticalSwing'].every(k=>pressed(k)===(k in p));
        }""",{'mode':mode,'p':expected})

    def plan(self,mode,start='00:00',end='01:00',fan=None):
        self.tap('addTimer')
        self.p.select_option('#timerKind','pair')
        self.p.fill('#onTime',start)
        self.p.fill('#offTime',end)
        self.p.select_option('#timerMode',mode)
        if fan:
            self.p.select_option('#timerFan',fan)
        self.p.select_option('#repeat','daily')
        self.tap('save')

    def rule(self,kind,threshold,mode,aim=None):
        self.tap('addRule')
        self.p.select_option('#condition',kind)
        self.p.fill('#ruleThreshold',str(threshold))
        self.p.select_option('#ruleMode',mode)
        if aim is not None:self.p.select_option('#ruleTarget',str(aim))
        self.tap('save')

HEAT = dict(fan='low',verticalPosition='step2',verticalSwing=False,sleep=True,display=False,auxHeat=True)
COOL = dict(fan='high',verticalSwing=True,display=True,sleep=False)
DEFAULT = {'fan':'auto'}

def heat(u):
    u.tap('mode-heat','fan-low','verticalPosition','extra-3','sleep','extra-1','display','extra-2','auxHeat','extra-1')

def cool(u):
    u.tap('mode-cool','fan-high','verticalSwing','extra-1','display','extra-1','sleep','extra-2')

def profiles(browser):
    u=Phone(browser,dpr=3 if args.screens else 1)
    heat(u)
    check(u.profile('heat',HEAT),'制热设低风、风向第 2 档、停止扫风、睡眠开、屏显关、辅热开')
    u.shot('heat')
    u.tap('mode-cool')
    check(u.profile('cool',DEFAULT),'制冷初次打开，风速自动，所有附加项未指定')
    cool(u)
    check(u.profile('cool',COOL),'制冷设高风、上下扫风、睡眠关、屏显开，不带辅热或固定风向')
    u.shot('cool')
    u.tap('mode-heat')
    check(u.profile('heat',HEAT),'往返切换：制热恢复第 2 档及原有全部选项')
    u.tap('verticalSwing','extra-0')
    no_swing=HEAT.copy();del no_swing['verticalSwing']
    check(u.profile('heat',no_swing),'扫风改为不修改后，不意外删除固定档位')
    u.tap('verticalPosition','extra-3')
    u.tap('mode-cool','verticalPosition','extra-2')
    check(u.profile('cool',dict(COOL,verticalPosition='step1',verticalSwing=False)),'制冷改为风向第 1 档，仅取消制冷扫风')
    u.tap('mode-heat')
    check(u.profile('heat',HEAT),'制冷改档后制热仍为第 2 档')
    u.tap('mode-cool','verticalSwing','extra-1')
    check(u.profile('cool',COOL),'制冷重新上下扫风，清除其固定风向')
    other={'dry':dict(fan='medium',verticalPosition='step5',verticalSwing=False,sleep=False),
           'fan':dict(fan='high',display=False), 'auto':dict(fan='low',sleep=True)}
    for mode,opts in [('dry',('fan-medium','verticalPosition','extra-6','sleep','extra-2')),
                      ('fan',('fan-high','display','extra-2')), ('auto',('fan-low','sleep','extra-1'))]:
        u.tap('mode-'+mode)
        check(u.profile(mode,DEFAULT),mode+' 初次无泄漏的风速、风向或附加设置')
        u.tap(*opts)
        check(u.profile(mode,other[mode]),mode+' 单独保存风速和附加设置（含显式关闭和不修改）')
    expect={'heat':HEAT,'cool':COOL,**other}
    u.reload()
    check(u.profile('auto',other['auto']),'重开页面恢复最后选择的自动模式')
    for mode in ['fan','heat','dry','auto','cool']:
        u.tap('mode-'+mode)
        check(u.profile(mode,expect[mode]),'重开后保存值与按钮状态一致：'+mode)
    u.tap('sleep','extra-0','display','extra-0')
    u.tap('mode-heat','mode-cool')
    check(u.profile('cool',dict(fan='high',verticalSwing=True)),'“不修改”彻底清除制冷睡眠和屏显，非显式关闭')
    u.tap('mode-heat','display','close')
    check(u.profile('heat',HEAT),'进入附加项后取消，不覆盖制热原值')
    u.tap('history')
    check(u.el('shade').is_visible() and '模拟记录' in u.el('sheetTitle').inner_text(),'移除标题栏后模拟记录仍可访问')
    u.tap('close','power')
    u.shot('off')
    off=u.draft()
    u.reload()
    check(not off['power'] and not u.draft()['power'],'关机草稿重启后不自行亮起')
    u.tap('power')
    check(u.profile('heat',HEAT),'关机后重新点亮恢复制热配置')
    u.tap('mode-cool')
    check(u.profile('cool',dict(fan='high',verticalSwing=True)),'关机、重启后制冷仍保留扫风，已清除项不复活')
    check(u.quiet(),'五模式切换、开关、重启只改草稿，未发指令或写模拟记录')
    u.close()

def motion(browser):
    for reduced in (False,True):
        u=Phone(browser,reduced=reduced)
        p=u.p
        check(u.js("""!document.querySelector('header') && document.querySelectorAll('#power').length===1 &&
            !!document.querySelector('#hero #power') && !document.querySelector('#dial #power') &&
            document.querySelector('#power').tagName==='BUTTON' && document.querySelector('#power').getAttribute('aria-label')?.length>0"""),
            '无标题栏，仅有一个表盘内的独立可访问电源按钮，不嵌套在滑杆中')
        def animated(name,label,expected):
            # Passive listeners record the actual start of CSS motion, not merely a class change.
            u.js('motion.length=0')
            u.tap(name)
            if reduced:
                p.wait_for_timeout(100)
                check(u.js("""!document.querySelector('#hero').getAnimations({subtree:true})
                    .some(a=>a.playState==='running' && a.effect.getTiming().duration>10)"""),
                    label+'：减少动态效果时无可见长动画')
            else:
                p.wait_for_function('key=>motion.some(m=>m.name===key)',arg=expected)
                records=u.js("motion.filter(e=>['rimLight','changeFace','shiftSymbol','wakeFace','standbyFace'].includes(e.name))")
                check(any(r['name']==expected for r in records),label+'：实际触发表盘专属动画 '+expected)
                print('Motion:',records)
        animated('mode-cool','制热切换制冷','changeFace')
        check(u.js("document.body.dataset.mode==='cool'") and u.draft()['mode']=='cool','切换后表盘主题与草稿状态一致')
        animated('power','点按中央电源关机','standbyFace')
        check(not u.draft()['power'] and u.el('power').get_attribute('aria-pressed')=='false'
              and u.js("""[...document.querySelectorAll('#modes button,#fans button,#additional button,#plus,#minus')].every(b=>b.disabled)"""),
              '关机状态禁用所有调节项，只有中央电源可以恢复操作')
        before=u.draft()
        u.gesture([(35,125.5),(70,49),(150,11),(228,49),(265,125.5)])
        check(u.draft()==before,'关机时滑过温度环不能开机或改变温度')
        animated('power','点按中央电源开机','wakeFace')
        check(u.draft()==dict(before,power=True) and u.el('power').get_attribute('aria-pressed')=='true',
              '再次点按中间按钮仅切换电源，恢复原模式与温度')
        if not reduced:
            u.tap('mode-fan','mode-heat','power','power','mode-dry','mode-cool')
            p.wait_for_timeout(850)
            check(u.draft()['power'] and u.draft()['mode']=='cool'
                  and u.js("document.body.dataset.mode==='cool' && document.getElementById('mode-cool').getAttribute('aria-pressed')==='true'"),
                  '快速切换模式并开关后，动画结束不回滚末次选择')
        u.gesture([(150,125.5),(163,125.5),(177,125.5),(190,125.5),(199,125.5)])
        check(u.draft()==dict(before,power=True),'从表盘中心起手滑动不会误关机或调温')
        u.gesture([(35,125.5),(90,125.5),(150,125.5)])
        check(u.draft()['power'] and u.draft()['tempC']==18,'从外环拖至中心不会误关机')
        u.gesture([(35,125.5),(70,49),(150,11),(228,49),(265,125.5)])
        check(u.draft()['power'] and u.draft()['tempC']==28
              and u.js("tapEvidence.every(([type,trusted])=>type==='touch'&&trusted)"),'受信触控弧线拖动仍能从 18°C 调至 28°C')
        u.tap('minus')
        check(u.draft()['tempC']==27 and u.el('dial').get_attribute('aria-valuenow')=='27','手指离开外圈后，减号仅降低 1°C')
        u.tap('plus')
        check(u.draft()['tempC']==28 and u.el('dial').get_attribute('aria-valuenow')=='28','加减按钮和滑杆无障碍读数一致')
        u.el('power').focus();p.keyboard.press('Enter')
        check(not u.draft()['power'],'键盘回车可独立切换电源')
        p.keyboard.press('Space')
        check(u.draft()['power'] and u.draft()['tempC']==28 and u.quiet(),'键盘空格可开机，不会意外发送或改变温度')
        if reduced:
            for w,h in [(320,568),(352,762),(360,720),(390,844),(430,932),(844,390)]:
                p.set_viewport_size({'width':w,'height':h})
                u.tap('nav-remote')
                u.el('power').scroll_into_view_if_needed()
                pt=u.js("""()=>{
                  let s=document.querySelector('#dial>svg'),p=s.createSVGPoint();p.x=150;p.y=125.5;
                  let q=p.matrixTransform(s.getScreenCTM()),b=document.querySelector('#power'),
                    r=b.getBoundingClientRect();
                  return {x:q.x,y:q.y,min:Math.min(r.width,r.height),center:b.contains(document.elementFromPoint(q.x,q.y))};
                }""")
                check(pt['min']>=44 and pt['center'] and u.js('document.body.scrollWidth<=innerWidth+1'),
                      f'{w}×{h} 几何圆心命中电源，热区≥44px 且无水平溢出')
                p.touchscreen.tap(pt['x'],pt['y'])
                check(not u.draft()['power'],f'{w}×{h} 圆心触摸切换关机')
                p.touchscreen.tap(pt['x'],pt['y'])
                check(u.draft()['power'] and u.quiet(),f'{w}×{h} 同位置再点开机，无误发')
        u.close()

def relay(browser):
    u=Phone(browser)
    u.js('R6.setRelayReady(true)')
    cool(u);heat(u)
    u.tap('power','power','mode-cool','mode-heat')
    check(u.quiet(),'服务器模式下调节、切换及点亮表盘均无提交')
    heat_target=u.draft()
    u.tap('send')
    sends=lambda:u.js('bridgeLog.commands')
    first=sends()[0]
    check(len(sends())==1 and first['target']==heat_target and set(first)=={'id','target'}
          and u.el('send').is_disabled(),'明确确认一次，桥接仅见一条当前制热目标，无配置表或多模式数据')
    u.tap('mode-cool','fan-medium')
    check(u.draft()['mode']=='cool' and u.state()['relayJob']['target']==heat_target and sends()==[first],
          '制热提交途中再改制冷，不改写在途快照或重新发送')
    u.js("id=>R6.onRelayStatus({id,status:'emitted'})",first['id'])
    check(u.profile('cool',dict(COOL,fan='medium')) and u.state()['manualHold'],'迟到的制热回执不会覆盖制冷草稿，保留手动暂停')
    u.tap('send')
    check(len(sends())==2 and sends()[1]['target']==u.draft() and 'auxHeat' not in sends()[1]['target']
          and 'verticalPosition' not in sends()[1]['target'],'确认制冷只发制冷配置，不泄漏辅热或固定风向')
    u.js("id=>R6.onRelayStatus({id,status:'emitted'})",sends()[1]['id'])
    u.tap('power')
    check(len(sends())==2,'点按关机只改草稿；不隐式发送')
    u.tap('send')
    check(len(sends())==3 and set(sends()[2]['target'])=={'mode','tempC','fan','power'}
          and not sends()[2]['target']['power'],'明确确认关机时不携带任何附加动作')
    u.js("id=>R6.onRelayStatus({id,status:'emitted'})",sends()[2]['id'])
    u.tap('power','mode-heat')
    check(u.profile('heat',HEAT) and len(sends())==3 and not u.state()['history'],
          '重新开启并切换回制热，配置保留，未重发未写模拟记录')
    u.close()

def conflicts(browser):
    u=Phone(browser)
    heat(u);cool(u)
    u.tap('nav-timer','addTimer')
    u.p.select_option('#timerMode','heat')
    check(u.el('timerFan').input_value()=='low','定时编辑器从制冷切到制热后读制热风速')
    u.p.select_option('#timerFan','medium')
    u.p.select_option('#timerMode','cool')
    check(u.el('timerFan').input_value()=='high' and '上下扫风' in u.el('timerDraftNote').inner_text() and
          '辅热' not in u.el('timerDraftNote').inner_text(),'定时编辑页切回制冷，风速和附加项预览均按制冷刷新')
    u.p.select_option('#timerMode','heat')
    check(u.el('timerFan').input_value()=='medium' and '第 2 档' in u.el('timerDraftNote').inner_text(),
          '再切回制热，定时专属的中风草稿可恢复')
    u.p.fill('#onTime','00:00');u.p.fill('#offTime','01:00')
    u.p.select_option('#repeat','daily');u.tap('save')
    saved=u.state()['timerPlans'][0]
    check(saved['onTarget']==dict(HEAT,mode='heat',power=True,tempC=saved['onTarget']['tempC'],fan='medium'),
          '新增制热计划用制热风向和附加项，定时风速可单独设定')
    u.tap('nav-remote')
    check(u.profile('cool',COOL),'编辑定时未改变遥控页模式和制冷配置')
    u.tap('mode-heat')
    check(u.profile('heat',HEAT),'定时单独指定中风没有覆盖制热的低风')
    u.tap('fan-high','verticalSwing','extra-1','nav-timer')
    check(u.state()['timerPlans']==[saved],'之后修改制热档位和风速，不改既有定时快照')
    u.p.locator('#timers .entry').first.tap()
    u.p.select_option('#timerMode','cool');u.p.select_option('#timerMode','heat')
    check(u.el('timerFan').input_value()=='medium' and '第 2 档' in u.el('timerDraftNote').inner_text(),
          '重新编辑旧计划时优先恢复原有快照，不替换为后来更改的遥控配置')
    u.tap('save')
    check(u.state()['timerPlans']==[saved],'原封保存后计划配置仍不变')
    u.plan('fan',fan='high')
    check(u.el('conflictModal').is_visible() and u.el('conflictTitle').inner_text()=='指令时间冲突'
          and u.state()['timerPlans']==[saved],'00:00–01:00 制热和送风不能并存，出现指令时间冲突并阻止写入')
    u.tap('conflictOK','close')
    u.plan('cool','23:30','00:10')
    check(u.el('conflictModal').is_visible() and u.state()['timerPlans']==[saved],'跨午夜重叠仍被拦截')
    u.tap('conflictOK','close')
    u.plan('cool','01:01','03:00')
    second=u.state()['timerPlans'][1]['onTarget']
    check(second==dict(COOL,mode='cool',power=True,tempC=second['tempC']),
          '错开后可以保存独立制冷计划，使用制冷风速和扫风，不带辅热')
    u.tap('nav-auto')
    u.rule('below',22,'heat',22);u.rule('above',22,'cool')
    check(u.el('conflictModal').is_visible() and u.el('conflictTitle').inner_text()=='指令温度冲突'
          and len(u.state()['rules'])==1,'低于 22°C 制热和高于 22°C 制冷仍弹出温度冲突')
    u.tap('conflictOK')
    u.p.fill('#ruleThreshold','23');u.p.select_option('#ruleTarget','23');u.tap('save')
    check(len(u.state()['rules'])==2 and u.quiet(),'两个阈值相隔 1°C 且两侧目标均合法时可保存，编辑过程不发送或自动同步')
    u.close()

def upgrade(browser):
    if not args.old_apk:
        print('SKIP upgrade: use --old-apk to include a real 0.4.0 same-origin upgrade')
        return
    u=Phone(browser,old=True)
    heat(u);u.tap('send','nav-timer')
    u.plan('heat');u.tap('nav-auto');u.rule('above',25,'cool')
    u.tap('nav-remote','power')
    old=u.state()
    check('modeProfiles' not in old and old['draft']['mode']=='heat' and not old['draft']['power'],
          '旧版页面真实写入带制热偏好的关机草稿')
    u.html=doc
    u.reload()
    new=u.state()
    check(all(old[k]==new[k] for k in ['history','manualHold','lastEmitted','rules','timerPlans'])
          and not new['draft']['power'],'同源升级保留关机状态、历史、手动暂停、温控和定时计划')
    u.tap('power')
    check(u.profile('heat',HEAT),'旧制热风速、固定风向及显式关闭设置全部保留')
    u.tap('mode-cool')
    check(u.profile('cool',DEFAULT),'原制热草稿不批量复制给其他模式')
    cool(u)
    u.reload();u.tap('mode-heat')
    check(u.profile('heat',HEAT) and not u.js('bridgeLog.commands.length') and u.state()['history']==old['history'],
          '升级后首次保存制冷、重开并切回，制热配置仍独立，无重放')
    u.close()

print('HTML SHA-256:',sha256(doc).hexdigest(),flush=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=args.browser,headless=True)
    try:
        for test in [profiles,motion,relay,conflicts,upgrade]:
            if args.track in ('all',test.__name__):
                test(browser)
        check(not requests and not errors,'无意外网络、JS 或控制台错误')
        print(f'PASS: {len(checks)} checks. Chromium only. No Android, real server, R6 or AC hardware.',flush=True)
    finally:
        print('Unexpected requests:',requests,'Errors:',errors,flush=True)
        browser.close()

