#!/usr/bin/env node
// Usage: node drive-boundaries.js path/to/ui/conflicts.js
const assert=require('node:assert/strict'), path=require('node:path');
const {canDrive,matches,rules}=require(path.resolve(process.argv[2]||'ui/conflicts.js'));
const make=(mode,t,thr=t)=>({enabled:true,id:mode,condition:mode==='heat'?'below':'above',
  threshold:thr,target:{power:true,mode,tempC:t,fan:'auto'}});
let checks=0;
function check(x,y){assert.equal(x,y);checks++}
for(const t of Array.from({length:15},(_,i)=>i+16)) {
  for(const mode of ['heat','cool']){
    const r=make(mode,t), dir=mode==='heat'?-1:1;
    for(let tick=0;tick<=500;tick++) {
      const T=tick/10;
      check(canDrive(r,T),dir*(tick-10*t)>=1);
      check(matches(r,T,null),dir*(tick-10*t)>0);
      check(matches(r,T,r.id),dir*(tick-10*t)>-5);
    }
    check(canDrive(r,NaN),false);check(canDrive(r,Infinity),false);
    check(canDrive({...r,enabled:false},t+dir),false);
    check(canDrive({...r,condition:mode==='heat'?'above':'below'},t+dir),false);
    check(canDrive(make(mode,t,t-dir*.1),t+dir),false);
    check(canDrive({...r,target:{...r.target,power:false}},t),true);
  }
}
for(const [l,h,x,y,ok] of [[22,23,22,23,true],[22,23,26,26,false],
    [22,25,23,24,true],[22,25,24,23,false],[22,25,23,23,true],
    [21.6,25,23,22,false],[21.5,25,22,22,true],[22,24.4,24,24,false],
    [22,24.5,24,24,true]]) {
  const a=make('heat',x,l),b=make('cool',y,h);
  check(!rules([a,b]).length,ok);check(!rules([b,a]).length,ok);
}
console.log('PASS:',checks,'deterministic predicate checks; all 16–30 °C setpoints, 0–50 °C tenths, latch, disabled, direction, OFF and trajectory boundaries.');

