"""R6 standalone budget and lumped input transient. Run with Python 3, no -O.
This is NOT a cell, converter-loop or USB-compliance model.
All voltages in V, resistance in ohms, time in s. Current units labelled below.
"""
from xml.etree import ElementTree as ET
from math import sqrt
import csv,sys
root=ET.parse(sys.argv[1] if len(sys.argv)>1 else 'R6.xml')
parts={v.get('ref'):v.findtext('value') for v in root.findall('components/comp')}
net={p.get('ref')+'.'+p.get('pin'):e.get('name') for e in root.findall('nets/net') for p in e}
def same(*pins):
 assert len(set(net[p] for p in pins))==1,pins
def check(n,pins):
 for p in pins.split():assert net[p]==n,(p,net[p],n)
from math import log
from itertools import product
check('V3V3','C39.1 C40.1 C41.1');check('SYS','C42.1');check('GND','U4.13 U7.3 U6.2 Q1.2 Q3.2 R18.2 R21.2 U9.2 U9.3 U9.25 R26.2')
check('ADP','U3.9 U3.10 U9.21 U9.4 R23.1 R28.1')
check('CHG_OFF','U9.24 U9.9 R23.2 R26.1')
assert root.find("components/comp[@ref='R26']/property[@name='dnp']") is None
check('CC_3A','U7.4 Q3.1');check('ILIM','U9.15 R3.1 R27.1')
check('PACK','U9.11 U9.12 J2.1 R34.1')
check('SYS','U9.13 U9.14 U4.10 U4.11 U10.6 C5.1 C7.1 C8.1')
check('RUN_3V3','U10.1 U4.12 R32.2')
same('U4.4','U4.5','U4.3','U14.1','U14.2','U14.3','U14.8','TP12.1','C10.1','C11.1')
same('R39.2','R40.1','U14.4');same('C45.1','U14.6')
check('V3V3','U14.9 U14.10 C43.1 C44.1 J4.1 U5.1 U6.5 R22.1 R19.1 R9.1 R10.1 R11.1 R12.1 R15.1 R16.1 R17.1 R24.1 U11.8')
check('BL_PWM','J4.8 U5.15 R18.1')
check('BAT_SENSE','U5.3 U12.11')
check('MEAS_EN','U12.1 U11.5 R33.1')
same('U12.2','R34.2','R35.1','C35.1','TP8.1');same('U12.3','U12.12')
check('CHIP_EN','U5.2 U12.4 U12.10 U12.13 U13.2');check('PG_N','U9.7 U11.1');check('CHG_N','U9.8 U11.2 D5.1')
same('R22.2','U8.3');same('R24.2','D5.2');same('U9.5','R25.1')
same('Q1.3','D4.1');same('D4.2','R19.2')
assert parts['U8']=='TSOP38238' and parts['U4']=='TPS63021'
print('Static topology matches R6: PS enabled, TFT and RX always fed, CHG LED from V3V3, R26 populated.')
def ohms(n):
 s=parts['R'+str(n)].split()[0];return float(s[:-1])*{'R':1,'k':1000,'M':1e6}[s[-1]]
def par(r,s):return r*s/(r+s)
alt=330.; peak=.865*3.55/.8
print('IR mA nominal/max',1950/ohms(19),3550/(ohms(19)*.99))
print('U4 input need W',peak)
limits=[]
for r in [ohms(3),par(ohms(3),ohms(27))]:
 limits.append((238/(r*1.01+.1),251/r,264/(r*.99)))
 print('IN min/typ/max A, approx +0.1 ohm low-side allowance for min',*limits[-1])
dpm=[v*(1+ohms(28)*a/ohms(29)/b) for v,a,b in [(1.18,.999,1.001),(1.2,1,1),(1.22,1.001,.999)]]
print('DPM V',*dpm)
with open('charge.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['ISET_ohms','Ichg_A','ADP_V','Psys_W','Iin_U9_A','margin_3A_CC_vs_ILIMmin_A','margin_1v5A_CC_vs_ILIMmin_A','estimated_min_ADP_for_duty_V'])
 for r in (487.,ohms(25),alt):
  tol=.005 if r==ohms(25) else .01
  lo,mid,hi=450/(r*(1+tol)),490/r,540/(r*(1-tol))
  for cap,tail,k in [(5,.1,.10),(5.25,.15,.08),(5.25,.20,.08)]:
   print("timer corner R,Ah,tail,term,slow_h,margin_h",r,cap,tail,k,(h:=cap/lo*(1-tail+tail*log(1/k)/(1-k))),5.4-h)
  print('R25, CC min/typ/max A',r,lo,mid,hi)
  print('CC only 5Ah/typ, 90% CC + exp tail hours at hi/typ/lo',5/mid,*[5/i*(.9+.1*log(10)/.9) for i in [hi,mid,lo]])
  for i in (mid,hi):
   sys=4.2+i*.07
   for pin in (4.60,4.75,5.0):
    for p in (.05,.94,peak):
     ii=(p+sys*i)/(.88*pin)+.015
     vmin=(sys+(p/sys+i)*.135+ii*.08)/.95
     row=[r,i,pin,p,ii,limits[1][0]-ii,limits[0][0]-ii,vmin]
     w.writerow(row)
     if pin==4.75 and i==mid:print('budget R/A/V/W/Iin/margins/duty',*map(lambda x:round(x,4),row))
  for i in [mid,hi]:
   heat=(3.82-2.9)*i+(3.82*i+peak)*(1/.88-1)+.015*5
   print('3V transition conservative thermal example: I, W, deltaK',i,heat,heat*32.6)
print('Counterexample, reduced bulk: step 0 to .865A / 10us / 120uF + 20mOhm',.865*(10/120+.020))
def uv(a,b,f,ref,swing):
 th=ref*(1+a/b+a/f)
 return th-swing*a/f,(th+swing*a/f)/(1+a/f)
print('rise/fall ideal',uv(ohms(30),ohms(31),ohms(32),1.242,0))
sweep=[uv(ohms(30)*a,ohms(31)*b,ohms(32)*f,v,delta) for a,b,f in product([.999,1.001],repeat=3) for v in (1.223-.017,1.260+.017) for delta in (0,.2)]
print('screen only UVLO corners',[(min(col),max(col)) for col in zip(*sweep)])
print("New I2C tr at 150pF",.8473*ohms(15)*1.01*150e-12,"s; worst I",3.6/(ohms(15)*.99))
print("Target rail excursion V",.865*(10/157.5+.015))
print("3V3 supervision threshold min/max/release_max",3.08*.98,3.08*1.02,3.08*1.02*1.015)
print("Inductor energy at 6/6.5A microjoules",.5*1.5*6**2,.5*2.2*6.5**2)
print("U9 SW load max and L2 ripple",peak/3.4+540/(365*.995),5.5/(4*1.76*1.35))
print("U4 2.50V average / ripple screening",peak/2.5,2.5*(1-2.5/3.55)/(1.05*2.2))
print("D4 cooling and R19 DC short W",(.05*1.35)/3,3.6**2/(39*.99))
print('ADC V max at 4.24V',4.24*1.001/2,'tau s',par(ohms(34),ohms(35))*1e-7,'divider uA',4.20e6/(ohms(34)+ohms(35)))
# Explicit assumed allowances in uA, not guaranteed leakage or typical characterization.
# U4, U9 placeholder (high impedance spec 55uA only at matching IUSB mode),
# U10, UVLO divider, pack protector, permanent divider, sample gate (20ms/min)
iq_in=(25+60+3.1+5+5+3.7e6/(ohms(34)+ohms(35))+.6)/1000
out_base=.019+3300/187000+.005+.350+.002+.003+.037+.001+.003 # mA; converter, TSOP, SHT, U11, U12, U13, SEL
ir_mean=50/3 # mA during a 0.1s command, intentionally no frame gaps
display_on=570/3.3 # mA converted from 0.57W, not a measured current
def pack(load,eff,v=3.7,r=.34):
 p=3.3*load/1000/eff
 return 1000*(v-sqrt(v*v-4*r*p))/(2*r)+iq_in
def day(wifi,tft,events=10,seconds=30,overhead=.50,idle_eff=.85):
 t=events*seconds; ir=events*.1
 idle=pack(out_base+wifi+overhead+tft,idle_eff)
 active=pack(80+display_on+out_base,.90)
 send=pack(80+display_on+out_base+ir_mean,.90)
 mean=(idle*(86400-t)+active*(t-ir)+send*ir)/86400
 return [idle,mean,mean*24,2500*.85/(24*mean),5000*.85/(24*mean)]
with open('runtime.csv','w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f); w.writerow(['情景','操作间电池电流 mA','平均电池电流 mA','每天 mAh','2500 mAh 天','5000 mAh 天'])
 for name,args in [('自动浅睡 DTIM3 + 屏休眠',(.62,.3)),('自动浅睡 DTIM1 + 屏休眠',(1.4,.3)),('自动浅睡 DTIM3 + 只灭背光',(.62,5)),('调制解调器睡眠和降频 DTIM3',(10.71,.3)),('调制解调器睡眠 DTIM3',(20.82,.3)),('常亮 + 主控浅睡 DTIM3 (85% 待机效率)',(.62,display_on)),('常亮 + 主控持续 80 mA (90% 效率)',(80,display_on,10,30,0,.90)),('每天操作 30 次各 60 秒',(.62,.3,30,60)),('残余屏耗 1 mA',(.62,1)),('应用额外 3 mA',(.62,.3,10,30,3)),('零次操作',(.62,.3,0,0))]:
  row=[name]+[round(x,3) for x in day(*args)]
  print(*row);w.writerow(row)
ideal=(570+80*3.3)/(3.7*.90)
print('Continuous 80 mA + 0.57 W only, R=0 and 90% efficiency, mA, hours at 2500 and 5000 mAh',ideal,2500*.85/ideal,5000*.85/ideal)
# Unclamped stress trace, intentionally does not model the shutdown of U10.
# Source Thevenin + lumped C at U4 VIN. Explicit Euler, 0.1 us step.
# Ideal constant power at each step (pessimistic no output-side buffering).
# Source current limit / protection / control dynamics / ESR and ESL not included.
def trace(voc,r,c,dt=1e-7):
 p0=.25*3.55/.80
 v=(voc+sqrt(voc**2-4*r*p0))/2
 lo=v;hi=0; samples=[]
 for k in range(round(.003/dt)):
  t=k*dt
  ir=t>=.0005 and t<.0025 and (t-.0005)*38000%1<1/3
  iout=.25 if t<.0005 or t>=.0025 else .770+(.095 if ir else 0)
  src=(voc-v)/r
  v+=dt/c*(src-(iout*3.55/.80)/v)
  lo=min(v,lo);hi=max(hi,src)
  if k%10==0:samples.append([round(t*1e6,3),round(v,5),round(src,5),iout])
 return lo,hi,samples
with open('transient.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['Voc_V','R_ohm','C_uF','time_us','U4_in_V','pack_A','out_A'])
 for voc,r,c in [(3.7,.34,60),(3.5,.34,60),(3.25,.2,60),(3.2,.34,60),(3.2,.5,60)]:
  lo,hi,s=trace(voc,r,c*1e-6)
  ref=trace(voc,r,c*1e-6,5e-8)
  assert abs(lo-ref[0])<.002 and abs(hi-ref[1])<.005
  print('Thevenin test Voc/R/CuF/minV/maxA',voc,r,c,round(lo,4),round(hi,4))
  w.writerows([[voc,r,c]+x for x in s])



