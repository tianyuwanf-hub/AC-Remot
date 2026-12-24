"""R6 independent, reduced-order ngspice deck generator + results.
python run_spice.py [path_to_ngspice] ; run in project root. No vendor models.
All generated files are relative to the working directory. Tested with ngspice 44.2.
"""
from pathlib import Path
import subprocess,sys,csv,re,math
exe=str(Path(sys.argv[1]).resolve()) if len(sys.argv)>1 else 'ngspice'
base=Path("spice");base.mkdir(exist_ok=True)
summary=[]
def sim(name,desc,core,step,stop,signals,meas):
 deck=(f"R6 {name}: {desc}\n"+core+f"""
.options method=gear reltol=1e-5
.tran {step} {stop} 0 {step}
.control
set wr_singlescale
set wr_vecnames
run
wrdata {name}.dat {signals}
{meas}
quit
.endc
.end
""")
 (base/(name+".cir")).write_text(deck)
 r=subprocess.run([exe,"-n","-b",name+".cir"],cwd=base,capture_output=True,text=True)
 log=r.stdout+r.stderr
 (base/(name+".log")).write_text(log)
 if r.returncode or re.search(r'error|failed|aborted',log,re.I):raise RuntimeError(log[-2000:])
 vals=re.findall(r'^([a-z][a-z0-9_]*)\s*=\s*([-+0-9.eE]+)',log,re.M)
 assert len(vals)==meas.count('meas tran'),(name,vals,log)
 print(name,*[k+"="+v for k,v in vals]);summary.extend([[name,k,v] for k,v in vals])
 raw=(base/(name+".dat")).read_text().strip().splitlines()
 with (base/(name+'.csv')).open('w',newline='') as f:
  w=csv.writer(f);w.writerow(raw[0].split());stride=max(1,len(raw)//900)
  for l in raw[1::stride]:w.writerow(l.split())
 (base/(name+".dat")).unlink()
# Short test of an already-running system. U10 approximated by a soft comparator with 5 us RC,
# positive feedback as drawn. No semiconductor SPICE models, no startup emulation.
for n,v,r in [('ok',3.50,.34),('low',3.20,.34),('cold',3.20,.50),('edge',3.25,.20)]:
 sim('bat_'+n,'input sag, IR overlap, hysteretic shutdown',f"""
Vbat bat 0 pwl(0 3.85 100u 3.85 250u {v})
Rpath bat sys {r}
Csys sys 0 60u
R30 sys sense 499k
R31 sense 0 316k
R32 en sense 2.87meg
Bcmp cmd 0 v=v(sys)*(1+tanh(3000*(v(sense)-1.242)))/2
Rdelay cmd en 1k
Cdelay en 0 5n
Vload req 0 pwl(0 0.25 500u 0.25 501u 0.770 2500u 0.770 2501u 0.25)
Vir ir 0 pulse(0 0.095 501u 20n 20n 8.75u 26.315789u 76)
Bpower sys 0 i=3.55*(v(req)+v(ir))/0.80/max(v(sys),1.5)*(1+tanh(12*(v(en)-1.2)))/2
Bamp amps 0 v=-i(Vbat)
""","100n","3m","v(sys) v(en) v(amps) v(ir)","""meas tran minsys_v min v(sys) from=0.5m to=3m
meas tran maxpack_a max v(amps) from=0.5m to=3m
meas tran final_en_v find v(en) at=2.95m""")
# Unplug after supply at 4.33 V. Fixed dead-time starts at calculated Vbat - 40mV crossing.
# Idealized internal BATFET switches on then; 60uF net local storage; U10 not active in this test.
for n,v,delay in [('fast',3.5,5),('slow',3.5,35),('weak',3.2,20)]:
 t=100+60*(4.33**2-(v-.04)**2)/(2*3.8384375)+delay
 sim('swap_'+n,'source removal, post-threshold FET delay',f"""
Vmain in 0 4.33
Vbat bat 0 {v}
Vusb us 0 pwl(0 1 100u 1 100.02u 0)
Vgate g 0 pwl(0 0 {t}u 0 {t+.02}u 1)
Smain in sys us 0 sw1
.model sw1 sw(ron=.001 roff=1e9 vt=.5 vh=.01)
Spack bat sys g 0 sw2
.model sw2 sw(ron=.34 roff=1e9 vt=.5 vh=.01)
Csys sys 0 60u
Bload sys 0 i=3.8384375/max(v(sys),1.5)
""","100n","400u","v(sys) v(g) v(us)","meas tran minsys_v min v(sys) from=100u to=400u")
# Illustrate the output before feedback recovers. ESR plus route = 20m; no loop recovery assumed.
for n,c,lag,v,sgn in [('target',157.5,10,3.233,1),('fall',120,10,3.233,1),('badcap',60,15,3.233,1),('release',120,10,3.367,-1)]:
 sim('rail_'+n,'uncompensated charge window',f"""
Vinit ref 0 {v}
Rhold ref cap 1meg
Cout cap 0 {c}u
Rtrace cap out {15 if n=='target' else 20}m
Istep out 0 pulse(0 {sgn*.865} 1u 10n 10n {lag}u 1m)
""","10n","20u","v(out) v(cap)","""meas tran vmin min v(out)
meas tran vmax max v(out)""")
# Inrush before/after CC. Downstream charging is mirrored as current only,
# no system load before ramp completion. Seconds compressed to omit cable-attach debounce.
for name,tr,cs,td in [('ref',1000,5.7,1492),('fast',100,6.84,746)]:
 sim('usb_'+name,'front capacitor and sloped ADP, no buck start',f"""
Vsrc src 0 pwl(0 0 {tr}u 5)
Rusb src bus .1
Cfront bus 0 {cs}u
Vshape adp 0 pwl(0 0 2000u 0 {2000+td}u 5)
Cpost adp 0 14.4u
Fmirror 0 bus Vshape 1
Bamp amps 0 v=-i(Vsrc)
""","0.5u","4m","v(bus) v(adp) v(amps)","""meas tran attach_a max v(amps) from=0 to=1.7m
meas tran q_c integ v(amps) from=0 to=1.7m
meas tran post_a max v(amps) from=2m to=4m""")
# CC downgrade at 1ms. Test delay is an assumed parameter, not the TUSB320 specification.
for name,td,ilow in [('mid',20,1.311),('default',20,.010),('late',61,1.311)]:
 sim('cc_'+name,'downgrade response envelope',f"""
Vsrc src 0 5
Rwire src bus .1
Cfront bus 0 5.7u
Ireq bus 0 pwl(0 2.491 {td+1}m 2.491 {td+1.3}m {ilow})
Bamp amps 0 v=-i(Vsrc)
""","10u","64m","v(bus) v(amps)","meas tran i_at_limit_a find v(amps) at=61m")
# ADC divider, worst high ratio, pF sample placeholder, two switches.
# Off leakage and powered-down pull paths are treated separately in the report.
sim('adc','4.24V step, 47k divider, 100nF, idealized 10pF input',"""
Vpack bat 0 pwl(0 0 1u 4.24)
R34 bat div 46953
R35 div 0 47047
C35 div 0 100n
Ven en 0 pwl(0 0 20m 0 20.001m 3.3 28m 3.3 28.001m 0)
S1 div mid en 0 path
S4 mid adc en 0 path
.model path sw(ron=4.5 roff=1e10 vt=.9 vh=.1)
Cinput adc 0 10p
Rleak adc 0 100meg
Rmid mid 0 1gig
""","2u","30m","v(div) v(adc) v(en)","""meas tran div10_v find v(div) at=10m
meas tran adc25_v find v(adc) at=25m""")
# R9, C15 and internal selector pulls, delay compressed to 1ms. Measure RC after release.
sim('enable','release after supervisor, capacitor and leakage',"""
Vrail vcc 0 3.3
Vopen active 0 pwl(0 1 1m 1 1.00001m 0)
Sreset en 0 active 0 rst
.model rst sw(ron=15 roff=1e10 vt=.5 vh=.01)
R9 vcc en 10k
C15 en 0 1n
Rsel en 0 2meg
""","100n","1.1m","v(en) v(active)","meas tran en75_s when v(en)=2.475 rise=1")
# Isolated port residual discharge from a finite capacitor when source falls.
# Compare different OFF delays into 1-ohm discharge path, NOT a switch model.
for delay in [10,100]:
 sim('rev_'+str(delay),'switch opening after forced port discharge',f"""
Vsource src 0 pwl(0 5 100u 5 101u 0)
Rw src bus 1
Cfront bus 0 5.7u
Vgate gate 0 pwl(0 1 {100+delay}u 1 {100.1+delay}u 0)
S3 bus nx gate 0 pass
.model pass sw(ron=.024 roff=450k vt=.5 vh=.01)
Vmon adp nx 0
Cdown adp 0 2.2u
Brev rev 0 v=i(Vmon)
""","50n","300u","v(bus) v(adp) v(rev)","""meas tran rev_a max v(rev) from=100u to=300u
meas tran rev_c integ v(rev) from=100u to=300u""")
for key,r,c in [('old',4747,150),('new',2222,150),('long',2222,220)]:
 sim('i2c_'+key,'worst pull-up tolerance, open-drain release',f"""
V3 vcc 0 3.3
Rpull vcc bus {r}
Ctotal bus 0 {c}p
Vdrive drive 0 pwl(0 1 100n 1 100.05n 0)
Sod bus 0 drive 0 od
.model od sw(ron=10 roff=1e11 vt=.5 vh=.01)
""","1n","2u","v(bus)","meas tran rise_s trig v(bus) val=0.99 rise=1 targ v(bus) val=2.31 rise=1")
# U14 independently swept 10-90% linear ramp under an ideal actuator.
for n,t,c in [('typ',9.339,475),('fast',4.6695,475),('light',9.339,157.5),('panel',4.6695,600)]:
 sim('slew_'+n,'imposed voltage ramp, 100mA preboot demand modelled as 33 ohm',f"""
Vramp v3 0 pwl(0 0 1m 0 {1+t/.80}m 3.3)
Cbulk v3 0 {c}u
Rboot v3 0 33
Bamp amps 0 v=-i(Vramp)
""",'1u','16m','v(v3) v(amps)',"""meas tran isum_a max v(amps)
meas tran v_release_s when v(v3)=3.189 rise=1""")
with open('spice_summary.csv' ,'w',newline='') as f:
 w=csv.writer(f);w.writerow(['test','metric','value_SI']);w.writerows(summary)

