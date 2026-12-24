#!/usr/bin/env node
// Independent validator oracle, tests the exported rule checker actually bundled by the app.
const assert = require('node:assert/strict');
const rules = require('../../ui/conflicts.js').rules;
const rule = (condition, threshold, mode, tempC, id='r') => ({
  id, condition, threshold, enabled:true,
  target:{power:mode!=='off', mode:mode==='off'?'cool':mode, tempC, fan:'auto'}
});
const check = (input, valid, why) => assert.equal(rules(input).length===0, valid, why);
check([rule('above',23,'cool',26)],false,'26°C is not cooling for every accepted trigger value above 23°C');
check([rule('above',27,'cool',26)],true,'cooling from above 27°C to 26°C is valid');
check([rule('below',22,'heat',21)],false,'heating target would be colder than many triggered samples');
check([rule('below',22,'heat',23)],true,'a lone heat target above threshold is valid');
check([rule('above',23,'heat',26)],false,'do not auto heat the high-temperature side');
check([rule('below',22,'cool',21)],false,'do not auto cool the low-temperature side');
check([rule('below',22,'heat',26),rule('above',23,'cool',26)],false,'exact screenshot settings must be rejected');
check([rule('below',22,'heat',26),rule('above',23,'cool',22)],false,'valid individual actions can still oppose each other on trajectory');
check([rule('below',22,'heat',23),rule('above',26,'cool',25)],true,'valid heating/cooling band');
check([rule('below',22,'heat',23),rule('above',22,'cool',24)],false,'tight opposing conditions conflict');
check([rule('below',22,'heat',24),rule('above',23,'off',26)],false,'high shutoff interrupts heating');
check([rule('below',22,'off',26),rule('above',24,'cool',21)],false,'low shutoff interrupts cooling');
check([{...rule('above',23,'cool',26),enabled:false},rule('below',22,'heat',23)],true,'ignore a disabled rule');
check([rule('above',28,'off',26)],true,'a standalone shutoff is valid');
const H=rule('below',22,'heat',23,'heat'), C=rule('above',26,'cool',25,'cool');
assert.equal(require('../../ui/conflicts.js').canDrive(H,23),false);
assert.equal(require('../../ui/conflicts.js').canDrive(H,22.9),true);
assert.equal(require('../../ui/conflicts.js').canDrive(C,25),false);
assert.equal(require('../../ui/conflicts.js').canDrive(C,25.1),true);
assert.equal(require('../../ui/conflicts.js').canDrive(C,24),false);
assert.equal(require('../../ui/conflicts.js').canDrive(C,29),true);
assert.equal(require('../../ui/conflicts.js').matches(C,24,null),false);
let samples=0, accepted=0, unsafe=0;
for(let h=200;h<=240;h+=3) for(let c=210;c<=270;c+=5)
for(let x=19;x<=27;x++) for(let y=19;y<=27;y++) {
 const r=[rule('below',h/10,'heat',x,'heat'), rule('above',c/10,'cool',y,'cool')];
 samples++;
 const allow=rules(r).length===0;
 if(allow){
  accepted++;
  if(x*10<h || y*10>c || x*10>c-5 || y*10<h+5 || x>y || c-h<10)unsafe++;
 }
 assert.equal(allow,rules(r.slice().reverse()).length===0,'order-independent acceptance');
}
assert.ok(accepted>0);
assert.equal(unsafe,0,'no accepted band may have a heating or cooling trajectory ending beyond the opposite threshold guard');
console.log(`PASS: 14 named validation cases plus 7 dispatch/boundary checks, ${samples} threshold/setpoint combinations, ${accepted} accepted, zero unsafe accepted or order disagreement.`);
