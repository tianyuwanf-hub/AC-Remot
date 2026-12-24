#!/usr/bin/env python3
"""R6 0.6 independent setpoints and 0.5 upgrade. Offline Chromium, inert native bridge."""
from argparse import ArgumentParser
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
from playwright.sync_api import sync_playwright

ap = ArgumentParser()
ap.add_argument("asset", type=Path, help="Path to index.html or built APK")
ap.add_argument("--old", type=Path, required=True,help="v0.5 index.html or APK for real UI migration")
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
    cdp=ctx.new_cdp_session(p)
    def drag(*temperatures):
        p.locator("#dial").scroll_into_view_if_needed()
        coords=p.evaluate("""values=>{
          const svg=document.querySelector('#dial>svg'),pt=svg.createSVGPoint(),m=svg.getScreenCTM();
          return values.map(t=>{
             const a=(150+(t-16)*240/14)*Math.PI/180;
             pt.x=150+123*Math.cos(a);pt.y=125.5+123*Math.sin(a);
             const q=pt.matrixTransform(m);return {x:q.x,y:q.y,id:1};
          })
        }""",list(temperatures))
        for i,point in enumerate(coords):
            cdp.send("Input.dispatchTouchEvent",{"type":"touchMove" if i else "touchStart","touchPoints":[point]})
            p.wait_for_timeout(58)
        p.wait_for_timeout(100)
        cdp.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
        p.wait_for_timeout(220)
    def temps():
        return {mode:profile["tempC"] for mode,profile in state()["modeProfiles"].items()}
    def pick(mode):
        tap("mode-"+mode)
    def editor(mode):
        p.select_option("#timerMode",mode)
    def number():
        return int(p.input_value("#timerTemp"))
    def display(value):
        return (state()["draft"]["tempC"]==value and p.inner_text("#temp")==str(value)
           and p.get_attribute("#dial","aria-valuenow")==str(value))
    def quiet():
        return p.evaluate("calls.length===0")
    # Create saved state under the true v0.5 UI, then swap only the asset.
    content=read_asset(args.old)
    print("Old file SHA-256:",sha256(args.old.read_bytes()).hexdigest())
    print("Old HTML SHA-256:",sha256(content).hexdigest())
    goto()
    tap("mode-heat","plus","plus","plus","fan-low")
    extra("auxHeat",1);extra("verticalPosition",2)
    tap("mode-cool","fan-high")
    extra("verticalSwing",1);extra("display",2)
    tap("mode-heat","nav-timer","addTimer","save","nav-auto","addRule","save","nav-remote")
    old=state()
    check(old["draft"]["tempC"]==27 and len(old["timerPlans"])==1 and len(old["rules"])==1 and
          all("tempC" not in v for v in old["modeProfiles"].values()),"旧版真实界面保存共用 27°C、两套风向/风速、定时和温控")
    content=asset
    goto()
    seeded={m:dict(v,tempC=27) for m,v in old["modeProfiles"].items()}
    check(state()["draft"]==old["draft"] and local()["modeProfiles"]==seeded,"首次升级仅用原共享温度初始化各模式，保留旧设置并立即落盘")
    check(all(state()[k]==old[k] for k in ("timerPlans","rules","history")) and quiet(),"升级不修改定时、温控或历史，不自动发送")
    tap("plus","plus")
    check(display(29) and temps()["cool"]==27,"制热加至 29°C 不改制冷")
    pick("cool")
    check(display(27) and state()["draft"]["verticalSwing"] and state()["draft"]["fan"]=="high","切回制冷显示自己的温度、风速和扫风")
    drag(27,25,23,21,19)
    check(display(19) and temps()["heat"]==29,"触屏拖动制冷至 19°C 不改制热")
    pick("auto");tap("minus","minus")
    pick("dry");drag(27,26,24,22)
    pick("fan")
    expected={"heat":29,"cool":19,"auto":25,"dry":22,"fan":27}
    check(temps()==expected and p.is_disabled("#minus") and p.is_disabled("#plus") and p.is_hidden("#degree"),"自动与除湿独立，送风保留协议占位温度但禁用调温")
    drag(20,23,25)
    check(temps()==expected and state()["draft"]["tempC"]==27 and quiet(),"送风拖动无效，不写入其他模式或发出命令")
    check(local()["modeProfiles"]==state()["modeProfiles"],"实际本地存储含各自温度")
    goto()
    check(temps()==expected and state()["draft"]["mode"]=="fan","从送风模式重载，五套温度均保留")
    for m in ("auto","heat","cool","dry","heat"):
        pick(m)
        check(display(expected[m]) and state()["draft"]==dict(old["modeProfiles"][m],power=True,mode=m,tempC=expected[m]),m+" 恢复各自温度及原附加设置")
    check(all(state()[k]==old[k] for k in ("timerPlans","rules","history")) and quiet(),"主界面调温不改已存任务或历史")
    tap("nav-timer")
    p.locator("#timers .entry").first.tap()
    check(number()==27,"原定时设定的 27°C 不被主界面 29°C 覆盖")
    editor("cool")
    check(number()==19 and p.input_value("#timerFan")=="high","定时切换至制冷，使用制冷自身的温度和风速")
    p.select_option("#timerTemp","18")
    editor("fan")
    check(p.is_hidden("#timerTempWrap"),"定时送风不显示调温")
    editor("heat")
    check(number()==27,"定时切回原模式仍为原先 27°C")
    editor("cool")
    check(number()==18,"定时重选制冷保留刚编辑的 18°C")
    tap("save")
    saved=state()["timerPlans"][0]["onTarget"]
    check(saved==dict(old["modeProfiles"]["cool"],power=True,mode="cool",tempC=18) and temps()==expected and quiet(),"保存定时的 18°C 不覆盖遥控制冷 19°C")
    tap("nav-remote","mode-cool","minus")
    check(display(18) and state()["timerPlans"][0]["onTarget"]==saved and state()["rules"]==old["rules"],"遥控页减温不改定时快照或温控规则")
    tap("minus")
    check(display(17) and state()["timerPlans"][0]["onTarget"]==saved,"遥控制冷可继续独立调整")
    # Inject a malformed dormant profile, ensure 0.6 recovery never copies active values.
    data=local()
    data["modeProfiles"]["dry"]["tempC"]=32
    data["modeProfiles"]["auto"]["tempC"]="23"
    data["modeProfiles"]["fan"].pop("tempC")
    replace(data)
    goto()
    check(temps()==dict(expected,cool=17,dry=24,auto=24,fan=24),"单个旧配置温度异常或缺失时安全恢复，其他模式不受影响")
    p.evaluate("localStorage.clear()")
    goto()
    check(set(temps().values())=={24},"全新安装默认为 24°C")
    drag(24,22,19,16)
    check(display(16) and p.is_disabled("#minus"),"温度下限 16°C")
    pick("cool")
    drag(24,26,28,30)
    check(display(30) and p.is_disabled("#plus") and temps()["heat"]==16,"温度上限 30°C，制热仍为独立下限")
    check(not errors and not requests and quiet(),"无脚本错误、外部请求或意外桥接调用")
    b.close()
print(len(checks),"checks passed")
