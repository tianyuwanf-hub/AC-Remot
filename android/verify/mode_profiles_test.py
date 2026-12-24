#!/usr/bin/env python3
"""Offline R6 0.5 mode memory and 0.4 same-origin migration tests, using real bundled UI."""
from argparse import ArgumentParser
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
from playwright.sync_api import sync_playwright

ap = ArgumentParser()
ap.add_argument("asset", type=Path, help="Path to index.html or built APK")
ap.add_argument("--old", type=Path, help="Optional v0.4 index.html or old APK for real migration")
ap.add_argument("--browser", default=None, help="Path to Chromium")
args = ap.parse_args()

def read_asset(path):
    if path.suffix.lower() == ".apk":
        with ZipFile(path) as z:
            return z.read("assets/index.html")
    return path.read_bytes()

asset = read_asset(args.asset)
print("HTML SHA-256:", sha256(asset).hexdigest())
home = "https://appassets.androidplatform.net/assets/index.html"
policy = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'"
requests, errors, checks = [], [], []

def check(ok, name):
    if not ok:
        raise AssertionError(name)
    checks.append(name)
    print("PASS", name, flush=True)

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=args.browser,headless=True)
    ctx = b.new_context(locale="zh-CN",timezone_id="Asia/Shanghai",viewport={"width":376,"height":790},
        is_mobile=True,has_touch=True,offline=True,service_workers="block",reduced_motion="reduce")
    content = asset
    def route(r):
        if r.request.url == home and r.request.method == "GET":
            r.fulfill(body=content, content_type="text/html; charset=utf-8",
                headers={"Cache-Control":"no-store","Content-Security-Policy":policy})
        else:
            requests.append(r.request.url)
            r.abort()
    ctx.route("**/*",route)
    p = ctx.new_page()
    p.add_init_script("""window.calls=[];window.R6Relay={
      submit(command){calls.push(JSON.parse(command))},syncPlans(data){calls.push(JSON.parse(data))},
      configure(){},status(){}};""")
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.on("websocket",lambda ws:requests.append(ws.url))
    p.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
    p.clock.install(time="2026-12-15T12:30:10+08:00")
    p.set_default_timeout(3500)
    def goto():
        p.goto(home)
        p.wait_for_function("!!window.R6")
    def state(): return p.evaluate("R6.getState()")
    def tap(*ids):
        for key in ids:
            p.locator("#"+key).first.tap()
    def local(): return p.evaluate("JSON.parse(localStorage.getItem('r6.demo.v1'))")
    def replace(val): p.evaluate("(x)=>localStorage.setItem('r6.demo.v1',JSON.stringify(x))",val)
    def extra(key,option): tap(key,"extra-"+str(option))
    def target(mode,profile,temp=25): return dict(power=True,mode=mode,tempC=temp,**profile)
    defaults = {m:{"fan":"auto"} for m in ("heat","auto","fan","dry","cool")}
    goto()
    check(state()["modeProfiles"]==defaults,"五个模式默认为自动风速，附加项为不修改")
    heat = dict(fan="low",verticalPosition="step1",verticalSwing=False,auxHeat=True,sleep=True,display=False)
    cool = dict(fan="high",verticalSwing=True,sleep=False,display=True)
    if args.old:
        content = read_asset(args.old)
        p.evaluate("localStorage.clear()")
        goto()
        tap("mode-heat","fan-low","plus")
        for key,choice in (("verticalPosition",2),("auxHeat",1),("sleep",1),("display",2)):
            extra(key,choice)
        tap("send","nav-timer","addTimer","save","nav-auto","addRule","save","nav-remote")
        old = state()
        check(old["draft"]==target("heat",heat) and "modeProfiles" not in old,"0.4 实际旧包创建制热草稿、计划、规则和历史")
        content = asset
    else:
        old=state()
        del old["modeProfiles"]
        old.update(draft=target("heat",heat),rules=[dict(id=3,enabled=True,condition="above",threshold=28,target=target("cool",cool))],
                   timerPlans=[dict(id="plan-1",enabled=True,repeat="daily",onTime="22:30",offTime="07:00",onTarget=target("heat",heat))],
                   history=[dict(target=target("heat",heat),at=11000,source="manual")])
        replace(old)
    goto()
    check(local()["modeProfiles"]==dict(defaults,heat=heat) and state()["draft"]==old["draft"],"升级首次载入即持久化，仅迁移当前模式")
    check(all(state()[k]==old[k] for k in ("rules","timerPlans","history")),"旧温控、定时、历史均不改写")
    p.evaluate("R6.setRelayReady(true)")
    tap("mode-cool")
    check(state()["draft"]==target("cool",defaults["cool"]) and p.is_disabled("#auxHeat"),"制冷不继承制热风向、风速或辅热")
    tap("fan-high")
    extra("verticalSwing",1);extra("sleep",2);extra("display",1)
    tap("mode-fan","fan-medium");extra("verticalPosition",6)
    fan = dict(fan="medium",verticalPosition="step5",verticalSwing=False)
    tap("mode-dry","fan-low");extra("sleep",2);extra("display",2)
    dry = dict(fan="low",sleep=False,display=False)
    tap("mode-auto");extra("verticalPosition",4);extra("verticalSwing",0)
    auto = dict(fan="auto",verticalPosition="step3")
    profiles = dict(heat=heat,cool=cool,fan=fan,dry=dry,auto=auto)
    check(state()["modeProfiles"]==profiles and local()["modeProfiles"]==profiles,"五种配置独立，取消扫风指令不擦掉固定风向，明确关闭不等于不修改")
    check(p.evaluate("calls.length===0") and all(state()[k]==old[k] for k in ("rules","timerPlans","history")),"改主界面不发指令，也不修改旧定时/温控/历史")
    goto()
    check(state()["modeProfiles"]==profiles,"进程重载后保留五个配置")
    for mode in ("cool","fan","auto","dry","heat","cool","heat"):
        tap("mode-"+mode)
        check(state()["draft"]==target(mode,profiles[mode]),mode+" 恢复自己的风速和附加项")
    extra("verticalSwing",1)
    check("verticalPosition" not in state()["draft"] and state()["draft"]["verticalSwing"],"当前模式主动扫风清除本模式的固定风向")
    extra("verticalPosition",2)
    check(state()["modeProfiles"]==profiles,"恢复固定档时仅本模式停止扫风")
    tap("nav-timer")
    p.locator("#timers .entry").first.tap()
    p.select_option("#timerMode","cool")
    check(p.input_value("#timerFan")=="high" and "上下扫风" in p.inner_text("#timerDraftNote"),"编辑定时切换制冷，使用制冷快照而非旧模式的隐藏档位")
    p.select_option("#timerFan","medium")
    p.select_option("#timerMode","heat")
    check(p.input_value("#timerFan")=="low" and "开启辅热" in p.inner_text("#timerDraftNote"),"定时切回原模式保留已存定时目标")
    p.select_option("#timerMode","cool")
    check(p.input_value("#timerFan")=="medium","定时中单独修改的风速可在本次编辑内恢复")
    tap("save")
    plan=state()["timerPlans"][0]["onTarget"]
    check(plan==target("cool",dict(cool,fan="medium")) and state()["modeProfiles"]==profiles,"保存定时不反写遥控页，无跨模式隐藏设置")
    tap("nav-remote","mode-cool","fan-low")
    extra("verticalPosition",5)
    check(state()["timerPlans"][0]["onTarget"]==plan,"修改主界面不反写已存定时")
    tap("mode-heat")
    p.evaluate("R6.setRelayReady(true)")
    check(p.evaluate("calls.length===0"),"切模式和改定时均不自动提交或同步")
    tap("send")
    check(p.evaluate("calls.length===1") and p.evaluate("calls[0].target")==target("heat",heat),"确认后只提交当前制热目标，不携带其他模式或内部字段")
    corrupted=local()
    corrupted["modeProfiles"].update(auto={"fan":["low"],"power":False,"sleep":"false"},fan=None,
       cool={"fan":"medium","verticalSwing":True,"verticalPosition":"step1","auxHeat":True,"display":False})
    replace(corrupted)
    goto()
    profile=state()["modeProfiles"]
    check(profile["heat"]==heat and profile["dry"]==dry and profile["fan"]==profile["auto"]=={"fan":"auto"}
          and profile["cool"]=={"fan":"medium","verticalSwing":True,"display":False},"损坏配置按项修复，保留其他模式并过滤非法组合")
    check(not requests and not errors,"没有页面错误、外网访问或意外 WebSocket")
    b.close()
print(len(checks),"checks passed")
