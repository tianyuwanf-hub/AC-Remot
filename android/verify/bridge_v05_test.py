#!/usr/bin/env python3
"""R6 0.5 WebView UI browser regression with an inert native bridge. No requests leave the browser."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json, re
from playwright.sync_api import sync_playwright

p=ArgumentParser()
p.add_argument("html", type=Path)
p.add_argument("--browser")
p.add_argument("--screens",type=Path)
p.add_argument("--payloads",type=Path,help="Export inert test command fixtures for the relay contract checks")
args=p.parse_args()
asset=args.html.read_bytes()
print("HTML SHA-256:",sha256(asset).hexdigest())
HOME="https://appassets.androidplatform.net/assets/index.html"
CSP="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'"
ERRORS, REQUESTS, TESTS=[],[],[]
if args.screens:
    args.screens.mkdir(parents=True,exist_ok=True)
def affirm(v,name):
    if not v:
        raise AssertionError(name)
    TESTS.append(name)
    print("PASS "+name,flush=True)
def route(r):
    if r.request.url==HOME and r.request.method=="GET":
        r.fulfill(status=200,content_type="text/html; charset=utf-8",headers={"Content-Security-Policy":CSP,"Cache-Control":"no-store"},body=asset)
    else:
        REQUESTS.append(r.request.url)
        r.abort()
def startup(c):
    global tab
    tab=c.new_page()
    tab.set_default_timeout(2500)
    tab.on("pageerror",lambda e:ERRORS.append(str(e)))
    tab.on("console",lambda m:ERRORS.append(m.text) if m.type=="error" else None)
    tab.on("websocket",lambda w:REQUESTS.append(w.url))
    tab.clock.install(time="2026-12-14T22:08:40.000Z")
    tab.goto(HOME)
    tab.wait_for_function("!!window.R6")
def st(): return tab.evaluate("R6.getState()")
def calls(): return tab.evaluate("window.__bridgeCalls")
def submitted(): return calls()["submit"]
def click(*ids):
    for i in ids:
        tab.locator("#"+i).first.click()
def extra(id,value): click(id,"extra-"+str(value))
def cb(j,status,reason=None):
    data={"id":j,"status":status}
    if reason: data["errorCode"]=reason
    tab.evaluate("ev=>R6.onRelayStatus(ev)",data)
def ready(v=True): tab.evaluate("v=>R6.setRelayReady(v)",v)
def label(): return tab.locator("#last").inner_text()
def check_state(code, words):
    affirm(st()["relayJob"]["status"]==code and words in label(),code+" 有独立状态文案")
def shot(name):
    if args.screens:
        tab.clock.fast_forward(2700)
        tab.evaluate("scrollTo(0,0)")
        tab.screenshot(path=args.screens / f"r6-v05-{name}.png", animations="disabled")

def run(ctx):
    startup(ctx)
    affirm(tab.locator("header").count()==0 and tab.locator("#hero #power").count()==1 and "离线" in tab.locator("#relayTag").inner_text(),"移除标题栏，中央电源和明确离线默认状态")
    shot("home")
    affirm(tab.locator("#modes button").all_text_contents()==["制热","自动","送风","除湿","制冷"],"模式顺序及五项模式")
    affirm(tab.locator("#fans button").all_text_contents()==["自动","低","中","高"],"四档风速")
    affirm(tab.locator("#additional button").evaluate_all("els=>els.map(e=>e.id)")==["verticalPosition","verticalSwing","sleep","display","auxHeat"],"只提供上下风向、上下扫风及三项附加功能")
    for mode in ["cool","dry","auto","fan"]:
        click("mode-"+mode)
        affirm(tab.locator("#auxHeat").is_disabled(),mode+" 不允许开启辅热")
    affirm(tab.locator("#minus").is_disabled(),"送风不调整温度")
    click("mode-heat","fan-high","plus")
    extra("verticalPosition",3)
    affirm(st()["draft"]["verticalPosition"]=="step2" and st()["draft"]["verticalSwing"] is False,"固定上下档位与自动扫风互斥")
    extra("verticalSwing",1)
    affirm(st()["draft"]["verticalSwing"] is True and "verticalPosition" not in st()["draft"],"开启上下扫风清除固定档位")
    extra("sleep",1); extra("display",2); extra("auxHeat",1)
    affirm(not st()["history"] and not submitted(),"改草稿不发命令，也不造记录")
    click("relayConfig")
    affirm(calls()["configure"]==1 and not submitted(),"打开配置不发送")
    click("send")
    affirm(len(st()["history"])==1 and not submitted() and "非空调反馈" in label(),"离线确认只写模拟记录")
    click("resume")
    ready()
    affirm("空调状态未知" in tab.locator("#relayTag").inner_text() and not submitted(),"启用服务器不发送，不宣称设备在线")
    click("fan-medium","send")
    j1=submitted()[0]["id"]
    expected={"power":True,"mode":"heat","tempC":25,"fan":"medium","verticalSwing":True,"sleep":True,"display":False,"auxHeat":True}
    affirm(re.fullmatch(r"[0-9a-f-]{36}",j1) and submitted()==[{"id":j1,"target":expected}],"按确认产生唯一 ID 和完整动作目标，没有左右字段")
    check_state("submitting","正在请求")
    affirm(tab.locator("#send").is_disabled(),"提交中禁止再次发送")
    cb("not-this-command","emitted")
    affirm(st()["relayJob"]["status"]=="submitting","忽略其他命令状态")
    cb(j1,"queued")
    check_state("queued","服务器已受理")
    affirm(st()["manualHold"] and len(st()["history"])==1,"服务器受理后暂停本机自动，但不写模拟历史")
    click("plus")
    tab.evaluate("document.querySelector('#send').click()")
    affirm(tab.locator("#send").is_disabled() and len(submitted())==1 and st()["relayJob"]["target"]==expected,"待处理时改草稿也不重复提交或篡改已确认目标")
    cb(j1,"dispatched")
    check_state("dispatched","等待发射记录")
    cb(j1,"queued")
    affirm(st()["relayJob"]["status"]=="dispatched","忽略已交给 R6 后迟到的排队状态")
    cb(j1,"emitted")
    check_state("emitted","空调无反馈")
    cb(j1,"failed"); cb(j1,"emitted"); cb(j1,"queued")
    affirm(st()["relayJob"]["status"]=="emitted","终态不因迟到或重复回调倒退")
    shot("emitted")
    tab.locator("#relayQuery").evaluate("el=>{el.click();el.click()}")
    affirm(calls()["status"]==[j1] and len(submitted())==1,"查询去重且只查询原命令 ID，不重发")
    click("mode-cool","send")
    j2=submitted()[1]["id"]
    affirm(j2!=j1 and "auxHeat" not in submitted()[1]["target"],"切换非制热清除辅热后发新 ID")
    cb(j1,"emitted")
    affirm(st()["relayJob"]["id"]==j2 and st()["relayJob"]["status"]=="submitting","上一条命令迟到回调不影响新命令")
    cb(j2,"failed","unsupported_intent")
    check_state("failed","未确认空调状态")
    click("power","send")
    j3=submitted()[2]["id"]
    affirm(set(submitted()[2]["target"])=={"power","mode","tempC","fan"} and not submitted()[2]["target"]["power"],"关机不携带附加命令")
    cb(j3,"expired","not_dispatched_before_expiry")
    check_state("expired","已过期")
    click("power","send")
    j4=submitted()[3]["id"]
    tab.clock.fast_forward(31000)
    check_state("unknown","未自动重发")
    affirm(len(submitted())==4,"超时不自动重发")
    click("send")
    affirm(tab.locator("#sendNew").is_visible() and len(submitted())==4,"结果未知时建立新命令需再次确认")
    click("close","relayQuery")
    affirm(calls()["status"][-1]==j4 and len(submitted())==4,"可取消重发，随后仅查询")
    tab.clock.fast_forward(2000)
    click("send","sendNew")
    j5=submitted()[4]["id"]
    affirm(len({x["id"] for x in submitted()})==5,"再次确认创建新命令，不复用原 ID")
    if args.payloads:
        args.payloads.write_text(json.dumps(submitted(),ensure_ascii=False,indent=2)+"\n")
    cb(j5,"dispatched")
    tab.close()
    startup(ctx)
    affirm(st()["relayJob"]["id"]==j5 and st()["relayJob"]["status"]=="unknown" and tab.locator("#send").is_disabled(),"重开页面将不确定发射标为未知且不补发")
    affirm(not submitted() and "待配置" in tab.locator("#relayTag").inner_text(),"重开时无凭据不会自动连接")
    ready()
    click("relayQuery")
    affirm(calls()["status"]==[j5] and not submitted(),"重开可查询旧 ID，不提交重放")
    cb(j5,"emitted")
    check_state("emitted","空调无反馈")
    click("nav-auto","simulate")
    affirm("服务器模式不运行" in tab.locator("#result").inner_text() and not submitted(),"服务器模式不推送本机规则")
    click("nav-timer","addTimer")
    tab.select_option("#timerKind","off")
    tab.select_option("#repeat","daily")
    tab.fill("#offTime","06:11")
    click("save")
    count=len(st()["history"])
    tab.clock.fast_forward(tab.evaluate("Date.parse('2026-12-15T06:11:14+08:00')-Date.now()"))
    affirm(len(st()["history"])==count and not submitted(),"服务器模式到点不补发本机定时")
    ready(False)
    click("nav-remote","plus","send")
    affirm(len(st()["history"])==count+1 and not submitted() and "非空调反馈" in label(),"明确切回离线后只记录模拟")
    for w,h in [(320,568),(390,844),(844,390)]:
        tab.set_viewport_size({"width":w,"height":h})
        for screen in ("remote","timer","auto"):
            click("nav-"+screen)
            ok=tab.evaluate("""()=>document.documentElement.scrollWidth<=innerWidth+1 && [...document.querySelectorAll('button')].filter(x=>x.offsetWidth).every(x=>(x.getAttribute('aria-label')||x.innerText).trim())""")
            affirm(ok,f"{w}×{h} {screen} 不水平越界，按钮有文本或名称")

with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=args.browser,headless=True)
    try:
        ctx=b.new_context(viewport={"width":390,"height":844},device_scale_factor=2,locale="zh-CN",
                          timezone_id="Asia/Shanghai",is_mobile=True,has_touch=True,offline=True,service_workers="block")
        ctx.route("**/*",route)
        ctx.add_init_script("""window.__bridgeCalls={submit:[],status:[],configure:0};
        window.R6Relay={configure(){__bridgeCalls.configure++}, submit(body){__bridgeCalls.submit.push(JSON.parse(body))},status(id){__bridgeCalls.status.push(id)}};""")
        run(ctx)
        affirm(not REQUESTS,"无真实网络请求")
        affirm(not ERRORS,"无页面异常或控制台错误")
        print(f"PASS: {len(TESTS)} browser checks, inert native bridge. No Android/R6/AC hardware results.")
    finally:
        print("Unexpected requests:",REQUESTS,"Console/JS errors:",ERRORS)
        b.close()

