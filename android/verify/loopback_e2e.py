"""Browser UI → mock Android bridge → actual loopback relay → simulated controller."""
import json, secrets, sys, threading, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent.parent/'relay'))
import relay
app, device = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
r=relay.Relay(':memory:',{'r6-test':{'appToken':app,'deviceToken':device}})
server=relay.server_for(r)
thread=threading.Thread(target=server.serve_forever,daemon=True)
thread.start()
base='http://127.0.0.1:'+str(server.server_port)+'/v1/devices/r6-test/'
def http(path,token,body=None):
    req=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=2) as f:
        return f.status,json.load(f)
def main():
    with sync_playwright() as play:
        b=play.chromium.launch(executable_path=sys.argv[1],args=['--no-sandbox'])
        page=b.new_page(viewport={'width':390,'height':844})
        pageerrors=[]; page.on('pageerror',lambda err:pageerrors.append(str(err)))
        submitted=[]
        def submit(raw):
            body=json.loads(raw); submitted.append(body)
            status,res=http('commands',app,body)
            assert status==202
            return res
        page.expose_function('testSubmit',submit)
        page.add_init_script("""window.R6Relay={
          configure:()=>window.R6.setRelayReady(true),
          submit:s=>window.testSubmit(s).then(r=>window.R6.onRelayStatus(r)),
          status:id=>{window.lastQuery=id}
        };""")
        file=Path(__file__).parent.parent/'app/src/main/assets/index.html'
        page.goto(file.resolve().as_uri())
        page.locator('#relayConfig').click()
        page.locator('#mode-heat').click()
        page.locator('#plus').click()
        page.locator('#fan-medium').click()
        assert not submitted
        page.locator('#send').click()
        page.wait_for_function("R6.getState().relayJob?.status === 'queued'")
        assert len(submitted)==1
        assert submitted[0]['target']['mode']=='heat' and submitted[0]['target']['fan']=='medium'
        assert page.locator('#send').is_disabled()
        command=http('poll',device,{})[1]['command']
        cid=command['id']
        assert cid==submitted[0]['id']
        assert http('poll',device,{})[1]['command'] is None
        status,res=http('commands/'+cid,app)
        assert status==200 and res['status']=='dispatched'
        page.evaluate('r=>R6.onRelayStatus(r)',res)
        status,res=http('ack',device,{'id':cid,'attemptToken':command['attemptToken'],'status':'emitted'})
        assert status==200
        res=http('commands/'+cid,app)[1]
        page.evaluate('r=>R6.onRelayStatus(r)',res)
        assert page.evaluate("R6.getState().relayJob.status")=='emitted'
        assert '空调' in page.locator('#last').inner_text()
        assert len(submitted)==1 and not pageerrors
        b.close()
        print('PASS: settings stay local before confirmation; one real relay submit; one device claim; no re-delivery; dispatched and simulated emitted visible; no page errors')
try:
    main()
finally:
    server.shutdown();server.server_close();r.db.close()
