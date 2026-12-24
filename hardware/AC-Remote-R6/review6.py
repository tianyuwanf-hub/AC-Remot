from pathlib import Path
import os, math, csv, sys, xml.etree.ElementTree as et
from itertools import product
exec(Path('geometry.py').read_text().split('def check(f)')[0])
base=Path(sys.argv[1] if len(sys.argv)>1 else os.getenv("KICAD10_FOOTPRINT_DIR","/usr/share/kicad/footprints"))
x=et.parse('R6.xml')
def pads(r):
 name=next(c.findtext('footprint') for c in x.findall('components/comp') if c.get('ref')==r)
 a,b=name.split(':')
 p=parse((base/(a+'.pretty')/(b+'.kicad_mod')).read_text())
 return [(z[1].strip('"'),z[2],tuple(map(float,el(z,'at')[1:3])),tuple(map(float,el(z,'size')[1:3])),tuple(float(v) for v in el(z,'drill')[1:] if v!='oval') if els(z,'drill') else ()) for z in els(p,'pad')]
mapped=0
for c in x.findall('components/comp'):
 if not c.findtext('footprint'):continue
 r=c.get('ref')
 assert {z[0] for z in pads(r) if z[0]}=={a.get('pin') for a in x.findall('nets/net/node') if a.get('ref')==r},r
 mapped+=1
p=pads('J1')
assert len(p)==22 and len(set(v[2] for v in p if v[1]=='smd'))==12
g=dict(zip('A1 B12 A4 B9 B8 A5 B7 A6 A7 B6 A8 B5 B4 A9 B1 A12'.split(),[-3.2,-3.2,-2.4,-2.4,-1.75,-1.25,-.75,-.25,.25,.75,1.25,1.75,2.4,2.4,3.2,3.2]))
for name,typ,(a,b),size,dr in p:
 if typ=='smd':
  assert a==g[name] and b==-3.68 and size==(.6 if abs(a)>2 else .3,1.15)
 elif name=='SH':
  assert typ=='thru_hole' and abs(a)==4.32 and (b,size,dr) in [(-3.105,(1,2.1),(.6,1.7)),(1.075,(1,1.8),(.6,1.4))]
 else:assert typ=='np_thru_hole' and abs(a)==2.89 and b==-2.605 and dr==(.65,)
assert len([i for i in p if i[0]=='SH'])==4
assert [(n,at,dr) for n,t,at,sz,dr in pads('J2')]==[('1',(0,0),(1,)),('2',(2.5,0),(1,))]
print('Pad maps',mapped,'of',len(x.findall('components/comp')), 'J1 16 pins/12 SMT lands, 4 slots + 2 NPTH and J2 2.5mm OK')
with open('footprints.csv','w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['位号','已指定的 KiCad 封装','符号与焊盘编号'])
 for c in x.findall('components/comp'):w.writerow([c.get('ref'),c.findtext('footprint') or '待定','编号一致' if c.findtext('footprint') else '待映射'])
for bias,n in [(.70,7),(.6,3)]:print('Cap uF',n,47*.9*.85*.9*bias*n,n*47*1.10*1.15)
print('R39+40 thresholds')
for t in [(0.65,.75),(.56,.64)]:
 v=[(1+a/b)*e+a*i for a,b,e,i in product([138600,141400],[46530,47470],t,[-1e-7,1e-7])]
 print(min(v),max(v))
print('hot L2 uH, DCR mOhm, Imean, ripple, Ipeak, copper loss W')
dcr=.0103*(1+.00393*75)
im=3.8384375/3.4+540/(365*.995);ripple=5.5/(4*1.76*1.35)
print(2.06*.90*.95,dcr*1000,im,ripple,im+ripple/2,(im**2+ripple**2/12)*dcr)
print('ramp ms, load A, switch pulse energy mJ',.8*3.3*3.52,475e-6/.00352+.1,475e-6*3.3**2/2*1e3)
print('charge acceptance subset')
with open('timer.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['R25_ohm','capacity_Ah','tail_fraction','end_fraction','Imin_A','Imax_A','h_base','equiv_extra_h','h_total','margin_to_5.4h','screen'])
 for R,Q,fv,k,extra in product([365,332,390],[5,5.1,5.25],[.10,.15,.20],[.08,.10],[0,.2,.5]):
  lo=450/(R*1.005);hi=540/(R*.995)
  h=Q/lo*(1-fv+fv*math.log(1/k)/(1-k))
  z=[R,Q,fv,k,lo,hi,h,extra,h+extra,5.4-h-extra,'ok' if h+extra<=5.1 and hi<=1.50 else 'hold']
  w.writerow(z)
  if fv==.1 and Q==5.1 and k==.08 and extra==.2:print(z)
print('V3V3 min in charge-only window',3.233-.865*(10/157.5+.015))
print('Estimated steady at full current and 30mOhm + 15mOhm total path',3.233-.865*(.03+.015))
print('Inrush per USB class. These are SYS equivalents only, no U9 dynamics.')
for i in (1.149,2.19):print((i-.015)*4.49*.84/3.7)

