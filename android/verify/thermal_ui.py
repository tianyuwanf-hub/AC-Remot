#!/usr/bin/env python3
"""R6 0.6 exact APK/HTML browser tests. No commands, servers or hardware.
Usage: python thermal_ui.py NEW.apk --old-apk R6-Remote-0.5.0.apk --browser $BROWSER --screens out
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
from playwright.sync_api import sync_playwright

args=ArgumentParser()
args.add_argument('asset',type=Path)
args.add_argument('--browser')
args.add_argument('--old-apk',required=True,type=Path)
args.add_argument('--screens',type=Path)
a=args.parse_args()
def read(p):
    if p.suffix.lower()=='.apk':
        with ZipFile(p) as kin:
            return kin.read('assets/index.html')
    return p.read_bytes()
new,old=read(a.asset),read(a.old_apk)
print('HTML SHA-256:',sha256(new).hexdigest(),'old:',sha256(old).hexdigest(),flush=True)
if a.screens: a.screens.mkdir(exist_ok=True,parents=True)
url='https://appassets.androidplatform.net/assets/index.html'
csp="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'"
passed=[];failures=[]
def check(ok,title):
    if not ok: raise AssertionError(title)
    passed.append(title);print('PASS',title,flush=True)

class Trial:
    def __init__(self,b,doc=new):
        self.doc=doc
        self.ctx=b.new_context(viewport={'width':360,'height':800},locale='zh-CN',timezone_id='Asia/Shanghai',
                  device_scale_factor=2 if a.screens else 1,reduced_motion='reduce',offline=True,service_workers='block',
                  is_mobile=True,has_touch=True)
        self.ctx.route('**/*',self.route)
        self.p=p=self.ctx.new_page()
        p.on('pageerror',lambda e:failures.append(str(e)))
        p.on('console',lambda e:failures.append(e.text) if e.type=='error' else None)
        p.on('websocket',lambda w:failures.append('websocket '+w.url))
        p.add_init_script("""window.calls=[]; window.R6Relay={
          submit(){calls.push('submit')},status(){calls.push('status')},
          configure(){calls.push('config')},syncPlans(){calls.push('sync')}};""")
        p.set_default_timeout(5500)
        p.clock.install(time='2026-12-15T12:33:19+08:00')
        p.goto(url);p.wait_for_function('!!window.R6')
        self.tap('nav-auto')
    def route(self,r):
        if r.request.url!=url or r.request.method!='GET':
            failures.append(r.request.url);r.abort()
        else:
            r.fulfill(body=self.doc,content_type='text/html; charset=utf-8',
              headers={'Content-Security-Policy':csp,'Cache-Control':'no-store'})
    def reload(self):
        assert not self.p.evaluate('calls')
        self.doc=new;self.p.reload();self.p.wait_for_function('!!window.R6');self.tap('nav-auto')
    def close(self):
        assert not self.p.evaluate('calls')
        self.ctx.close()
    def tap(self,*ids):
        for name in ids:self.p.locator('#'+name).tap()
    def row(self,n,part='.toggle'):
        self.p.locator('#rules .ruleRow').nth(n-1).locator(part).tap()
    def text(self,name):return self.p.locator('#'+name).inner_text()
    def rule(self,condition,threshold,mode,aim=None,create=True):
        p=self.p
        if create:self.tap('addRule')
        p.select_option('#condition',condition)
        p.fill('#ruleThreshold',str(threshold))
        p.select_option('#ruleMode',mode)
        if aim is not None:p.select_option('#ruleTarget',str(aim))
        self.tap('save')
    def state(self):return self.p.evaluate('R6.getState()')
    def count(self):return len(self.state()['history'])
    def sample(self,t):
        self.p.fill('#sample',str(t));self.tap('simulate');return self.text('result')
    def modal(self,*words):
        if not self.p.locator('#conflictModal').is_visible():return False
        m=self.text('conflictDialog')
        if not all(w in m for w in words): print(m)
        return self.text('conflictTitle')=='指令温度冲突' and all(w in m for w in words)
    def shot(self,name):
        if a.screens:
            self.p.clock.fast_forward(2700)
            self.p.evaluate('scrollTo(0,0)')
            self.p.screenshot(path=a.screens/('v06-auto-'+name+'.png'),animations='disabled')

def migration(b):
    u=Trial(b,old)
    u.rule('below',22,'heat',26)
    u.rule('above',23,'cool',26)
    u.tap('automation')
    before=u.state()
    check(len(before['rules'])==2 and before['automationEnabled'],'0.5.0 真实页面可保存并启用截图中的两条 26°C 目标')
    u.reload()
    check(u.state()['rules']==before['rules'] and u.state()['automationEnabled']==before['automationEnabled']
          and u.modal('规则 1','制热到 26°C','规则 2','制冷目标不能高于','23°C'),
          '0.6 同源升级保留原值，指出制热途中遇到制冷阈值及制冷目标方向错误')
    u.shot('conflict')
    u.tap('conflictOK')
    check(u.p.locator('#rules .issueTag').count()==2 and u.state()['latched'] is None,
          '旧两条均标记暂停，未保留可执行的错误锁存')
    for temp in (21,24,29):
        check('冲突' in u.sample(temp) and u.modal('规则 1','规则 2') and u.count()==0,
              f'截图冲突在 {temp}°C 时均不选择动作，记录未写入')
        u.tap('conflictOK')
    u.tap('automation','automation')
    check(u.modal('制热到 26°C') and not u.state()['automationEnabled'],'旧冲突允许关闭总开关，但阻止再次打开')
    u.tap('conflictOK');u.row(1)
    check(u.p.locator('#rules .issueTag').count()==1 and '规则 2 和 2' not in u.text('ruleProblem'),'只剩单项错误时不显示与自身冲突')
    u.tap('ruleWarning')
    check(u.modal('规则 2','制冷目标不能高于') and u.p.locator('#conflictBody p').count()==1,
          '单项不合法可单独解释，错误弹窗不重复列出自己')
    u.tap('conflictOK');u.row(2);u.row(2)
    check(u.modal('制冷目标不能高于') and not u.state()['rules'][1]['enabled'],'单独重启高于 23°C 制冷到 26°C 被拒绝')
    u.tap('conflictOK');u.row(2,'.entry')
    u.rule('above',27,'cool',26,False)
    check(not u.state()['rules'][1]['enabled'] and u.state()['rules'][1]['threshold']==27,'修复停用项不擅自启用')
    u.row(2);u.tap('automation')
    check('没有符合' in u.sample(24) and u.count()==0,'室温 24°C 不模拟制冷至 26°C')
    check('已模拟' in u.sample(29) and u.count()==1 and u.state()['history'][0]['target']['tempC']==26,
          '合法单侧高于 27°C 制冷至 26°C，室温 29°C 可模拟一次')
    u.close()

def acceptance(b):
    u=Trial(b)
    for kind,threshold,mode,target,reason in [
        ('above',23,'cool',26,'制冷目标不能高于'),
        ('below',22,'heat',21,'制热目标不能低于'),
        ('below',22,'cool',20,'制冷只能选'),
        ('above',23,'heat',25,'制热只能选')]:
        u.rule(kind,threshold,mode,target)
        check(u.modal(reason) and not u.state()['rules'],f'拒绝单条 {kind}{threshold} → {mode}{target}，原表不变')
        u.tap('conflictOK','close')
    u.rule('below',22,'heat',26)
    u.rule('above',23,'cool',26)
    check(u.modal('到达目标前','制冷目标不能高于') and len(u.state()['rules'])==1,
          '新建截图组合被拦截，弹窗同时说明两个独立问题')
    u.tap('conflictOK')
    u.rule('above',25,'off',create=False)
    check(u.modal('关机区间','0.5°C'),'高温关机不能截断升温过程')
    u.tap('conflictOK')
    u.rule('above',26.4,'off',create=False)
    check(u.modal('阈值过近'),'制热到 26°C 和高于 26.4°C 关机，0.4°C 余量不足')
    u.tap('conflictOK')
    u.rule('above',26.5,'off',create=False)
    check(len(u.state()['rules'])==2,'高于 26.5°C 关机，0.5°C 余量通过')
    u.tap('automation')
    check('已模拟' in u.sample(26.6) and not u.state()['lastEmitted']['power'],'非温度目标的关机动作仍可单独模拟')
    u.close()
    u=Trial(b)
    u.rule('above',25,'cool',21);u.rule('below',22,'off')
    check(u.modal('规则 1','制冷到 21°C','关机区间') and len(u.state()['rules'])==1,'低温关机不能截断降温过程（反序）')
    u.tap('conflictOK')
    u.rule('below',20.6,'off',create=False)
    check(u.modal('阈值过近'),'制冷到 21°C 和低于 20.6°C 关机，0.4°C 余量不足')
    u.tap('conflictOK')
    u.rule('below',20.5,'off',create=False)
    check(len(u.state()['rules'])==2,'低于 20.5°C 关机，0.5°C 余量通过')
    u.close()

def trajectories(b):
    u=Trial(b)
    u.rule('below',22,'heat',24);u.rule('above',25,'cool',23)
    check(u.modal('制热目标不能高于制冷目标'),'即使未穿过触发点，也不能设成制热目标高于制冷目标')
    u.tap('conflictOK','close');u.row(1,'.entry')
    u.rule('below',22,'heat',23,False);u.rule('above',25,'cool',24)
    check(len(u.state()['rules'])==2 and not u.p.locator('#ruleWarning').is_visible(),'低于 22°C 制热到 23°C，高于 25°C 制冷到 24°C 可用')
    u.tap('automation');u.shot('comfort')
    check('已模拟' in u.sample(21.9) and u.state()['lastEmitted']['mode']=='heat','低于下阈值 0.1°C 时制热')
    for temp in (22.1,22.5,22.9,23,24,25):
        u.sample(temp)
        check(u.count()==1,f'从加热出发至 {temp}°C 不提前制冷或重复加热')
    check('不足 5 分钟' in u.sample(25.1) and u.count()==1,'温度跳升至制冷区域仍受 5 分钟保护')
    u.p.clock.fast_forward(301000)
    check('已模拟' in u.sample(25.1) and u.state()['lastEmitted']['mode']=='cool','保护到期且超上阈值 0.1°C，允许制冷')
    for temp in (24.9,24.5,24.1,24,23,22):
        u.sample(temp)
        check(u.count()==2,f'从制冷出发至 {temp}°C 不提前加热或重发')
    u.p.evaluate('R6.setRelayReady(true)')
    check('服务器模式不运行' in u.sample(20) and u.count()==2,'连接模拟服务器时本机规则不调用发令桥')
    u.close()

def boundary(b):
    u=Trial(b)
    u.rule('below',22,'heat',22);u.rule('above',23,'cool',23)
    u.tap('automation')
    check('没有符合' in u.sample(22) and '没有符合' in u.sample(23) and not u.count(),'严格触发，恰好等于阈值不新发命令')
    u.sample(21.9);u.p.clock.fast_forward(301000)
    check('已达到' in u.sample(22) and '已达到' in u.sample(22.4) and u.count()==1,
          '制热锁存回差内已达到或超过目标，明确拒绝重复/反向动作')
    check('已模拟' in u.sample(23.1) and u.count()==2,'从低温一次跳至高温区且已过保护时间，正确切换')
    check('已达到' in u.sample(23) and '已达到' in u.sample(22.6) and u.count()==2,
          '制冷锁存回差内已达到或低于目标，明确拒绝重复/反向动作')
    u.tap('nav-remote','send','nav-auto')
    check('手动暂停' in u.sample(19) and u.count()==3 and u.state()['manualHold'],'手动确认后继续保护，不自动恢复')
    u.close()

with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=a.browser,headless=True)
    try:
        for test in [migration,acceptance,trajectories,boundary]:test(b)
        check(not failures,'无意外网络请求、原生桥接发送、JS 或控制台异常')
        print('PASS:',len(passed),'Chromium checks. No real hardware, Android or AC feedback.')
    finally:
        print('Errors:',failures)
        b.close()

