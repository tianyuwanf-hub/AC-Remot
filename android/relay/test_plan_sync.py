import json
from copy import deepcopy
import threading
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from relay import Relay, server_for

APP='a'*40
BOARD='b'*40
OTHER='c'*40
SNAP={"schemaVersion":1,"timeZone":"Asia/Shanghai","plans":[{
    "id":"plan_1","enabled":True,"repeat":"weekly","weekdays":[1,5],
    "onTime":"22:00","offTime":"01:00",
    "onTarget":{"power":True,"mode":"cool","tempC":25,"fan":"low"}
}]}

class PlanSync(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.relay=Relay(':memory:',{'r6':{'appToken':APP,'deviceToken':BOARD},'other':{'appToken':OTHER,'deviceToken':'d'*40}})
        cls.server=server_for(cls.relay)
        cls.worker=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.worker.join();cls.relay.db.close()

    def call(self, method,path,token,body=None,device='r6'):
        req=Request(f'http://127.0.0.1:{self.server.server_port}/v1/devices/{device}/{path}',method=method,
                    data=None if body is None else json.dumps(body).encode(),
                    headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
        try:
            with urlopen(req,timeout=2) as f:return f.status,json.load(f)
        except HTTPError as e:
            with e: return e.code,json.load(e)

    def test_scoping(self):
        for path, method, token, body in [
            ('plans','GET',BOARD,None),('plans','PUT',BOARD,SNAP),
            ('plan-config','GET',APP,None),('plan-ack','POST',APP,{'revision':1}),
            ('plans','GET',OTHER,None),
        ]:
            self.assertEqual(self.call(method,path,token,body)[0],401)
        self.assertEqual(self.call('GET','plan-config',BOARD,device='other')[0],401)

    def test_validation(self):
        for mutation in (
            {'onTime':'02:05','offTime':'02:05'}, {'onTime': '24:00'}, {'weekdays':[1,1]},
            {'weekdays':[0]}, {'onTarget':{}}, {'onTarget':{'power':False,'mode':'auto','tempC':26,'fan':'auto'}},
            {'repeat':'once','date':'2027-02-29'}, {'repeat':'daily'}, {'id':10}, {'leftRight':True},
        ):
            value=deepcopy(SNAP); value['plans'][0].update(mutation)
            self.assertEqual(self.call('PUT','plans',APP,value)[0],422,mutation)

    def test_round_trip(self):
        status,saved=self.call('PUT','plans',APP,SNAP)
        self.assertEqual(status,202)
        self.assertNotEqual(saved['confirmedRevision'],saved['revision'])
        _,got=self.call('GET','plan-config',BOARD)
        self.assertEqual(got['snapshot'],SNAP)
        self.assertEqual(got['revision'],saved['revision'])
        self.assertEqual(self.call('GET','poll',BOARD)[0],405)
        self.assertIsNone(self.call('POST','poll',BOARD,{})[1]['command'])
        status, ack=self.call('POST','plan-ack',BOARD,{'revision':got['revision']})
        self.assertEqual(status,200)
        self.assertEqual(ack['confirmedRevision'],saved['revision'])
        self.assertEqual(self.call('PUT','plans',APP,SNAP)[1]['revision'],saved['revision'])
        empty={**SNAP,"plans":[]}
        _,changed=self.call('PUT','plans',APP,empty)
        self.assertEqual(changed['revision'],saved['revision']+1)
        self.assertEqual(self.call('POST','plan-ack',BOARD,{'revision':saved['revision']})[0],409)
        self.assertEqual(self.call('GET','plan-config',BOARD)[1]['snapshot']['plans'],[])

if __name__ == '__main__': unittest.main()
