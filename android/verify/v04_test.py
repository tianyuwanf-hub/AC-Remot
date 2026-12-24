#!/usr/bin/env python3
"""R6 v0.4 browser regression. Use the exact merged APK UI asset."""
from argparse import ArgumentParser
from datetime import datetime
from hashlib import sha256
import math
from pathlib import Path
import re
from playwright.sync_api import sync_playwright

p=ArgumentParser()
p.add_argument("html", type=Path)
p.add_argument("--browser")
p.add_argument("--screens",type=Path)
p.add_argument("--track",choices=("dial","timer","all"),default="all")
a=p.parse_args()
asset=a.html.read_bytes()
print("HTML SHA-256:",sha256(asset).hexdigest(),flush=True)
HOME="https://appassets.androidplatform.net/assets/index.html"
CSP="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'"
ERRORS,REQUESTS,CHECKS=[],[],[]
if a.screens:
    a.screens.mkdir(parents=True,exist_ok=True)

def check(v,label):
    if not v:
        raise AssertionError(label)
    CHECKS.append(label)
    print("PASS "+label,flush=True)

def route(r):
    if r.request.url==HOME and r.request.method=="GET":
        r.fulfill(body=asset,content_type="text/html; charset=utf-8",headers={"Content-Security-Policy":CSP})
    else:
        REQUESTS.append(r.request.url);r.abort()

def start(browser, at="2026-12-14T23:55:00+08:00", *, old=None, reuse=False, time_zone="Asia/Shanghai", go=True):
    global ctx, tab, cdp
    if not reuse:
        ctx=browser.new_context(viewport={"width":390,"height":844},device_scale_factor=2,locale="zh-CN",
          timezone_id=time_zone,is_mobile=True,has_touch=True,offline=True,service_workers="block")
        ctx.route("**/*",route)
        ctx.add_init_script("""window.__bridge={submit:[],query:[],sync:[]}; window.R6Relay={
          submit(j){__bridge.submit.push(JSON.parse(j))},status(id){__bridge.query.push(id)},
          syncPlans(j){const payload=JSON.parse(j);__bridge.sync.push(payload); if(!window.__rejectSync) R6Timer.setSyncStatus("syncing",payload);},configure(){}};""")
    tab=ctx.new_page()
    tab.set_default_timeout(2600)
    tab.on("pageerror",lambda e:ERRORS.append(str(e)))
    tab.on("console",lambda m:ERRORS.append(m.text) if m.type=="error" else None)
    tab.on("websocket",lambda w:REQUESTS.append(w.url))
    tab.clock.install(time=at)
    if old:
        tab.add_init_script(script="if(!localStorage.getItem('r6.demo.v1')) localStorage.setItem('r6.demo.v1',JSON.stringify("+__import__("json").dumps(old)+"));")
    cdp=ctx.new_cdp_session(tab)
    if go:
        tab.goto(HOME)
        tab.wait_for_function("!!window.R6")

def click(*ids):
    for k in ids: tab.locator("#"+k).first.click()

def state(): return tab.evaluate("R6.getState()")
def temp(): return state()["draft"]["tempC"]
def submitted(): return tab.evaluate("window.__bridge.submit")
def shot(name,reset=False):
    if a.screens:
        if reset: tab.evaluate("scrollTo(0,0)")
        tab.screenshot(path=a.screens/f"r6-v04-{name}.png",animations="disabled")

def drag(deg_seq,dist=113,pointer="touch"):
    tab.locator("#dial").scroll_into_view_if_needed()
    points=tab.locator("#dial > svg").evaluate("""(svg,{angles,dist})=>{
      const pt = svg.createSVGPoint();const ctm = svg.getScreenCTM();
      return angles.map(d=>{const a=d*Math.PI/180;
        pt.x=150+dist*Math.cos(a);pt.y=125.5+dist*Math.sin(a);const p=pt.matrixTransform(ctm);return {x:p.x,y:p.y};});}""",{"angles":deg_seq,"dist":dist})
    if pointer=="touch":
        for i,point in enumerate(points):
            cdp.send("Input.dispatchTouchEvent",{"type":"touchStart" if i==0 else "touchMove","touchPoints":[point|{"id":1}]})
        cdp.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
    else:
        tab.mouse.move(*points[0].values());tab.mouse.down()
        for point in points[1:]: tab.mouse.move(*point.values())
        tab.mouse.up()
    return temp()

def dial(browser):
    start(browser)
    click("nav-remote")
    shot("remote",True)
    check(tab.locator("#dial").get_attribute("role")=="slider","表盘具备可访问滑杆语义")
    check(tab.locator("#dial").get_attribute("aria-valuenow")==str(temp()),"读屏数值与设定温度相符")
    check(drag([150,165,185])==18,"真实触控向左低温区拖动")
    check(drag([185,202,220,237,253,270])==23,"经过顶部中央对应 23°C")
    check(drag([270,296,313,332,352,369,390])==30,"跨越 atan2 正负支和 360°角缝到 30°C")
    check(drag([390,372,352,320,300,274,244,212,185,150])==16,"反向完整触控回到 16°C")
    check(drag([150,165,180,190],pointer="mouse")==18,"鼠标/触控使用同一温标")
    check(drag([150,146,135])==16,"低端略越界时钳制在 16°C")
    check(drag([390,398,409])==30,"高端略越界时钳制在 30°C")
    check(not state()["history"] and state()["lastEmitted"] is None and not submitted(),"拖动只改草稿，不提交模拟或联机命令")
    click("mode-fan")
    check(drag([160,180,200,230])==30 and tab.locator("#plus").is_disabled(),"送风模式阻止拖动与温度加减")
    click("mode-heat","power")
    check(drag([160,180,200,230])==30 and tab.locator("#minus").is_disabled(),"关机草稿阻止拖动与温度加减")
    click("power")
    dial=tab.locator("#dial")
    dial.focus()
    tab.keyboard.press("ArrowDown")
    check(temp()==29,"方向键可调整温度")
    tab.keyboard.press("Home")
    check(temp()==16,"Home 快捷回到温度下限")
    tab.keyboard.press("End")
    check(temp()==30,"End 快捷到温度上限")
    check("更多控制" not in tab.locator("#remote").inner_text(),"去除“更多控制”标题")
    ids=tab.locator("#additional button").evaluate_all("all=>all.map(x=>x.id)")
    check(ids==["verticalPosition","verticalSwing","sleep","display","auxHeat"],"五个独立附加选项，仅有上下方向")
    for i in ids:
        click(i)
        check(tab.locator("#shade").is_visible(), i+" 可单独编辑")
        click("close")
    for w,h in [(320,568),(390,844),(844,390)]:
        tab.set_viewport_size({"width":w,"height":h})
        check(tab.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),f"{w}×{h} 页面不水平溢出")
        click("sleep")
        check(tab.locator("#shade").is_visible(),f"{w}×{h} 页面可滚动到附加控制")
        click("close")
    tab.set_viewport_size({"width":390,"height":844})
    tab.evaluate("scrollTo(0,document.body.scrollHeight)")
    shot("remote-relay")
    check("确认发送" in tab.locator("#send").inner_text(),"底部保留单独确认发送按钮")
    ctx.close()

def tstamp(s): return int(datetime.fromisoformat(s).timestamp()*1000)
def advance(to,jump=False):
    delta=tstamp(to)-tab.evaluate("Date.now()")
    assert delta>=0, f"时间只能前进，{to=} {delta=}"
    if jump: tab.clock.fast_forward(delta)
    else: tab.clock.run_for(delta)

def payload(): return tab.evaluate("R6Timer.exportPlans()")
def stored(): return payload()["plans"]
def next_event(at=None):
    return tab.evaluate("(ms)=>R6Timer.nextEvent(ms==null?Date.now():ms)",at if isinstance(at,int) else tstamp(at) if at else None)
def action_is(ev,kind):
    return ev.get("kind")==kind or ev.get("action")==kind or ev.get("type")==kind or ev.get("target",{}).get("power") is (kind=="on")
def event_ms(ev):
    for k in ("at","atMs","when","epochMs","timestamp","epoch","time","dateTime"):
        v=ev.get(k)
        if isinstance(v,(int,float)): return int(v if v>1e12 else v*1000)
        if isinstance(v,str) and "T" in v:
            return tstamp(v.replace("Z","+00:00"))
    raise AssertionError(f"unknown timestamp format: {ev}")
def check_event(ev, kind, at, title):
    check(bool(ev) and action_is(ev,kind) and event_ms(ev)==tstamp(at),title+" "+str(ev))

def set_plan(kind="pair",on="23:58",off="00:03",repeat="weekly",days=(1,),date=None,create=True):
    if create: click("addTimer")
    tab.select_option("#timerKind",kind)
    if kind!="off": tab.fill("#onTime",on)
    if kind!="on": tab.fill("#offTime",off)
    tab.select_option("#repeat",repeat)
    if repeat=="weekly":
        for j,b in enumerate(tab.locator("#weekly .days button").all(),1):
            if (b.get_attribute("aria-pressed")=="true") != (j in days): b.click()
    if repeat=="once" and date: tab.fill("#date",date)
    click("save")

def timer(browser):
    # Deliberately run in a New York device timezone; project clocks stay Beijing time.
    start(browser,time_zone="America/New_York")
    click("nav-timer")
    set_plan()
    check(payload()["timeZone"]=="Asia/Shanghai" and len(stored())==1,"一个计划同存开机和关机时刻，明确北京时间")
    stored_before=stored()
    print("Plan fixture",stored_before,flush=True)
    check_event(next_event("2026-12-14T23:56:00+08:00"),"on","2026-12-14T23:58:00+08:00","周一开机下一时刻")
    check_event(next_event("2026-12-15T00:01:00+08:00"),"off","2026-12-15T00:03:00+08:00","跨午夜关机继承周一启动日")
    check_event(next_event("2026-12-15T00:04:00+08:00"),"on","2026-12-21T23:58:00+08:00","周二不误触发只有周一的计划")
    check("23:58" in tab.locator("#timers").inner_text() and "00:03" in tab.locator("#timers").inner_text(),"列表同一项呈现两时刻")
    tab.clock.run_for(2500)
    shot("schedule",True)
    check(tab.locator("#timerSync").is_disabled() and "未同步" in tab.locator("#timerSyncStatus").inner_text(),"未配置时不宣称计划已同步")
    tab.evaluate("window.__timerRequests=[];addEventListener('r6:timer-sync-request',e=>window.__timerRequests.push(e.detail));R6Timer.setSyncAvailable(true)")
    check(tab.evaluate("__bridge.sync.length===0"),"启用同步按钮本身不发送计划")
    tab.evaluate("window.__rejectSync=true")
    click("timerSync")
    check(tab.evaluate("__bridge.sync.length===1") and not tab.locator("#timerSync").is_disabled()
          and "未同步" in tab.locator("#timerSyncStatus").inner_text(),"桥接尚未开始请求时不抢报同步中")
    tab.evaluate("window.__rejectSync=false")
    click("timerSync")
    snapshot=tab.evaluate("window.__timerRequests.at(-1)")
    check(snapshot==payload() and tab.evaluate("__bridge.sync.at(-1)")==snapshot and tab.locator("#timerSync").is_disabled(),
          "显式同步把完整快照传给原生桥接，原生确认开始后防连点")
    check(tab.evaluate("v=>R6Timer.setSyncStatus('saved',v)",snapshot) and "服务器" in tab.locator("#timerSyncStatus").inner_text()
          and "控制板已保存" not in tab.locator("#timerSyncStatus").inner_text(),"仅服务器确认不能冒称控制板已保存")
    tab.locator("#timers .entry").first.click()
    set_plan(on="23:57",create=False)
    check(not tab.evaluate("v=>R6Timer.setSyncStatus('confirmed',v)",snapshot),"编辑后拒绝已经过时的设备确认")
    check("未同步" in tab.locator("#timerSyncStatus").inner_text(),"编辑后回到未同步")
    tab.locator("#timers .entry").first.click()
    set_plan(create=False)
    stored_before=stored()
    tab.close();start(browser,at="2026-12-14T23:56:30+08:00",reuse=True,time_zone="America/New_York")
    check(stored()==stored_before,"计划与两个时间均持久化")
    advance("2026-12-14T23:58:08+08:00")
    check(len(state()["history"])==1 and state()["history"][0]["source"]=="timer" and state()["history"][0]["target"]["power"],"开机时刻只执行一次本机模拟")
    advance("2026-12-14T23:58:32+08:00")
    check(len(state()["history"])==1,"同一分钟重复 tick 不重入")
    advance("2026-12-15T00:03:08+08:00")
    check(len(state()["history"])==2 and not state()["history"][0]["target"]["power"],"次日关机在本机模拟执行")
    check(not submitted(),"定时不借真实发送桥接")
    click("nav-timer")
    tab.locator("#timers .entry").first.click()
    set_plan(on="23:50",off="00:05",create=False)
    check(len(stored())==1 and "23:50" in tab.locator("#timers").inner_text() and "00:05" in tab.locator("#timers").inner_text(),"编辑替换原计划而非另建")
    set_plan(kind="pair",on="09:00",off="09:00",repeat="daily")
    check(tab.locator("#shade").is_visible() and len(stored())==1,"同一对计划的开关机同分钟拒绝保存")
    check(tab.locator("#conflictTitle").inner_text()=="指令时间冲突","同一计划开关相同有明确提示")
    click("conflictOK","close")
    set_plan(kind="off",off="00:05",repeat="weekly",days=(2,))
    check(tab.locator("#conflictModal").is_visible() and len(stored())==1,"周二同分钟关机必须拦截，不能重叠关机")
    click("conflictOK")
    set_plan(kind="off",off="00:06",repeat="weekly",days=(2,),create=False)
    check(tab.locator("#shade").is_hidden() and len(stored())==2,"延后一分钟已不相交，编辑后可以保存")
    tab.locator("#timers .entry").last.click()
    click("delete")
    tab.locator("#timers .entry").first.click()
    click("delete")
    check(len(stored())==0,"删除计划同时删除两事件")
    tab.close();start(browser,at="2026-12-15T03:00:00+08:00",reuse=True)
    check(len(stored())==0,"重开后不复活删除的计划")
    ctx.close()

    start(browser,at="2026-12-14T23:56:45+08:00")
    click("nav-timer")
    set_plan(kind="on",on="23:58",repeat="daily")
    set_plan(kind="off",off="23:58",repeat="daily")
    preview=next_event("2026-12-14T23:57:00+08:00")
    check(tab.locator("#conflictModal").is_visible() and len(stored())==1,"同分钟跨计划开关冲突，第二条保存前拦截")
    check_event(preview,"on","2026-12-14T23:58:00+08:00","无效编辑不会篡改已保存计划")
    click("conflictOK","close")
    advance("2026-12-14T23:58:12+08:00")
    check(len(state()["history"])==1 and state()["history"][0]["target"]["power"],"到点只执行唯一已保存的开机")
    set_plan(kind="on",on="00:07",repeat="daily")
    advance("2026-12-15T00:07:12+08:00",jump=True)
    check(len(state()["history"])==1,"前台长时间挂起后恢复不会补发")
    ctx.close()

    start(browser,at="2026-12-14T23:55:00+08:00")
    click("nav-timer")
    set_plan(on="23:58",off="00:03",repeat="once",date="2026-12-14")
    check(len(stored())==1,"一次计划可以跨午夜")
    click("nav-remote","send")
    check(state()["manualHold"] and len(state()["history"])==1,"手动发送暂停两事件")
    advance("2026-12-14T23:58:12+08:00")
    check(len(state()["history"])==1 and state()["manualHold"],"暂停错过开机不执行")
    advance("2026-12-15T00:04:02+08:00")
    check(len(state()["history"])==1 and state()["manualHold"],"暂停跨午夜跳过关机，不自行恢复")
    click("resume")
    advance("2026-12-15T00:05:12+08:00")
    check(len(state()["history"])==1,"恢复不会补发过去的一次计划")
    check(next_event("2026-12-15T00:05:11+08:00") is None,"一次计划到期后没有下一事件")
    ctx.close()

    target={"power":True,"mode":"cool","tempC":27,"fan":"medium","sleep":True}
    old={"draft":target,"lastEmitted":None,"manualHold":True,"automationEnabled":False,
      "schedules":[{"id":1,"time":"07:15","date":"","days":[1,3],"enabled":True,"target":target},
                   {"id":2,"time":"22:45","date":"2026-12-17","days":[],"enabled":False,"target":dict(target,power=False)}],
      "rules":[],"history":[],"lastRuleAt":0,"latched":None,"lastMinute":"","seq":2,"relayChosen":False,"relayJob":None}
    start(browser,old=old,at="2026-12-15T05:02:00+08:00")
    click("nav-timer")
    check(len(stored())==2 and state()["manualHold"],"旧版两个定时迁移，不丢暂停")
    print("Migrated fixture",stored(),flush=True)
    check("07:15" in tab.locator("#timers").inner_text() and "22:45" in tab.locator("#timers").inner_text(),"旧版重复开机与停用一次性关机仍显示")
    check_event(next_event("2026-12-15T06:00:00+08:00"),"on","2026-12-16T07:15:00+08:00","旧版星期三开机事件迁移")
    click("resume")
    tab.close();start(browser,at="2026-12-16T07:14:48+08:00",reuse=True)
    advance("2026-12-16T07:15:14+08:00")
    check(state()["history"] and state()["history"][0]["target"]==target,"保留旧开机温度、模式、风速和睡眠设置")
    ctx.close()
    old["schedules"]=[{"id":i+1,"time":f"{i//2:02d}:{(i%2)*30:02d}","date":"","days":[1,3],
                        "enabled":True,"target":target} for i in range(25)]
    old["seq"]=25
    start(browser,old=old,at="2026-12-15T05:02:00+08:00")
    click("nav-timer")
    check(len(stored())==25 and tab.locator("#timers .entry").count()==25,"旧版 25 条计划不因新同步容量被截断")
    tab.evaluate("R6Timer.setSyncAvailable(true)")
    check(tab.locator("#timerSync").is_disabled() and "24" in tab.locator("#timerSyncStatus").inner_text(),"超出同步容量须明示，本机仍保留全部")
    click("addTimer")
    check(tab.locator("#shade").is_hidden() and len(stored())==25,"新建受上限约束，已有计划完整保留")
    tab.close();start(browser,at="2026-12-15T05:03:00+08:00",reuse=True)
    check(len(stored())==25,"容量超限的旧计划重开后仍完整")
    ctx.close()

with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=a.browser,headless=True)
    try:
        if a.track in ("dial","all"): dial(b)
        if a.track in ("timer","all"): timer(b)
        check(not REQUESTS,"无真实网络访问")
        check(not ERRORS,"无 JS/控制台错误")
        print(f"PASS: {len(CHECKS)} browser checks, Chromium only. No Android/R6/AC hardware results.",flush=True)
    finally:
        print("Unexpected requests:",REQUESTS,"Console/JS errors:",ERRORS,flush=True)
        b.close()

