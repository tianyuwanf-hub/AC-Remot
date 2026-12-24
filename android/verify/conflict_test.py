#!/usr/bin/env python3
"""Independent dated-interval oracle, parity, and loopback persistence checks."""
from copy import deepcopy
from datetime import date, timedelta
import json
from pathlib import Path
import random
import secrets
import subprocess
import sys
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'relay'), str(ROOT / 'controller')]
from plan_windows import conflicting_pairs
from plan_schema import valid_snapshot
from relay import validate_target, Relay, server_for
from board_timer import Scheduler, validate_plan_set, PlanConflict, ZONE
from datetime import datetime

HEAT = dict(power=True, mode='heat', tempC=28, fan='low', verticalPosition='step1',
            verticalSwing=False, sleep=False, display=False)
FAN = dict(HEAT, mode='fan', fan='high')


def plan(n, on=None, off=None, repeat='daily', target=HEAT, enabled=True, **kwargs):
    p = dict(id=str(n), enabled=enabled, repeat=repeat, **kwargs)
    if on:
        p.update(onTime=on, onTarget=deepcopy(target))
    if off:
        p['offTime'] = off
    return p


def snapshot(*items):
    return dict(schemaVersion=1, timeZone='Asia/Shanghai', plans=deepcopy(list(items)))


def with_date(n, on, off, d):
    return plan(n, on, off, repeat='once', date=d)


def weekly(n, on, off, *ds):
    return plan(n, on, off, repeat='weekly', weekdays=list(ds))


O = plan('heat', '00:00', '01:00')
F = plan('fan', '00:00', '01:00', target=FAN)
FRI = weekly('week', '23:30', '07:00', 5)

# These include the assumptions which should *not* be inferred from the model.
EXAMPLES = [
    (O, F, True, 'screenshot, different targets'),
    (O, dict(F, onTarget=HEAT), True, 'same target, full duplication'),
    (O, dict(F, enabled=False), False, 'disabled is inert'),
    (O, plan(2, '00:30', '02:00'), True, 'overlap despite different starts'),
    (O, plan(2, '00:05', '00:59'), True, 'contained interval'),
    (O, plan(2, '23:59', '00:00'), True, 'off/on at midnight'),
    (O, plan(2, '01:00', '02:00'), True, 'on/off at shared endpoint'),
    (O, plan(2, '01:01', '02:00'), False, 'minute after endpoint'),
    (O, plan(2, '00:10'), True, 'standalone on inside'),
    (O, plan(2, off='00:12'), True, 'standalone off inside'),
    (O, plan(2, off='01:00'), True, 'duplicated off at endpoint'),
    (O, plan(2, '23:00'), False, 'single on is not open-ended'),
    (plan(1,'03:00'),plan(2,off='03:00'),True,'opposite impulse'),
    (plan(1,'03:01'),plan(2,off='03:00'),False,'different impulses'),
    (plan(1,'03:00'),plan(2,'03:00'),True,'duplicate on'),
    (plan(1,off='03:00'),plan(2,off='03:00'),True,'duplicate off'),
    (FRI, weekly(2,'06:15','08:00',6), True, 'Saturday tail'),
    (FRI, weekly(2,'06:15','08:00',5), False, 'Friday morning is separate'),
    (FRI, weekly(2,'07:00','08:00',6), True, 'Saturday exact off'),
    (FRI, weekly(2,'07:01','08:00',6), False, 'Saturday following minute'),
    (FRI, weekly(2,'23:30','07:00',3), False, 'same time, disjoint weekdays'),
    (FRI, weekly(2,'23:30','07:00',2,5), True, 'one weekday in common'),
    (weekly(1,'23:59','00:02',7),weekly(2,None,'00:01',1),True,'Sunday to Monday wrap'),
    (FRI,with_date(2,'00:00','00:55','2026-12-19'),True,'once vs prior Friday'),
    (FRI,with_date(2,'00:00','00:55','2026-12-18'),False,'once, other day'),
    (FRI,with_date(2,'23:35','23:36','2099-12-25'),True,'far future Friday'),
    (with_date(1,'23:30','01:00','2028-02-29'),weekly(2,None,'00:15',3),True,'leap day into Wednesday'),
    (with_date(1,'23:30','01:00','2026-12-31'),with_date(2,'00:35','01:25','2027-01-01'),True,'year crossing'),
    (with_date(1,'23:30','01:00','2026-12-31'),with_date(2,'00:35','01:25','2027-01-08'),False,'same weekday, distinct dates'),
    (with_date(1,'00:00','23:59','2027-06-01'),with_date(2,'00:00','23:59','2027-06-02'),False,'consecutive distinct dates'),
    (with_date(1,'23:45','00:30','2099-12-31'),plan(2,'00:01'),True,'last supported date plus one'),
]


def occupied_intervals(p, origin):
    if not p['enabled']:
        return []
    if p['repeat'] == 'once':
        starts = [date.fromisoformat(p['date'])]
    else:
        starts = [origin+timedelta(days=i) for i in range(-1,9)]
        if p['repeat']=='weekly':
            starts = [day for day in starts if day.isoweekday() in p['weekdays']]
    result = []
    for d in starts:
        lo = datetime.fromisoformat(f"{d}T{p.get('onTime') or p['offTime']}")
        hi = datetime.fromisoformat(f"{d}T{p.get('offTime') or p['onTime']}")
        if hi < lo:
            hi += timedelta(days=1)
        result.append((lo,hi))
    return result


def oracle(a,b):
    anchor = date.fromisoformat(a.get('date',b.get('date','2030-01-06')))
    return any(a0 <= b1 and b0 <= a1 for a0,a1 in occupied_intervals(a,anchor)
               for b0,b1 in occupied_intervals(b,anchor))


def js_results(cases,kind):
    script = """const engine=require('./ui/conflicts.js');
        let results=JSON.parse(require('fs').readFileSync(0,'utf8')).map(
          pair=>engine[process.argv[1]](pair).length>0);
        process.stdout.write(JSON.stringify(results));"""
    out = subprocess.run(['node','-e',script,kind],cwd=ROOT,text=True,
                         input=json.dumps(cases),check=True,capture_output=True).stdout
    return json.loads(out)


def random_plan(rng, n):
    def hm():
        x = rng.choice([0,1,59,60,660,720,1379,1438,1439,rng.randrange(1440)])
        return f'{x//60:02d}:{x%60:02d}'
    on,off = hm(),hm()
    kind = rng.choice(['on','off','pair','pair'])
    if kind=='on':
        off = None
    elif kind=='off':
        on = None
    else:
        while on==off:
            off = hm()
    p=plan(n,on,off,enabled=rng.random()>.11)
    repeat=rng.choice(['once','daily','weekly','weekly'])
    p['repeat']=repeat
    if repeat=='once':
        start = date(2031,12,29) if rng.random()<.65 else date(2000,1,1)+timedelta(days=rng.randrange(36000))
        p['date']=str(start+timedelta(days=rng.randrange(7)))
    elif repeat=='weekly':
        p['weekdays']=rng.sample(range(1,8),rng.randrange(1,8))
    return p


class ConflictTest(unittest.TestCase):
    def test_examples_in_all_layers_and_both_orders(self):
        pairs=[]
        for a,b,expected,why in EXAMPLES:
            for x,y in [(a,b),(b,a)]:
                body=snapshot(x,y)
                pairs.append([x,y])
                self.assertEqual(oracle(x,y),expected,why)
                self.assertEqual(bool(conflicting_pairs([x,y])),expected,why)
                self.assertEqual(valid_snapshot(body,validate_target),not expected,why)
                if expected:
                    with self.assertRaises(PlanConflict, msg=why):
                        validate_plan_set(body)
                else:
                    validate_plan_set(body)
        self.assertEqual(js_results(pairs,'plans'),[row[2] for row in EXAMPLES for _ in range(2)])
        print('Named schedule fixtures:',len(EXAMPLES),'in both orders (UI, relay, board, oracle).')

    def test_fuzz_against_independent_dated_intervals(self):
        rng=random.Random(4060315)
        pairs=[[random_plan(rng,1),random_plan(rng,2)] for _ in range(10000)]
        actual=js_results(pairs,'plans')
        expected=[oracle(*pair) for pair in pairs]
        for pair,js,truth in zip(pairs,actual,expected):
            self.assertEqual(js,truth,pair)
            self.assertEqual(bool(conflicting_pairs(pair)),truth,pair)
        self.assertEqual(len(actual),len(expected))
        print(f'10,000 dated interval pairs, seed 4060315, {sum(expected)} clashes. Zero parity failures.')

    def test_temperature_grid(self):
        pairs=[];expected=[]
        for low in [0,1,9,10,15,109,189,209,210,218,219,220,229,230,231,249,250,335,489,490,499,500]:
            for high in range(501):
                for a,b in [('below','above'),('above','below'),('below','below'),('above','above')]:
                    pairs.append([dict(enabled=True,condition=a,threshold=low/10),dict(enabled=True,condition=b,threshold=high/10)])
                    expected.append(a==b or (high-low if a=='below' else low-high)<10)
        for enabled in [False,True]:
            pairs.append([dict(enabled=enabled,condition='above',threshold=22),dict(enabled=False,condition='above',threshold=23)])
            expected.append(False)
        self.assertEqual(js_results(pairs,'rules'),expected)
        print('Temperature comparisons:',len(pairs),'including 0.9 and 1.0 degrees.')

    def test_board_quarantines_legacy_and_recovers(self):
        stored=dict(revision=8,snapshot=snapshot(O,F),manualHold=False,consumedThrough=None)
        commits=[]
        scheduler=Scheduler(commits.append,stored)
        self.assertEqual(scheduler.blocked_pairs,(('heat','fan'),))
        def at(hhmm):
            return datetime.fromisoformat('2026-12-16T'+hhmm).replace(tzinfo=ZONE)
        self.assertIsNone(scheduler.tick(datetime(2026,12,15,23,59,tzinfo=ZONE)))
        self.assertIsNone(scheduler.tick(at('00:00')))
        self.assertIsNone(scheduler.tick(at('00:59')))
        self.assertIsNone(scheduler.tick(at('01:00')))
        self.assertEqual(scheduler.state['snapshot'],stored['snapshot'])
        with self.assertRaises(PlanConflict):
            scheduler.apply(9,snapshot(O,F),at('01:00'))
        self.assertEqual(scheduler.state['revision'],8)
        scheduler.apply(9,snapshot(O,dict(F,enabled=False)),at('01:00'))
        self.assertFalse(scheduler.blocked_pairs)
        self.assertIsNone(scheduler.tick(at('01:00')))
        self.assertEqual(len(scheduler.state['snapshot']['plans']),2)
        with self.assertRaises(PlanConflict):
            scheduler.apply(10,snapshot(O,F),at('01:00'))
        self.assertEqual(scheduler.state['revision'],9)
        self.assertFalse(scheduler.state['snapshot']['plans'][1]['enabled'])

    def test_conflicts_never_replace_or_leave_relay(self):
        app,device=secrets.token_urlsafe(32),secrets.token_urlsafe(32)
        r=Relay(':memory:',{'unit':dict(appToken=app,deviceToken=device)})
        server=server_for(r)
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        def call(method,endpoint,token,value=None):
            request=Request(f'http://127.0.0.1:{server.server_port}/v1/devices/unit/{endpoint}',
                method=method,data=json.dumps(value).encode() if value is not None else None,
                headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
            try:
                with urlopen(request,timeout=3) as res:
                    return res.status,json.load(res)
            except HTTPError as exc:
                with exc: return exc.code,json.load(exc)
        try:
            good=snapshot(O,dict(F,enabled=False))
            self.assertEqual(call('PUT','plans',app,good)[0],202)
            self.assertEqual(call('POST','plan-ack',device,{'revision':1})[0],200)
            for x,y,bad,reason in EXAMPLES:
                if bad:
                    status,reply=call('PUT','plans',app,snapshot(x,y))
                    self.assertEqual((status,reply['errorCode']),(422,'plan_time_conflict'),reason)
            original=call('GET','plan-config',device)[1]
            self.assertEqual(original['snapshot'],good)
            self.assertEqual(original['revision'],1)
            self.assertEqual(original['confirmedRevision'],1)
            with r.lock, r.db:
                r.db.execute("UPDATE plan_config SET snapshot=? WHERE device='unit'",(json.dumps(snapshot(O,F)),))
            for method,endpoint,token,payload in [('GET','plan-config',device,None),('GET','plans',app,None),
                                                   ('POST','plan-ack',device,{'revision':1})]:
                status,reply=call(method,endpoint,token,payload)
                self.assertEqual((status,reply['errorCode']),(409,'stored_plan_requires_repair'))
                self.assertNotIn('snapshot',reply)
            with r.lock:
                self.assertEqual(json.loads(r.db.execute('SELECT snapshot FROM plan_config').fetchone()[0]),snapshot(O,F))
            self.assertEqual(call('PUT','plans',app,good)[1]['revision'],2)
            self.assertEqual(call('GET','plan-config',device)[1]['snapshot'],good)
            self.assertIsNone(call('POST','poll',device,{})[1]['command'])
        finally:
            server.shutdown();server.server_close();worker.join();r.db.close()


if __name__=='__main__':
    unittest.main(verbosity=2)
