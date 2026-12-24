"""Browser UI -> simulated Android bridge -> real relay -> simulated device plan save."""
import json, secrets, sys, threading, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root/'relay'))
import relay
sys.path.insert(0,str(root/'controller'))
from board_timer import Scheduler

app, board=secrets.token_urlsafe(32),secrets.token_urlsafe(32)
server=relay.Relay(':memory:',{'r6-test':{'appToken':app,'deviceToken':board}})
srv=relay.server_for(server);threading.Thread(target=srv.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(srv.server_port)+'/v1/devices/r6-test/'

def call(method,path,token,payload=None):
    req=urllib.request.Request(url+path,method=method,data=None if payload is None else json.dumps(payload).encode(),
      headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=2) as f:return json.load(f)

submitted=[]
def save(text):
    value=json.loads(text)
    submitted.append(value)
    return call('PUT','plans',app,value)

try:
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=sys.argv[1],args=['--no-sandbox'])
        context=b.new_context(viewport={'width':390,'height':820},timezone_id='Asia/Shanghai')
        page=context.new_page()
        page.expose_function('writeSnapshot',save)
        page.add_init_script("""window.R6Relay={
          configure:()=>{window.R6Timer.setSyncAvailable(true);window.R6.setRelayReady(true)},
          submit:()=>{throw Error('timer must not send immediate IR')},
          syncPlans:text=>{
            const snapshot=JSON.parse(text);window.R6Timer.setSyncStatus('syncing',snapshot);
            window.writeSnapshot(text).then(res=>{window.testRevision=res.revision;R6Timer.setSyncStatus('saved',snapshot)});
          }
        };""")
        page.goto((root/'app/src/main/assets/index.html').as_uri())
        page.locator('#relayConfig').click()
        page.locator('#nav-timer').click()
        page.locator('#addTimer').click()
        page.locator('#onTime').fill('23:50')
        page.locator('#offTime').fill('06:55')
        page.locator('#save').click()
        assert not submitted
        page.locator('#timerSync').click()
        page.wait_for_function("window.testRevision === 1")
        page.wait_for_function("R6Timer.preview().syncStatus==='saved'")
        assert len(submitted)==1
        body=call('GET','plan-config',board)
        assert body['snapshot']==submitted[0] and body['confirmedRevision']==0
        assert body['snapshot']['plans'][0]['onTime']=='23:50'
        assert body['snapshot']['plans'][0]['offTime']=='06:55'
        assert call('POST','poll',board,{})['command'] is None
        persisted=[]
        simulated=Scheduler(persisted.append)
        assert simulated.apply(body['revision'],body['snapshot'])
        assert persisted[-1]['snapshot']==submitted[0]
        saved=call('POST','plan-ack',board,{'revision':body['revision']})
        assert saved['confirmedRevision']==1
        status=call('GET','plans',app)
        assert status['confirmedRevision']==status['revision']==1
        page.evaluate("(snapshot)=>R6Timer.setSyncStatus('confirmed',snapshot)",submitted[0])
        assert '控制板已保存' in page.locator('#timerSyncStatus').inner_text()
        context.close(); b.close()
    print('PASS: a paired plan stays local until sync; revision sent then explicitly acknowledged by simulated controller; no immediate IR command enqueued')
finally:
    srv.shutdown();srv.server_close();server.db.close()
