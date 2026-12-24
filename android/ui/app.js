(function(){
'use strict';
const $=id=>document.getElementById(id);
const paths={
 verticalPosition:'M3 5h18v5H3zM6 13h12M12 15v6m-3-3 3 3 3-3',
 verticalSwing:'M4 4h16v5H4zM6 12q6 4 12 0M6 16q6 6 12 0M17 20h2v-3',
 sleep:'M20 14A8.7 8.7 0 0 1 10 3a9 9 0 1 0 10 11M15 3h4l-4 5h4',
 display:'M4 5h16q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V7q0-2 2-2M8 21h8M6 13h2m3 0h2m3 0h2',
 auxHeat:'M6 21c-5-7 5-7 0-17M12 21c-5-7 5-7 0-17M18 21c-5-7 5-7 0-17',
 alert:'M10.3 4a2 2 0 0 1 3.4 0l8.1 14a2 2 0 0 1-1.7 3H3.9a2 2 0 0 1-1.7-3ZM12 9v5m0 3v.3',
 right:'M9 5l7 7-7 7',
 check:'M4 12l5 5L20 6',
 sync:'M3 11a9 9 0 0 1 16-5l2 3m0-5v5h-5M21 13a9 9 0 0 1-16 5l-2-3m0 5v-5h5',
 link:'M10 13a5 5 0 0 0 7.5.5L21 10a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7.5-.5L3 14a5 5 0 0 0 7 7l2-2',
 thermo:'M9 14V5a3 3 0 0 1 6 0v9a5 5 0 1 1-6 0M12 9v8m0 1v-1m6-11h3m-3 4h2',
 speed:'M3 16v2m6-7v7m6-11v11m6-15v15',
 power:'M12 2v10M6.5 5.5a9 9 0 1 0 11 0',
 edit:'M4 15 16 3a2 2 0 0 1 3 0l2 2a2 2 0 0 1 0 3L9 20l-6 1zM14 5l5 5',
 cool:'M12 2v20M9 4l3 3 3-3M9 20l3-3 3 3M3.34 7l17.32 10M3.6 10.5l4.1-1.1-1.1-4.1M17.4 18.7l-1.1-4.1 4.1-1.1M3.34 17l17.32-10M3.6 13.5l4.1 1.1-1.1 4.1M17.4 5.3l-1.1 4.1 4.1 1.1',
 heat:'M17 12a5 5 0 1 0-10 0 5 5 0 1 0 10 0M2 12h2m16 0h2M12 2v2m0 16v2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5',
 fan:'M2 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 0-3-3M5 16h9a3 3 0 1 1-3 3',
 dry:'M12 2C9 7 5 10 5 14a7 7 0 0 0 14 0c0-4-4-7-7-12zM9 14a3 3 0 0 0 3 3',
 auto:'M3 11a9 9 0 0 1 16-5l2 3m0-5v5h-5M21 13a9 9 0 0 1-16 5l-2-3m0 5v-5h5M9 15l3-7 3 7m-5-2h4',
 history:'M3 4v6h6M3 10a9 9 0 1 1 1 7M12 7v5l3 2',
 remote:'M8 6q4-3 8 0M5 3q7-5 14 0M8 11q0-2 2-2h4q2 0 2 2v9q0 2-2 2h-4q-2 0-2-2zM12 13v1m0 3v1',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 6v6l4 2',
 tune:'M3 7h4m5 0h9M3 17h10m5 0h3M12 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
 minus:'M4 12h16',plus:'M4 12h16M12 4v16',close:'M5 5l14 14M19 5 5 19',
 send:'M4 5l17 7-17 7 2-7-2-7zM6 12h8'
};
const icon=k=>'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[k]+'"/></svg>';
document.querySelectorAll('[data-icon]').forEach(e=>e.innerHTML=icon(e.dataset.icon));
const modes={heat:'制热',auto:'自动',fan:'送风',dry:'除湿',cool:'制冷'}, fans={auto:'自动',low:'低',medium:'中',high:'高'}, days='一二三四五六日', key='r6.demo.v1';
const copy=obj=>JSON.parse(JSON.stringify(obj)), pad=n=>String(n).padStart(2,'0'), hm=d=>pad(d.getHours())+':'+pad(d.getMinutes()), dateStr=d=>d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate());
const extraFields={
 verticalPosition:{title:'风向',choices:[['','不修改'],['auto','自动落位'],['step1','第 1 档'],['step2','第 2 档'],['step3','第 3 档'],['step4','第 4 档'],['step5','第 5 档']]},
 verticalSwing:{title:'扫风',choices:[['','不修改'],[true,'上下扫风'],[false,'停止扫风']]},
 sleep:{title:'睡眠',choices:[['','不修改'],[true,'开启睡眠'],[false,'关闭睡眠']]},
 display:{title:'屏显',choices:[['','不修改'],[true,'点亮显示'],[false,'关闭显示']]},
 auxHeat:{title:'辅热',choices:[['','不修改'],[true,'开启辅热'],[false,'关闭辅热']]}
};
const init={draft:{power:true,mode:'heat',tempC:24,fan:'auto'},lastEmitted:null,manualHold:false,automationEnabled:false,schedules:[],timerPlans:null,timerHighWater:null,rules:[],history:[],lastRuleAt:0,latched:null,lastMinute:'',seq:0,relayChosen:false,relayJob:null};
let relayReady=false,relayTimeout,relayQueryUntil=0;
const relayLabels={submitting:'正在请求服务器…',queued:'服务器已受理，等待 R6',dispatched:'命令已交给 R6，等待发射记录',emitted:'R6 已发射红外，空调无反馈',failed:'发送失败，未确认空调状态',unknown:'结果未知，请先查询；未自动重发',expired:'命令已过期，未确认空调状态'};
const relayPending=['submitting','queued','dispatched'];
const relayReasons={http_401:'凭据无效，请重新设置',http_403:'没有设备控制权限',http_409:'命令冲突',http_422:'控制参数不被支持',ir_profile_unconfigured:'R6 尚未配置该空调的红外码'};
let s=copy(init), page='remote', toastTimer, lockedUntil=0, origin;
function targetOK(d){return d && Object.keys(extraFields).every(k=>d[k]===undefined||extraFields[k].choices.some(([v])=>v!==''&&v===d[k])) && typeof d.power==='boolean' && Object.keys(modes).includes(d.mode) && Object.keys(fans).includes(d.fan) && Number.isInteger(d.tempC) && d.tempC>=16 && d.tempC<=30}
function valid(q){
 return q&&targetOK(q.draft)&&(!q.lastEmitted||targetOK(q.lastEmitted))&&Array.isArray(q.history)&&q.history.every(h=>targetOK(h.target)&&typeof h.at==='number'&&['manual','timer','rule'].includes(h.source))&&Array.isArray(q.schedules)&&Array.isArray(q.rules)&&
 q.schedules.every(t=>targetOK(t.target)&&/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(t.time)&&Array.isArray(t.days)&&t.days.every(d=>Number.isInteger(d)&&d>=1&&d<=7)&&(!t.date||/^\d{4}-\d{2}-\d{2}$/.test(t.date)))&&q.rules.every(r=>targetOK(r.target)&&Number.isFinite(r.threshold)&&['above','below'].includes(r.condition));
}
let loadedState=false;
try{const stored=JSON.parse(localStorage.getItem(key));if(valid(stored)){s=Object.assign(s,stored);loadedState=true}}catch(e){$('storage').hidden=false}
if(!s.relayJob||!/^[-a-f0-9]{36}$/i.test(s.relayJob.id)||!own(relayLabels,s.relayJob.status)||!targetOK(s.relayJob.target))s.relayJob=null;
if(s.relayJob&&relayPending.includes(s.relayJob.status))s.relayJob.status='unknown';
function own(obj,k){return Object.prototype.hasOwnProperty.call(obj,k)}
// Manual controls only. Missing options mean "do not modify", not false.
// Whitelist each saved profile independently; never forward the profile map.
function modeProfile(mode,raw,defaultTemp=init.draft.tempC){
 // All targets need tempC on the wire; fan-only keeps it inert.
 const p={tempC:defaultTemp,fan:'auto'};
 if(!raw||typeof raw!=='object'||Array.isArray(raw))return p;
 if(Number.isInteger(raw.tempC)&&raw.tempC>=16&&raw.tempC<=30)p.tempC=raw.tempC;
 if(typeof raw.fan==='string'&&own(fans,raw.fan))p.fan=raw.fan;
 Object.entries(extraFields).forEach(([k,meta])=>{
  if(!own(raw,k)||(k==='auxHeat'&&mode!=='heat'))return;
  if(meta.choices.some(([v])=>v!==''&&v===raw[k]))p[k]=raw[k]
 });
 if(p.verticalSwing===true)delete p.verticalPosition;
 return p
}
function draftForMode(mode){
 // Power is shared. Temperature, fan and optional settings are mode-local.
 return Object.assign({power:s.draft.power,mode},s.modeProfiles[mode])
}
function loadModeProfiles(){
 const saved=s.modeProfiles,profiles={};
 // v0.4/0.5 had one shared temperature. Copy it once, not on every switch.
 // A damaged individual v0.6 profile falls back to 24, not an unrelated mode.
 const hasTemps=saved&&Object.keys(modes).some(m=>saved[m]&&own(saved[m],'tempC'));
 const seedTemp=hasTemps?init.draft.tempC:s.draft.tempC;
 // v0.4 also shared fan and extras; only its active mode can inherit them.
 Object.keys(modes).forEach(mode=>{
  const raw=mode===s.draft.mode?s.draft:saved&&saved[mode];
  profiles[mode]=modeProfile(mode,raw,seedTemp)
 });
 s.modeProfiles=profiles;
 const draft=draftForMode(s.draft.mode);
 const changed=JSON.stringify(saved)!==JSON.stringify(profiles)||JSON.stringify(s.draft)!==JSON.stringify(draft);
 s.draft=draft;
 if(loadedState&&changed)persist()
}
function persist(){
 s.modeProfiles[s.draft.mode]=modeProfile(s.draft.mode,s.draft);
 try{localStorage.setItem(key,JSON.stringify(s))}catch(e){$('storage').hidden=false}
}
loadModeProfiles();
function toast(text){clearTimeout(toastTimer);$('toast').textContent=text;$('toast').hidden=false;toastTimer=setTimeout(()=>$('toast').hidden=true,2400)}
function baseDesc(d){return !d.power?'关机':modes[d.mode]+(d.mode==='fan'?'':' '+d.tempC+'°C')+' · '+fans[d.fan]+'风'}
function currentExtra(d,k){const match=extraFields[k].choices.find(c=>c[0]===d[k]);return match?match[1]:'不修改'}
function desc(d){return baseDesc(d)+(d.power?Object.keys(extraFields).filter(k=>own(d,k)).map(k=>' · '+currentExtra(d,k)).join(''):'')}
function targetFor(d,power=d.power){
 const t={power,mode:d.mode,tempC:d.tempC,fan:d.fan};
 if(power)Object.keys(extraFields).forEach(k=>{if(own(d,k)&&(k!=='auxHeat'||d.mode==='heat'))t[k]=d[k]});
 return t
}
Object.keys(extraFields).forEach(k=>{
 const b=document.createElement('button');b.id=k;b.className='extra';b.onclick=()=>editExtra(k);$('additional').appendChild(b)
});
function renderExtra(){
 const d=s.draft;
 Object.entries(extraFields).forEach(([k,meta])=>{
 const b=$(k),v=currentExtra(d,k);b.disabled=!d.power||(k==='auxHeat'&&d.mode!=='heat');b.setAttribute('aria-pressed',String(own(d,k)));
 const unavailable=k==='auxHeat'&&d.mode!=='heat';
 const short=unavailable?'制热可选':!own(d,k)?'':k==='verticalPosition'?v:
  k==='verticalSwing'?(d[k]?'上下':'停止'):d[k]?'开启':'关闭';
 b.setAttribute('aria-label',meta.title+'，'+(unavailable?'制热可选':v));
 b.innerHTML=icon(k)+meta.title+(short?'<span>'+short+'</span>':'')
 })
}
function editExtra(k){
 const d=s.draft,meta=extraFields[k],values=meta.choices;
 const explanation=k==='verticalPosition'?'仅调整上下方向。档位是预设选项，需由具体空调型号验证。选定档位后，草稿会停止上下扫风。':k==='verticalSwing'?'这里只设置上下扫风。开启后会移除草稿中的固定档位。':'这里只记录希望执行的动作。型号和红外码仍需验证，不能据此判断空调实际状态。';
 openSheet(meta.title+'设置','<p class="help">'+explanation+'</p><div class="controlChoices">'+values.map(([v,label],i)=>'<button id="extra-'+i+'" aria-pressed="'+(v===d[k]||(v===''&&!own(d,k)))+'">'+label+'</button>').join('')+'</div>');
 values.forEach(([v],i)=>$('extra-'+i).onclick=()=>{
 if(v==='')delete d[k];else d[k]=v;
 if(k==='verticalSwing'&&v===true)delete d.verticalPosition;
 if(k==='verticalPosition'&&v!=='')d.verticalSwing=false;
 lockedUntil=0;persist();closeSheet();render();
 })
}
function options(id,values,type,withIcon){
 Object.keys(values).forEach(k=>{const b=document.createElement('button');b.id=type+'-'+k;b.className=withIcon?'option':'';b.innerHTML=(withIcon?icon(k):'')+values[k];b.onclick=()=>change(type,k);$(id).appendChild(b)})
}
options('modes',modes,'mode',true);options('fans',fans,'fan',false);
const xy=(i,r)=>{const a=(150+i*240/14)*Math.PI/180;return [(150+r*Math.cos(a)).toFixed(2),(125.5+r*Math.sin(a)).toFixed(2)]};
for(let i=0;i<=14;i++){const a=xy(i,107),b=xy(i,i%2===0?99:103);$('ticks').innerHTML+='<line x1="'+a[0]+'" y1="'+a[1]+'" x2="'+b[0]+'" y2="'+b[1]+'"/>'}
const dial=$('dial'), dialSvg=dial.querySelector('svg');
let grab=null;
const norm=deg=>(deg+360)%360;
function dialAngle(e){
 const rect=dialSvg.getBoundingClientRect();
 if(!rect.width||!rect.height)return null;
 const x=(e.clientX-rect.left)*300/rect.width-150;
 const y=(e.clientY-rect.top)*204/rect.height-130.5;
 if(x*x+y*y<92*92)return null;
 return norm(Math.atan2(y,x)*180/Math.PI-150);
}
function applyAngle(a){setDialValue(16+Math.round(Math.min(240,Math.max(0,a))*14/240))}
function setDialValue(n){const v=Math.min(30,Math.max(16,n));if(s.draft.power&&s.draft.mode!=='fan'&&s.draft.tempC!==v)change('tempC',v)}
dial.addEventListener('pointerdown',e=>{
 if(!s.draft.power||s.draft.mode==='fan'||grab||e.button!==0||e.isPrimary===false)return;
 const a=dialAngle(e);
 if(a===null||(a>255&&a<345))return; // The gap below the scale is not a temperature.
 e.preventDefault();pointerInput();dial.focus({preventScroll:true});
 grab={id:e.pointerId,raw:a,angle:a>=300?a-360:a};dial.dataset.drag='true';
 try{dial.setPointerCapture(e.pointerId)}catch(ignore){}
 applyAngle(grab.angle);
});
dial.addEventListener('pointermove',e=>{
 if(!grab||e.pointerId!==grab.id)return;
 const a=dialAngle(e);if(a===null)return;
 grab.angle+=norm(a-grab.raw+180)-180;grab.raw=a;
 // Bound accumulated movement to one dead zone, so an over-drag never wraps.
 grab.angle=Math.min(360,Math.max(-120,grab.angle));
 applyAngle(grab.angle);
});
function releaseDial(e){if(grab&&e.pointerId===grab.id){grab=null;delete dial.dataset.drag}}
['pointerup','pointercancel','lostpointercapture'].forEach(ev=>dial.addEventListener(ev,releaseDial));
dial.addEventListener('keydown',e=>{
 if(!s.draft.power||s.draft.mode==='fan')return;
 const n=s.draft.tempC;
 const values={ArrowLeft:n-1,ArrowDown:n-1,ArrowRight:n+1,ArrowUp:n+1,Home:16,End:30,PageDown:n-3,PageUp:n+3};
 if(own(values,e.key)){e.preventDefault();setDialValue(values[e.key])}
});
// The centre and the slider never forward gestures to one another. Retain native
// keyboard/assistive clicks; ignore pointer clicks after a swipe or a second touch.
const powerButton=$('power'), hero=$('hero');
let powerPress=null, suppressPowerClick=false, previousFace=null;
powerButton.addEventListener('pointerdown',e=>{
 if(e.isPrimary===false||e.button!==0||grab){suppressPowerClick=true;return}
 suppressPowerClick=false;
 powerPress={id:e.pointerId,x:e.clientX,y:e.clientY}
});
function checkPowerMovement(e){
 if(!powerPress||e.pointerId!==powerPress.id)return;
 if(e.type==='pointercancel'||Math.hypot(e.clientX-powerPress.x,e.clientY-powerPress.y)>10)suppressPowerClick=true;
 if(e.type!=='pointermove')powerPress=null
}
['pointermove','pointerup','pointercancel'].forEach(name=>document.addEventListener(name,checkPowerMovement,{capture:true,passive:true}));
powerButton.onclick=e=>{
 if(grab||(e.detail&&suppressPowerClick))return;
 change('power',!s.draft.power)
};

hero.addEventListener('animationend',e=>{
 if(e.animationName==='rimLight'||e.animationName==='standbyFace')delete hero.dataset.motion
});
// Landscape preview reads the chosen settings only; never the bridge, history or a sensor.
function renderScene(d){
 const scene=$('scene'), flags=scene.dataset, mode=d.mode;
 const adjustable=d.power&&mode!=='fan', heat=adjustable?(d.tempC-16)/14:.5;
 const speed=d.power?d.fan:'off';
 if(flags.landscape!==mode){
  scene.querySelectorAll('.sceneView').forEach(view=>view.classList.toggle('current',view.classList.contains('view-'+mode)));
  flags.landscape=mode
 }
 flags.scene=d.power?mode:'off';flags.speed=speed;flags.temp=adjustable?String(d.tempC):'none';
 flags.sleep=String(d.power&&d.sleep===true);flags.swing=String(d.power&&d.verticalSwing===true);
 flags.display=!d.power?'false':typeof d.display==='boolean'?String(d.display):'unset';
 const face=flags.display==='true'?(adjustable?d.tempC+'°':'风'):flags.display==='unset'?'···':'';
 if($('sceneDigits').textContent!==face)$('sceneDigits').textContent=face;
 const set=(name,value)=>scene.style.setProperty('--'+name,String(value));
 set('warm',Math.max(0,heat-.5)*(mode==='heat' ? .6 : .38));set('cold',Math.max(0,.5-heat)*(mode==='heat' ? .35 : .56));set('rise',(15-30*heat)+'px');
 set('snow',1-heat*.91);set('bead',1-heat*.5);
 set('flux',.24+.54*(mode==='cool'?1-heat:heat));
 set('aim',({step1:.55,step2:.72,step3:.9,step4:1.06,step5:1.24})[d.verticalPosition]||1);
 set('windOpacity',({low:.58,auto:.78,medium:.88,high:1,off:0})[speed])
}
function renderInstrument(d,off,noTemp){
 const face=off?'off':d.mode, speed=fans[d.fan]+'风';
 if(page!=='remote')delete hero.dataset.motion;
 else if(previousFace!==null&&face!==previousFace){
  // Restart on a rapid second mode change, never on a fan, timer or relay update.
  delete hero.dataset.motion;
  void hero.offsetWidth;
  hero.dataset.motion=off?'sleep':previousFace==='off'?'wake':'mode'
 }
 if(face!==previousFace)$('modeRead').innerHTML=off?'':icon(d.mode)+modes[d.mode];
 previousFace=face;
 powerButton.setAttribute('aria-pressed',String(d.power));
 powerButton.setAttribute('aria-label',off?'电源，关机草稿，点按切换为开机':('电源，'+modes[d.mode]+'，'+(noTemp?speed:d.tempC+' 摄氏度')+'，点按切换为关机'));
 $('temp').textContent=off?'':noTemp?speed:d.tempC;
 dial.classList.toggle('noDegree',noTemp);$('degree').hidden=noTemp;
 $('limits').textContent=off?'当前设置 · 关机':noTemp?'送风不调温':'外圈调温 · 16–30°C';
 // SVG units. Both the thumb and the coloured arc start at the lower-left.
 const fraction=noTemp?0:(d.tempC-16)/14;
 $('progress').setAttribute('stroke-dasharray',(123*4*Math.PI/3*fraction)+' 600');
 $('knob').style.transform='rotate('+(240*fraction)+'deg)'
}

function render(){
 const d=s.draft,off=!d.power, noTemp=off||d.mode==='fan';
 document.body.dataset.mode=page==='remote'?(off?'off':d.mode):page;document.body.dataset.page=page;$('hero').dataset.off=off;document.body.dataset.fan=d.fan;
 renderInstrument(d,off,noTemp);
 renderScene(d);
 dial.tabIndex=noTemp?-1:0;dial.setAttribute('aria-disabled',String(noTemp));dial.setAttribute('aria-valuenow',String(d.tempC));dial.setAttribute('aria-valuetext',noTemp?(off?'关机草稿，不能调温':'送风不调温'):d.tempC+' 摄氏度');
 $('minus').disabled=noTemp||d.tempC<=16;$('plus').disabled=noTemp||d.tempC>=30;
 ['mode','fan'].forEach(k=>Object.keys(k==='mode'?modes:fans).forEach(v=>{const b=$(k+'-'+v);b.setAttribute('aria-pressed',d[k]===v);b.disabled=off}));
 renderExtra();renderRelay();
 drawWarnings();$('hold').hidden=!s.manualHold;$('automation').setAttribute('aria-checked',s.automationEnabled);
 
 if(page!=='remote')renderLists();
}
function change(k,v){if(k==='mode')s.draft=draftForMode(v);else s.draft[k]=v;lockedUntil=0;persist();render()}
$('minus').onclick=()=>change('tempC',Math.max(16,s.draft.tempC-1));$('plus').onclick=()=>change('tempC',Math.min(30,s.draft.tempC+1));
function record(target,source,at){
 s.history.unshift({target:copy(target),source,at});s.history=s.history.slice(0,30);s.lastEmitted=copy(target);persist();render();
}
function renderRelay(){
 const ready=relayReady,chosen=s.relayChosen,job=s.relayJob,current=targetFor(s.draft);
 const same=!chosen&&s.lastEmitted&&JSON.stringify(s.lastEmitted)===JSON.stringify(current);
 $('relayTag').textContent=ready?'服务器模式 · 空调状态未知':chosen?'服务器模式 · 待配置':'离线演示 · 未连接设备';
 $('relayTag').dataset.ready=String(ready);
 $('relayHint').hidden=!chosen;$('relayHint').textContent='红外为单向，发射成功不能确认空调收到。';
 $('draftLabel').textContent=same?'与上次模拟相同':'待发送设置';
 const pending=chosen&&job&&relayPending.includes(job.status),unknown=chosen&&job&&job.status==='unknown';
 $('send').disabled=!!(pending||(chosen&&!ready));
 $('send').innerHTML=icon('send')+(pending?'发送中':unknown?'确认发送新命令':chosen&&!ready?'请先配置服务器':chosen?'确认发送':(same?'再次发送（模拟）':'确认发送（模拟）'));
 $('last').textContent=chosen?(job?(job.status==='failed'&&own(relayReasons,job.errorCode)?relayReasons[job.errorCode]+' · 未确认空调状态':relayLabels[job.status]):'仅显示发送进度，不是空调实际状态'):s.lastEmitted?'上次模拟：'+baseDesc(s.lastEmitted)+' · 非空调反馈':'仅在本机演示，不会发射红外信号';
 $('relayQuery').hidden=!(ready&&job&&window.R6Relay&&typeof window.R6Relay.status==='function');
}
$('relayConfig').onclick=()=>{
 if(window.R6Relay&&typeof window.R6Relay.configure==='function'){window.R6Relay.configure();return}
 toast('当前预览没有服务器配置，请使用 Android App')
};
function setRelayReady(val){
 if(typeof val!=='boolean')return;
 relayReady=val&&window.R6Relay&&typeof window.R6Relay.submit==='function';
 s.relayChosen=val;lockedUntil=0;persist();render();
}
function onRelayStatus(event){
 if(typeof event==='string'){try{event=JSON.parse(event)}catch(e){return}}
 if(!event||!s.relayJob||event.id!==s.relayJob.id||event.status==='submitting'||!own(relayLabels,event.status))return;
 const old=s.relayJob.status;
 if(['emitted','failed','expired'].includes(old))return;
 if(old==='dispatched'&&event.status==='queued')return;
 s.relayJob.status=event.status;
 const why=event.errorCode||event.reason;s.relayJob.errorCode=typeof why==='string'&&own(relayReasons,why)?why:'';
 if(['queued','dispatched','emitted'].includes(event.status)){
   s.manualHold=true;s.latched=null;$('result').textContent='已暂停本机模拟。';
 }
 if(relayPending.includes(event.status))watchRelay(event.id);else clearTimeout(relayTimeout);
 persist();render();
}
function watchRelay(id){clearTimeout(relayTimeout);relayTimeout=setTimeout(()=>onRelayStatus({id,status:'unknown'}),30000)}
$('relayQuery').onclick=()=>{
 if($('relayQuery').hidden||Date.now()<relayQueryUntil)return;
 relayQueryUntil=Date.now()+1500;
 try{window.R6Relay.status(s.relayJob.id);toast('正在查询上次命令，不会重新发送')}catch(e){toast('无法查询，请检查服务器配置')}
};
function sendRelay(){
 const target=targetFor(s.draft);
 let id;
 try{
  if(typeof crypto.randomUUID==='function')id=crypto.randomUUID();
  else {
   const b=crypto.getRandomValues(new Uint8Array(16));b[6]=(b[6]&15)|64;b[8]=(b[8]&63)|128;
   const h=Array.from(b,n=>n.toString(16).padStart(2,'0')).join('');id=[h.slice(0,8),h.slice(8,12),h.slice(12,16),h.slice(16,20),h.slice(20)].join('-');
  }
 }catch(e){toast('无法生成命令编号');return}
 s.relayJob={id,status:'submitting',target};persist();render();watchRelay(id);
 try{window.R6Relay.submit(JSON.stringify({id,target}))}catch(e){onRelayStatus({id,status:'unknown'})}
}
$('send').onclick=()=>{
 const now=Date.now();if(now<lockedUntil||$('send').disabled)return;lockedUntil=now+1000;
 if(s.relayChosen){
  if(!relayReady)return;
  if(s.relayJob&&s.relayJob.status==='unknown'){
   openSheet('确认发送新命令','<p class="help">上次发送结果仍未知。继续会创建一条新命令，不会重放旧命令。</p><button id="sendNew" class="primary">仍然发送</button>');
   $('sendNew').onclick=()=>{closeSheet();sendRelay()};return;
  }
  sendRelay();return;
 }
 s.manualHold=true;s.latched=null;record(targetFor(s.draft),'manual',now);toast('已模拟发送：'+baseDesc(s.draft));$('result').textContent='已暂停，请先恢复自动。';
};
$('resume').onclick=()=>{tick();s.manualHold=false;persist();render();$('result').textContent='可输入室温重新试算。';toast('已解除手动暂停，有冲突的指令仍暂停')};
$('automation').onclick=()=>{
 const issues=R6Conflicts.rules(s.rules);
 if(!s.automationEnabled&&issues.length)return explainRule(s.rules,issues[0]);
 s.automationEnabled=!s.automationEnabled;s.latched=null;persist();render();$('result').textContent='修改设置后请重新试算。'};
const seenWarnings=new Set();
function navigate(id){
 $('toast').hidden=true;page=id;['remote','timer','auto'].forEach(k=>{$(k).hidden=k!==id;$('nav-'+k).setAttribute('aria-current',k===id?'page':'false')});render();window.scrollTo(0,0);
 if(!seenWarnings.has(id)){
  if(id==='timer'&&!$('timerWarning').hidden){seenWarnings.add(id);$('timerWarning').click()}
  if(id==='auto'&&!$('ruleWarning').hidden){seenWarnings.add(id);$('ruleWarning').click()}
 }
}
['remote','timer','auto'].forEach(k=>$('nav-'+k).onclick=()=>navigate(k));
function openSheet(title,html){
 $('toast').hidden=true;
 origin=document.activeElement;$('sheetTitle').textContent=title;$('editor').innerHTML=html;$('shade').hidden=false;document.body.style.overflow='hidden';$('sheet').scrollTop=0;$('close').focus();document.querySelector('main').inert=true;document.querySelector('nav').inert=true
}
function closeSheet(){
 $('shade').hidden=true;document.body.style.overflow='';document.querySelector('main').inert=false;document.querySelector('nav').inert=false;if(origin&&origin.isConnected)origin.focus();
}
$('shade').onclick=e=>{if(e.target===$('shade'))closeSheet()};$('close').onclick=closeSheet;
function back(){if(!alertBox.hidden){closeConflict();return true}if(!$('shade').hidden){closeSheet();return true}if(page!=='remote'){navigate('remote');return true}return false}
document.addEventListener('keydown',e=>{if(e.key==='Escape')back()});
$('history').onclick=()=>{
 const name={manual:'手动',timer:'定时',rule:'温控'};openSheet('本机模拟记录','<p class="help">这里仅记录本机离线演示，不是服务器记录，也不是空调反馈。室温和电池电量未知。保留最近 30 条。</p>'+(s.history.map(h=>{const d=new Date(h.at);return '<div class="line"><div><h3>'+desc(h.target)+'</h3><p>'+dateStr(d)+' '+hm(d)+'</p></div><p>'+name[h.source]+'</p></div>'}).join('')||'<div class="empty">还没有模拟记录</div>'))
};
function condition(r){return '室温'+(r.condition==='above'?'高于':'低于')+' '+r.threshold+'°C'}
const opts=(arr,v)=>arr.map(([k,label])=>'<option value="'+k+'" '+(k===v?'selected':'')+'>'+label+'</option>').join('');

// Treat input source as state. Android WebView may keep :focus-visible after
// opening a native picker or when focus() follows a touch on a custom slider.
const root = document.documentElement;
function pointerInput(){root.dataset.input='pointer'}
['pointerdown','touchstart','mousedown'].forEach(name=>document.addEventListener(name,pointerInput,{passive:true,capture:true}));
document.addEventListener('keydown', e=>{
 if(!['Shift','Control','Meta','Alt'].includes(e.key))root.dataset.input='keys';
},true);
root.dataset.input='keys';

let alertOrigin = null;
const alertBox = $('conflictModal');
function closeConflict(){
 if(alertBox.hidden)return;
 alertBox.hidden=true;
 $('sheet').inert=false;
 if($('shade').hidden){
  document.querySelector('main').inert=false;
  document.querySelector('nav').inert=false;
  document.body.style.overflow='';
 }
 if(alertOrigin&&alertOrigin.isConnected)alertOrigin.focus({preventScroll:true});
 alertOrigin=null;
}
function showConflict(title,lines,reason){
 alertOrigin=document.activeElement;
 $('toast').hidden=true;
 $('conflictTitle').textContent=title;
 $('conflictBody').replaceChildren();
 lines.forEach(line=>{
  const text=document.createElement('p');text.textContent=line;$('conflictBody').appendChild(text);
 });
 $('conflictReason').textContent=reason;
 $('conflictOK').textContent=$('shade').hidden?'知道了':'返回修改';
 alertBox.hidden=false;
 document.body.style.overflow='hidden';
 $('conflictOK').focus({preventScroll:true});
 document.querySelector('main').inert=true;
 document.querySelector('nav').inert=true;
 $('sheet').inert=true;
 $('conflictDialog').scrollTop=0;
}
$('conflictOK').onclick=closeConflict;
alertBox.onclick=e=>{if(e.target===alertBox)closeConflict()};
document.addEventListener('keydown',e=>{
 if(e.key!=='Tab')return;
 const box=!alertBox.hidden?$('conflictDialog'):!$('shade').hidden?$('sheet'):null;
 if(!box)return;
 const nodes=Array.from(box.querySelectorAll('button,input,select,[tabindex="0"]'))
  .filter(el=>!el.disabled&&el.getClientRects().length);
 const first=nodes[0],last=nodes[nodes.length-1];
 if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}
 else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}
});

function candidateCopy(list,index,value){
 const copy=list.slice();copy[index<0?list.length:index]=value;return copy
}
const touches=(hit,index)=>hit.i===index||hit.j===index;
const hitFor=(list,index,issues)=>issues.find(hit=>touches(hit,index<0?list.length-1:index));
const clockText=m=>pad(Math.floor(m/60))+':'+pad(m%60);
function overlapText(hit){
 return hit.overlaps.map(({mask,date,lo,hi})=>{
  const day=date||(mask===127?'每天':'周'+days.split('').filter((_,i)=>mask&(1<<i)).join('、'));
  return day+' '+clockText(lo)+(lo===hi?'':'–'+clockText(hi));
 }).join('，');
}
function explainTimer(list,hit){
 const lines=[hit.i,hit.j].map(i=>{
  const p=list[i];
  return '计划 '+(i+1)+' · '+timerPattern(p)+'\n'+timerTitle(p)+(p.onTime?' · '+baseDesc(p.onTarget):'');
 });
 showConflict('指令时间冲突',lines,'冲突时段为'+overlapText(hit)+'（北京时间）。请错开时段或停用一条，开关机也不能在同一分钟。');
}
function timerCandidate(index,p){
 const list=candidateCopy(s.timerPlans,index,p);
 const hit=hitFor(list,index,R6Conflicts.plans(list));
 if(hit)explainTimer(list,hit);
 return !hit
}
function ruleCause(list,hit){
 const {i,j,reason,lo,hi,faults=[]}=hit;
 const notes=[];
 if(reason==='same')notes.push('触发范围重叠。每个方向只能启用一条规则。');
 if(reason==='overlap'||reason==='gap'){
  notes.push((reason==='overlap'?'两条规则的触发范围重叠。':'两个阈值仅相隔 '+hit.gap/10+'°C。')+
    '两侧各有 0.5°C 回差，阈值至少相隔 1°C，目标也要匹配。')
 }
 for(const k of faults){
  const heat=k==='heatGuard',from=heat?lo:hi,to=heat?hi:lo;
  if(k==='inverted'){
   notes.push('制热目标不能高于制冷目标。');continue
  }
  const a=list[from],b=list[to],t=a.target.tempC,trigger=b.threshold;
  const crosses=heat?t>trigger:t<trigger;
  notes.push('规则 '+(from+1)+(heat?' 制热':' 制冷')+'到 '+t+'°C，'+
    (crosses?'到达目标前就会进入规则 '+(to+1)+' 的'+(b.target.power?modes[b.target.mode]:'关机')+'区间':'与规则 '+(to+1)+' 的阈值过近')+
    '，两者要留出 0.5°C。')
 }
 for(const idx of new Set([i,j])){
  const r=list[idx],err=R6Conflicts.invalidRule(r);if(!err)continue;
  const heat=r.target.mode==='heat',prefix='规则 '+(idx+1)+'：';
  notes.push(prefix+(err==='direction'?(heat?'制热只能选“低于”。':'制冷只能选“高于”。'):
    (heat?'制热目标不能低于':'制冷目标不能高于')+'触发阈值 '+r.threshold+'°C。'))
 }
 // Give only a complete, validated example: '22 or lower' would be
 // misleading when its own activation threshold is already 22.
 if(faults.length){
  const low=list[lo],high=list[hi];
  const lowSet=Math.max(16,Math.ceil(low.threshold)),highSet=Math.min(30,Math.floor(high.threshold));
  const aims=[],pair=[low,high].map((r,k)=>{
   if(!r.target.power||!['heat','cool'].includes(r.target.mode))return r;
   const t=k?highSet:lowSet;
   aims.push(modes[r.target.mode]+'到 '+t+'°C');
   return {...r,target:{...r.target,tempC:t}}
  });
  const validPair=pair.every(r=>r.target.tempC>=16&&r.target.tempC<=30)&&!R6Conflicts.rules(pair).length;
  notes.push(validPair?'保留这两个阈值，可改为'+aims.join('、')+'。':'请调整触发条件或拉开阈值。')
 }
 return notes.join(' ')
}
function explainRule(list,hit){
 const lines=Array.from(new Set([hit.i,hit.j]),i=>'规则 '+(i+1)+' · '+condition(list[i])+'\n'+baseDesc(list[i].target));
 showConflict('指令温度冲突',lines,ruleCause(list,hit));
}
function ruleCandidate(index,rule){
 const list=candidateCopy(s.rules,index,rule);
 // A disabled draft need not coexist with active rules, but its own action
 // should be valid when saved. Existing disabled entries are never rewritten.
 const hit=hitFor(list,index,R6Conflicts.rules(list))||
  (!rule.enabled&&R6Conflicts.invalidRule(rule)?{i:index,j:index,reason:R6Conflicts.invalidRule(rule)}:null);
 if(hit)explainRule(list,hit);
 return !hit
}
function drawWarnings(){
 const times=R6Conflicts.plans(s.timerPlans),temps=R6Conflicts.rules(s.rules);
 $('nav-timer').classList.toggle('flagged',!!times.length);
 $('nav-auto').classList.toggle('flagged',!!temps.length);
 $('timerWarning').hidden=!times.length;
 $('ruleWarning').hidden=!temps.length;
 $('oldWarnings').hidden=page!=='remote'||!(times.length||temps.length);
 $('checkTime').hidden=!times.length;$('checkHeat').hidden=!temps.length;
 $('checkTime').onclick=()=>navigate('timer');$('checkHeat').onclick=()=>navigate('auto');
 if(times.length){
  const h=times[0];
  $('timerProblem').textContent='计划 '+(h.i+1)+' 和 '+(h.j+1)+' · '+overlapText(h)+
    (times.length>1?' 等 '+times.length+' 组冲突':'')+'。相关计划暂停模拟，整份计划暂不能同步。';
  $('timerWarning').onclick=()=>explainTimer(s.timerPlans,h);
 }
 if(temps.length){
  const h=temps[0];
  $('ruleProblem').textContent='规则 '+(h.i+1)+(h.i===h.j?' 的设置无效':' 和 '+(h.j+1)+' 冲突')+
   '。已暂停温控，请编辑或停用相关规则。';
  $('ruleWarning').onclick=()=>explainRule(s.rules,h);
 }
}
function markIssue(button,i,issues,noun){
 const others=issues.filter(h=>touches(h,i)).map(h=>(h.i===i?h.j:h.i)+1);
 if(!others.length)return;
 const warning=document.createElement('span');warning.className='issueTag';
 warning.textContent=others.includes(i+1)?'目标或方向不符 · 已暂停':'与'+noun+' '+others.join('、')+' 冲突 · 已暂停';
 button.appendChild(warning);
}
function actionGlyph(mode,on=true){
 const k=on?mode:'power';
 return '<span role="presentation" class="actionGlyph '+k+'">'+icon(k)+'</span>'
}
function renderLists(){
 if(page==='timer'){renderTimerPlans();return}
 const container=$('rules'),issues=R6Conflicts.rules(s.rules);
 container.innerHTML=s.rules.length?'':'<div class="empty">'+icon('tune')+'<h3>还没有温控规则</h3><p>例如，室温高于 28°C 时制冷到 26°C。</p></div>';
 s.rules.forEach((r,i)=>{
  const row=document.createElement('div');row.className='line ruleRow';
  row.dataset.enabled=r.enabled;
  row.innerHTML='<button class="entry">'+actionGlyph(r.target.mode,r.target.power)+'<span class="entryText"><strong>'+condition(r)+'</strong><small>'+desc(r.target)+'</small></span></button>'+
   '<button class="toggle" role="switch" aria-label="启用规则 '+(i+1)+'，'+condition(r)+'" aria-checked="'+r.enabled+'"></button>';
  markIssue(row.querySelector('.entryText'),i,issues,'规则');
  row.firstChild.onclick=()=>editRule(i);
  row.lastChild.onclick=()=>{
   if(!r.enabled&&!ruleCandidate(i,{...r,enabled:true}))return;
   r.enabled=!r.enabled;s.latched=null;
   $('result').textContent='规则已更新，请重新试算。';
   persist();render();restoreToggle('rules',i);
  };container.appendChild(row);
 });
 drawRange(issues);
}
function restoreToggle(id,i){
 const b=$(id).querySelectorAll('.toggle')[i];
 if(b)b.focus({preventScroll:true})
}
function drawRange(issues){
 const active=s.rules.filter(r=>r.enabled);
 const lo=active.find(r=>r.condition==='below'),hi=active.find(r=>r.condition==='above');
 const range=$('rangeGraph');
 range.dataset.state=issues.length?'conflict':!active.length?'empty':'ready';
 $('rangeLabel').textContent=issues.length?'温控设置需调整':!active.length?'设置温控区间':
  lo&&hi?lo.threshold+'–'+hi.threshold+'°C':lo?'低于 '+lo.threshold+'°C':'高于 '+hi.threshold+'°C';
 $('rangeDesc').textContent=issues.length?'请检查触发条件和目标温度':!active.length?'按室温选择制冷、制热或关机':
  lo&&hi?'新触发之间保留 '+Number((hi.threshold-lo.threshold).toFixed(1))+'°C 空档':'当前只有一个触发方向';
 $('autoStatus').textContent=issues.length?'存在冲突，暂停温控':s.manualHold?'手动暂停中':!s.automationEnabled?'总开关已关闭':s.relayChosen?'服务器模式不试算':active.length?'已启用 · 仅本机试算':'已启用 · 请添加规则';
 // The bar is a scaled view of actual thresholds, never a fake sensor reading.
 const min=Math.min(16,...active.map(r=>Math.max(0,r.threshold-2)));
 const max=Math.max(30,...active.map(r=>Math.min(50,r.threshold+2)));
 const pos=t=>100*(t-min)/(max-min);
 $('rangeMin').textContent=min+'°';$('rangeMax').textContent=max+'°';
 $('marks').replaceChildren();
 active.forEach(r=>{
  const marker=document.createElement('b');
  marker.style.left=pos(r.threshold)+'%';marker.title=condition(r);
  marker.className=r.condition;
  $('marks').appendChild(marker);
 });
 $('belowBar').style.width=lo&&!issues.length?pos(lo.threshold)+'%':'0';
 $('aboveBar').style.width=hi&&!issues.length?(100-pos(hi.threshold))+'%':'0';
 $('belowBar').className=lo&&lo.target.power?lo.target.mode:'power';
 $('aboveBar').className=hi&&hi.target.power?hi.target.mode:'power';
}
function drawTimeline(){
 const today=timerLocal(Date.now())[0],yesterday=timerAddDay(today,-1);
 const blocked=R6Conflicts.blocked(R6Conflicts.plans(s.timerPlans));
 const plot=$('timeBars');
 plot.replaceChildren();
 s.timerPlans.forEach((p,i)=>{
  if(blocked.has(i)||!p.enabled)return;
  [yesterday,today].forEach(day=>{
   const ev=timerEvents(p,day,i);
   if(!ev.some(e=>e.date===today))return;
   const start=ev[0].date===today?timerMinute(ev[0].time):0;
   const end=ev[ev.length-1].date===today?timerMinute(ev[ev.length-1].time):1440;
   const bar=document.createElement('b');
   bar.className=p.onTime?p.onTarget.mode:'power';
   bar.style.left=100*start/1440+'%';bar.style.width=100*(end-start)/1440+'%';
   bar.title=timerTitle(p);plot.appendChild(bar);
  })
 });
 $('clockNeedle').style.left=100*timerMinute(timerLocal(Date.now())[1])/1440+'%';
}
function timerMinute(hm){return Number(hm.slice(0,2))*60+Number(hm.slice(3))}
function editRule(i){
 const list=s.rules,old=list[i],prev=old?old.target:{power:true,mode:'cool',tempC:26,fan:'auto'};
 const html='<div class="row"><label>室温条件<select id="condition">'+opts([['above','高于'],['below','低于']],old?old.condition:'above')+'</select></label><label>阈值（°C）<input id="ruleThreshold" type="number" step="0.1" min="0" max="50" inputmode="decimal" style="margin-top:6px" value="'+(old?old.threshold:28)+'"></label></div><label for="ruleMode">动作</label><select id="ruleMode">'+opts([['cool','制冷'],['heat','制热'],['off','关机']],prev.power?prev.mode:'off')+'</select><div id="ruleSetup" class="row"><label>目标温度<select id="ruleTarget">'+opts(Array.from({length:15},(_,j)=>[j+16,(j+16)+'°C']),prev.tempC)+'</select></label><label>风速<select id="ruleFan">'+opts(Object.entries(fans),prev.fan)+'</select></label></div><p class="help">低于阈值才制热，目标不能低于该阈值；高于阈值才制冷，目标不能高于该阈值。每侧限一条，阈值相隔至少 1°C。目标距对侧阈值至少 0.5°C，制热目标不高于制冷目标。例如：低于 22°C 制热到 23°C，高于 25°C 制冷到 24°C。</p>';
 openSheet((old?'编辑':'添加')+'温控规则',html+'<div id="error" class="error" role="alert"></div><button id="save" class="primary">保存</button>'+(old?'<button id="delete" class="danger" style="width:100%;margin-top:5px">删除规则</button>':''));
 $('ruleMode').onchange=()=>$('ruleSetup').hidden=$('ruleMode').value==='off';$('ruleMode').onchange();
 function finish(text){s.latched=null;$('result').textContent='规则已更新，请重新试算。';persist();closeSheet();render();toast(text)}
 if(old)$('delete').onclick=()=>{list.splice(i,1);finish('已删除规则')};
 $('save').onclick=()=>{
 const entry={id:old?old.id:s.seq+1,enabled:old?old.enabled:true};
 entry.condition=$('condition').value;entry.threshold=$('ruleThreshold').valueAsNumber;if(!Number.isFinite(entry.threshold)||!$('ruleThreshold').validity.valid){$('error').textContent='请输入 0 至 50°C 的温度，最多一位小数';return}
 const mode=$('ruleMode').value;entry.target={power:mode!=='off',mode:mode==='off'?'cool':mode,tempC:Number($('ruleTarget').value),fan:$('ruleFan').value};
 if(!ruleCandidate(i,entry))return;
 if(old)list[i]=entry;else{s.seq++;list.push(entry)}
 finish(!entry.enabled?'已保存，仍为停用状态':s.automationEnabled?'已保存规则':'已保存，请启用温控规则')
 };
}
$('addRule').onclick=()=>editRule(-1);
/* All scheduled times are Beijing civil times. */
const timerTZ='Asia/Shanghai', timerMax=24, timerDays=[1,2,3,4,5,6,7], timerStep=60000, timerDay=86400000;
const timerHM=/^(?:[01]\d|2[0-3]):[0-5]\d$/, timerDate=/^20\d{2}-\d{2}-\d{2}$/;
const timerZone=new Intl.DateTimeFormat('en-GB',{timeZone:timerTZ,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
const timerSyncLabels={draft:'本机草稿 · 未同步',syncing:'正在同步计划…',saved:'服务器已保存，待控制板确认',confirmed:'控制板已保存',failed:'未确认同步，请重试'};
let timerSyncStatus='draft',timerSyncAvailable=false,timerLastTick=null;
function timerDateOK(s){
 if(typeof s!=='string'||!timerDate.test(s))return false;
 const d=new Date(s+'T00:00:00Z');return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===s
}
function timerLocal(ms){
 const p=Object.fromEntries(timerZone.formatToParts(new Date(ms)).map(x=>[x.type,x.value]));
 return [p.year+'-'+p.month+'-'+p.day,p.hour+':'+p.minute]
}
function timerAddDay(date,n){return new Date(new Date(date+'T00:00:00Z').getTime()+n*timerDay).toISOString().slice(0,10)}
function timerDayOfWeek(date){return new Date(date+'T00:00:00Z').getUTCDay()||7}
function timerMoment(date,hm){return new Date(date+'T'+hm+':00+08:00').getTime()}
function timerCross(p){return !!(p.onTime&&p.offTime&&p.offTime<p.onTime)}
function timerValid(p){
 if(!p||typeof p.id!=='string'||!/^[\w-]{1,64}$/.test(p.id)||typeof p.enabled!=='boolean'||!['daily','weekly','once'].includes(p.repeat))return false;
 if(!p.onTime&&!p.offTime||p.onTime&&p.offTime&&p.onTime===p.offTime||p.onTime&&!timerHM.test(p.onTime)||p.offTime&&!timerHM.test(p.offTime))return false;
 if(p.onTime&&(!targetOK(p.onTarget)||p.onTarget.power!==true)||!p.onTime&&p.onTarget!==undefined)return false;
 if(p.repeat==='once')return timerDateOK(p.date)&&p.weekdays===undefined;
 if(p.date!==undefined)return false;
 return p.repeat==='daily'?p.weekdays===undefined:Array.isArray(p.weekdays)&&p.weekdays.length>0&&new Set(p.weekdays).size===p.weekdays.length&&p.weekdays.every(d=>timerDays.includes(d))
}
function loadTimerPlans(){
 if(Array.isArray(s.timerPlans)){
   s.timerPlans=s.timerPlans.filter(timerValid).filter((p,i,a)=>a.findIndex(x=>x.id===p.id)===i);return
 }
 s.timerPlans=s.schedules.map((old,i)=>{
   const p={id:'legacy-'+i,enabled:old.enabled===true,repeat:old.date?'once':old.days.length===7?'daily':'weekly'};
   if(old.date)p.date=old.date;else if(p.repeat==='weekly')p.weekdays=[...new Set(old.days)].sort((a,b)=>a-b);
   if(old.target.power){p.onTime=old.time;p.onTarget=copy(old.target)}else p.offTime=old.time;
   return p
 }).filter(timerValid);
 persist()
}
function timerExport(){return {schemaVersion:1,timeZone:timerTZ,plans:copy(s.timerPlans)}}
function activePlanBlocks(){return R6Conflicts.blocked(R6Conflicts.plans(s.timerPlans))}
function timerEvents(p,start,index){
 if(p.repeat==='once'&&start!==p.date||p.repeat==='weekly'&&!p.weekdays.includes(timerDayOfWeek(start)))return [];
 const out=[];
 if(p.onTime)out.push({id:p.id,index,action:'on',date:start,time:p.onTime,at:timerMoment(start,p.onTime)});
 if(p.offTime){const date=timerAddDay(start,timerCross(p)?1:0);out.push({id:p.id,index,action:'off',date,time:p.offTime,at:timerMoment(date,p.offTime)})}
 return out
}
function timerUpcoming(p,now,index){
 if(!p.enabled)return [];
 const date=timerLocal(now)[0], starts=p.repeat==='once'?[p.date]:Array.from({length:9},(_,i)=>timerAddDay(date,i-1));
 return starts.flatMap(d=>timerEvents(p,d,index)).filter(e=>e.at>Math.floor(now/timerStep)*timerStep)
}
function timerNextEvent(ms=Date.now()){
 const now=Number(ms);if(!Number.isFinite(now))return null;
 const blocked=activePlanBlocks();
 const events=s.timerPlans.flatMap((p,i)=>blocked.has(i)?[]:timerUpcoming(p,now,i)).sort((a,b)=>a.at-b.at);
 return events.length && (events.length===1 || events[0].at!==events[1].at)?events[0]:null
}
function timerDue(now){
 const date=timerLocal(now)[0],minute=Math.floor(now/timerStep)*timerStep,blocked=activePlanBlocks();
 const due=s.timerPlans.flatMap((p,i)=>p.enabled&&!blocked.has(i)
  ?[date,timerAddDay(date,-1)].flatMap(d=>timerEvents(p,d,i)):[]).filter(e=>e.at===minute);
 return due.length===1?due[0]:null
}
function timerRemaining(p,now){
 return !!timerUpcoming(Object.assign({},p,{enabled:true}),now,0).length
}
function timerCanSync(snapshot){
 return !!(timerSyncAvailable&&timerSyncStatus!=='syncing'&&snapshot&&
  s.timerPlans.length<=timerMax&&!R6Conflicts.plans(s.timerPlans).length&&
  JSON.stringify(snapshot)===JSON.stringify(timerExport()));
}
function timerSetSyncStatus(status,snapshot){
 if(!own(timerSyncLabels,status)||snapshot&&JSON.stringify(snapshot)!==JSON.stringify(timerExport()))return false;
 if(status!=='draft'&&R6Conflicts.plans(s.timerPlans).length)return false;
 timerSyncStatus=status;timerRenderSync();return true
}
function timerRenderSync(){
 const over=s.timerPlans.length>timerMax,bad=R6Conflicts.plans(s.timerPlans).length>0;
 $('timerSyncStatus').textContent=bad?'指令时间冲突 · 请先修改或停用冲突计划':
  over?'已保留全部旧计划，最多可同步 24 条。':timerSyncLabels[timerSyncStatus];
 $('timerSync').disabled=bad||over||!timerSyncAvailable||timerSyncStatus==='syncing';
}
function timerChanged(){
 // Edits, resolving a clash or enabling a plan must not re-play this minute.
 s.timerHighWater=Math.max(Number(s.timerHighWater)||0,Math.floor(Date.now()/timerStep));
 timerSetSyncStatus('draft');persist();
 window.dispatchEvent(new CustomEvent('r6:timer-plans-changed',{detail:timerExport()}))
}
$('timerSync').onclick=()=>{
 const hits=R6Conflicts.plans(s.timerPlans);
 if(hits.length)return explainTimer(s.timerPlans,hits[0]);
 const detail=timerExport();if(!timerCanSync(detail))return;
 window.dispatchEvent(new CustomEvent('r6:timer-sync-request',{detail}))
};
function timerRenderHead(){
 const e=timerNextEvent(),now=Date.now(),today=timerLocal(now)[0];
 $('timerNext').textContent=e?e.time+' '+(e.action==='on'?'开机':'关机'):'暂无可执行计划';
 $('nextDay').textContent=e?(e.date===today?'今天':e.date===timerAddDay(today,1)?'明天':e.date):'';
 $('timerNext').setAttribute('aria-label',e?e.date+' '+$('timerNext').textContent:$('timerNext').textContent);
 $('timerNextNote').textContent=s.manualHold?'手动暂停中，恢复时不会补发':s.relayChosen?'本机预览，执行以控制板为准':'本机预览 · 仅前台模拟';
 timerRenderSync();drawTimeline()
}
function timerPattern(p){return p.repeat==='once'?p.date+' · 仅一次':p.repeat==='daily'?'每天':'周'+p.weekdays.map(d=>days[d-1]).join('、')}
function timerTitle(p){
 return (p.onTime?p.onTime+' 开机':'')+(p.onTime&&p.offTime?' · ':'')+(p.offTime?(timerCross(p)?'次日 ':'')+p.offTime+' 关机':'')
}
function renderTimerPlans(){
 timerRenderHead();const container=$('timers'),issues=R6Conflicts.plans(s.timerPlans);
 container.innerHTML=s.timerPlans.length?'':'<div class="empty">'+icon('clock')+'<h3>还没有定时计划</h3><p>一条计划就能设置开机和关机，支持跨夜。</p></div>';
 const now=Date.now();
 s.timerPlans.forEach((p,i)=>{
  const row=document.createElement('div');row.className='line timerRow';row.dataset.enabled=p.enabled;
  const b=document.createElement('button');b.className='entry';
  const glyph=actionGlyph(p.onTime?p.onTarget.mode:'power',!!p.onTime);
  b.innerHTML=glyph+'<span class="entryText"><strong></strong><small></small></span>';
  const title=b.querySelector('strong');
  if(p.onTime&&p.offTime){
   title.textContent=p.onTime+' – '+p.offTime;
   if(timerCross(p)){
    const day=document.createElement('em');day.textContent='次日';title.appendChild(day);
   }
  }else title.textContent=timerTitle(p);
  const detail=b.querySelector('small');detail.textContent=timerPattern(p)+(p.onTime?' · '+desc(p.onTarget):'')+(p.repeat==='once'&&!timerRemaining(p,now)?' · 已结束':'');
  markIssue(b.querySelector('.entryText'),i,issues,'计划');
  b.setAttribute('aria-label','编辑计划 '+(i+1)+'，'+timerTitle(p)+'，'+detail.textContent+(issues.some(h=>touches(h,i))?'，冲突已暂停':''));
  b.onclick=()=>editTimer(i);row.appendChild(b);
  const toggle=document.createElement('button');toggle.className='toggle';toggle.setAttribute('role','switch');
  toggle.setAttribute('aria-label','启用计划 '+(i+1)+'，'+timerTitle(p));toggle.setAttribute('aria-checked',String(p.enabled));
  toggle.onclick=()=>{
   if(!p.enabled&&p.repeat==='once'&&!timerRemaining(p,Date.now()))return toast('请先修改已结束的计划');
   if(!p.enabled&&!timerCandidate(i,{...p,enabled:true}))return;
   p.enabled=!p.enabled;timerChanged();render();restoreToggle('timers',i)
  };
  row.appendChild(toggle);container.appendChild(row)
 })
}
function editTimer(index){
 const old=s.timerPlans[index];if(!old&&s.timerPlans.length>=timerMax)return toast('最多可保存 24 个定时计划');
 const initial=old?(old.onTime&&old.offTime?'pair':old.onTime?'on':'off'):'pair';
 const initialTarget=old&&old.onTarget?copy(old.onTarget):targetFor(s.draft,true);
 // Timer edits use private snapshots. A saved target wins over later manual edits.
 const planProfiles=copy(s.modeProfiles);
 let planMode=initialTarget.mode;
 planProfiles[planMode]=initialTarget;
 const weekdays=old&&old.weekdays?old.weekdays:timerDays;
 const today=timerLocal(Date.now())[0];
 openSheet(old?'编辑定时计划':'添加定时计划',
  '<label for="timerKind">定时动作</label><select id="timerKind">'+opts([['pair','开机和关机'],['on','仅开机'],['off','仅关机']],initial)+'</select>'+
  '<div class="timerTimeGrid"><label id="timerOn" for="onTime">开机时间<input id="onTime" type="time" value="'+(old&&old.onTime||'22:30')+'"></label><label id="timerOff" for="offTime">关机时间<input id="offTime" type="time" value="'+(old&&old.offTime||'07:00')+'"></label></div>'+
  '<p id="timerRollover" class="timerRollover"></p>'+
  '<label for="repeat">重复</label><select id="repeat">'+opts([['daily','每天'],['weekly','按星期'],['once','仅一次']],old?old.repeat:'daily')+'</select>'+
  '<div id="weekly"><div class="label">开机日（仅关机时为关机日）</div><div class="days">'+days.split('').map((d,i)=>'<button type="button" aria-label="周'+d+'" aria-pressed="'+weekdays.includes(i+1)+'">'+d+'</button>').join('')+'</div></div>'+
  '<div id="once"><label for="date">起始日期（北京时间）</label><input id="date" type="date" value="'+(old&&old.date||today)+'" min="'+(old&&old.date&&old.date<today?old.date:today)+'"></div>'+
  '<div id="timerTarget"><label>开机设置</label><div class="row timerModeRow"><label>模式<select id="timerMode">'+opts(Object.entries(modes),initialTarget.mode)+'</select></label><label id="timerTempWrap">温度<select id="timerTemp">'+opts(Array.from({length:15},(_,j)=>[j+16,(j+16)+'°C']),initialTarget.tempC)+'</select></label><label>风速<select id="timerFan">'+opts(Object.entries(fans),initialTarget.fan)+'</select></label></div><p class="timerDraftNote" id="timerDraftNote"></p></div>'+
  '<div id="error" class="error" role="alert"></div><button id="save" class="primary">保存计划</button>'+(old?'<button id="delete" class="danger" style="width:100%;margin-top:5px">删除计划</button>':''));
 function redraw(){
  const kind=$('timerKind').value,repeat=$('repeat').value;
  $('timerOn').hidden=kind==='off';$('timerOff').hidden=kind==='on';$('timerTarget').hidden=kind==='off';$('timerOn').parentElement.classList.toggle('single',kind!=='pair');$('weekly').hidden=repeat!=='weekly';$('once').hidden=repeat!=='once';
  const on=$('onTime').value,off=$('offTime').value;
  $('timerRollover').textContent=kind==='pair'&&on&&off&&off<on?'将在开机的次日关机。':'按北京时间执行。';
  const nextMode=$('timerMode').value;
  if(nextMode!==planMode){
   planProfiles[planMode].fan=$('timerFan').value;
   if(planMode!=='fan')planProfiles[planMode].tempC=Number($('timerTemp').value);
   planMode=nextMode;
   $('timerTemp').value=String(planProfiles[planMode].tempC);
   $('timerFan').value=planProfiles[planMode].fan
  }
  const chosen=planProfiles[planMode];
  const extras=Object.keys(extraFields).filter(k=>own(chosen,k)&&(k!=='auxHeat'||planMode==='heat')).map(k=>currentExtra(chosen,k));
  $('timerDraftNote').textContent=(extras.length?extras.join(' · ')+'。':'')+'开机设置独立保存；以后修改遥控页不会改变本计划。';
  $('timerTempWrap').hidden=planMode==='fan';$('error').textContent=''
 }
 ['timerKind','repeat','timerMode','onTime','offTime','date'].forEach(k=>{$(k).onchange=redraw});redraw();
 document.querySelectorAll('#weekly .days button').forEach(b=>b.onclick=()=>b.setAttribute('aria-pressed',String(b.getAttribute('aria-pressed')!=='true')));
 function finish(msg){timerChanged();closeSheet();render();toast(msg)}
 if(old)$('delete').onclick=()=>{s.timerPlans.splice(index,1);finish('已删除计划草稿')};
 $('save').onclick=()=>{
  const kind=$('timerKind').value,fail=msg=>$('error').textContent=msg;
  const p={id:old?old.id:'plan-'+Date.now().toString(36)+'-'+s.seq.toString(36),enabled:old?old.enabled:true,repeat:$('repeat').value};
  if(kind!=='off'){
   p.onTime=$('onTime').value;
   if(!timerHM.test(p.onTime))return fail('请选择有效的开机时间');
   p.onTarget=targetFor(Object.assign({},planProfiles[planMode],{mode:planMode,tempC:Number($('timerTemp').value),fan:$('timerFan').value}),true);
  }
  if(kind!=='on'){p.offTime=$('offTime').value;if(!timerHM.test(p.offTime))return fail('请选择有效的关机时间')}
  if(p.onTime&&p.offTime&&p.onTime===p.offTime){
   fail('指令时间冲突，开机和关机时间不能相同');
   return showConflict('指令时间冲突',[p.onTime+' 开机',p.offTime+' 关机'],'同一计划的开机和关机不能在同一分钟。');
  }
  if(p.repeat==='weekly'){
   p.weekdays=Array.from(document.querySelectorAll('#weekly .days button')).flatMap((b,i)=>b.getAttribute('aria-pressed')==='true'?[i+1]:[]);
   if(!p.weekdays.length)return fail('请至少选择一天');
  }
  if(p.repeat==='once'){
   p.date=$('date').value;if(!timerDateOK(p.date))return fail('请选择有效日期');
   const now=Math.floor(Date.now()/timerStep)*timerStep;
   const startTime=p.onTime||p.offTime,isSameStart=old&&old.repeat==='once'&&old.date===p.date&&(old.onTime||old.offTime)===startTime;
   if(!timerRemaining(p,now)||timerMoment(p.date,startTime)<=now&&!isSameStart)return fail('请选择未来的日期和开始时间');
  }
  if(!timerValid(p))return fail('设置无效，请重新检查');
  if(!timerCandidate(index,p))return;
  if(old)s.timerPlans[index]=p;else{s.seq++;s.timerPlans.push(p)}
  finish('计划已保存到本机')
 }
}
function tick(now=new Date(),resumed=false){
 const ms=Number(now),minute=Math.floor(ms/timerStep);
 const prior=timerLastTick;timerLastTick=ms;
 const high=Number.isSafeInteger(s.timerHighWater)?s.timerHighWater:null;
 if(high!==null&&minute<=high)return;
 s.timerHighWater=minute;persist();
 if(page==='timer')timerRenderHead();
 if(prior===null||resumed||ms<prior||ms-prior>25000||document.hidden||s.relayChosen||s.manualHold)return;
 const due=timerDue(ms);
 if(due){
  const p=s.timerPlans[due.index],target=due.action==='on'?p.onTarget:targetFor(s.draft,false);
  record(target,'timer',ms);toast('定时模拟：'+desc(target))
 }
}
loadTimerPlans();
if(R6Conflicts.rules(s.rules).length)s.latched=null;
$('addTimer').onclick=()=>editTimer(-1);
window.R6Timer={exportPlans:timerExport,canSync:timerCanSync,nextEvent:timerNextEvent,preview:()=>({syncStatus:timerSyncStatus,manualHold:s.manualHold,next:timerNextEvent()}),
 setSyncAvailable:value=>{timerSyncAvailable=value===true;timerSyncStatus='draft';timerRenderSync()},setSyncStatus:timerSetSyncStatus};

window.addEventListener('r6:timer-sync-request', e=>{
 const api=window.R6Relay;
 if(timerCanSync(e.detail)&&api&&typeof api.syncPlans==='function')api.syncPlans(JSON.stringify(e.detail));
});

function simulate(){
 tick();const v=$('sample').valueAsNumber,msg=text=>$('result').textContent=text;
 if(!Number.isFinite(v)||!$('sample').validity.valid)return msg('请输入 0 至 50°C 的温度，最多一位小数。');
 if(s.relayChosen)return msg('服务器模式不运行本机模拟。切回离线演示后可以试算。');
 if(s.manualHold)return msg('手动暂停中。请先点击「恢复自动」。');
 const issues=R6Conflicts.rules(s.rules);
 if(issues.length){msg('指令温度冲突，暂停本机试算。');return explainRule(s.rules,issues[0])}
 if(!s.automationEnabled)return msg('请先启用温控规则。');
 if(s.history.length&&s.history[0].source==='timer'&&Math.floor(s.history[0].at/60000)===Math.floor(Date.now()/60000))return msg('本分钟已优先执行定时计划。');
 const matches=s.rules.filter(t=>R6Conflicts.matches(t,v,s.latched));
 if(matches.length>1){msg('指令温度冲突，暂停本机试算。');return}
 if(!matches.length){s.latched=null;persist();return msg('室温 '+v+'°C，没有符合条件的规则。')}
 const [r]=matches;
 if(!R6Conflicts.canDrive(r,v)){
  return msg('室温 '+v+'°C 已达到或越过'+modes[r.target.mode]+'目标 '+r.target.tempC+'°C，不再模拟该动作。')
 }
 if(s.latched===r.id)return msg('仍在同一温区，避免重复发送。');
 const now=Date.now();if(now-s.lastRuleAt<300000){s.latched=null;persist();return msg('符合规则，但距离上次调温不足 5 分钟。')}
 s.latched=r.id;s.lastRuleAt=now;record(r.target,'rule',now);msg('已模拟：'+condition(r)+'，'+desc(r.target)+'。')
}
$('simulate').onclick=simulate;
window.R6={getState:()=>copy(s),back:back,onRelayStatus,setRelayReady};
navigate('remote');tick();setInterval(()=>tick(),10000);document.addEventListener('visibilitychange',()=>tick(new Date(),true));
})();
