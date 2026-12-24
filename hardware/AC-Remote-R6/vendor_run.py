from pathlib import Path
import subprocess,os,sys,hashlib,zipfile,csv,concurrent.futures,shutil,re
folder=Path('vendor');folder.mkdir(exist_ok=True)
exe=Path(sys.argv[1] if len(sys.argv)>1 else shutil.which('ngspice')).resolve()
archive=Path('slim141a.zip')
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='73c9f6635342d9c874af4b0448433258f7500b12c0845d52308d3ef60e30e895'
with zipfile.ZipFile(archive) as z:
 lib=z.read(next(n for n in z.namelist() if n.endswith('TRANS.lib')))
assert hashlib.sha256(lib).hexdigest()=='1e1d7803adbe2813fac71ee434ceaa4bcd319ec436d6a5e25b9f93414c8081a0'
assert lib.count(b'PARAMS: PARAMS:')==1
(folder/'temp.lib').write_bytes(lib.replace(b'PARAMS: PARAMS:',b'PARAMS:'))
cmlist=sorted((exe.parent.parent/'lib/x86_64-linux-gnu/ngspice').glob('*.cm'))
if not cmlist: raise SystemExit('Need Debian ngspice 44.2 amd64 with .cm files as in README.')
(folder/'.spiceinit').write_text('set ngbehavior=psa\n'+''.join('codemodel '+str(p)+'\n' for p in cmlist))
(folder/'spinit').write_text('set num_threads=1\n')
os.environ['SPICE_SCRIPTS']=str(folder.resolve())
def test(arg):
 n,c,esr=arg
 deck=Path('trial.cir').read_text()
 if n!='trial':
  deck=deck.replace('3.6V','R6 test bench').replace('src 0 3.6','src 0 pwl(0 4.1 1.40m 4.1 1.43m 3.1)').replace('20u','60u').replace('66u',str(c)+'u').replace('5m\nCout',str(esr)+'m\nCout').replace('10m\nResr','12m\nResr').replace('0 33\n','0 330\nIload out 0 pwl(0 0 1.2m 0 1.201m .855 1.62m .855 1.621m 0)\n').replace('10n 1m','10n 1.8m').replace('trial.dat',n+'.dat').replace('990u','1.79m').replace('wrdata',"""meas tran startmax max v(out) from=0 to=1.2m
meas tran isrcmax max par('-i(Vsrc)') from=0 to=1.2m
meas tran ilmax max i(L1) from=0 to=1.2m
meas tran stable find v(out) at=1.199m
meas tran stepmin min v(out) from=1.2m to=1.40m
meas tran swapmin min v(out) from=1.40m to=1.62m
meas tran swapmax max v(out) from=1.40m to=1.62m
meas tran release max v(out) from=1.62m to=1.8m
wrdata""").replace("isrcmax max par('-i(Vsrc)')","isrcmin min i(Vsrc)")
 if n.startswith('stage'):
  cl={'stage_min':22,'stage_typ':36,'stage_max':61,'stage_weak':61}[n]
  deck=deck.replace('1.40','0.65').replace('1.43','0.68').replace('1.2m','0.45m').replace('1.201m','0.451m').replace('1.199m','0.449m').replace('1.62m','0.84m').replace('1.621m','0.841m').replace('1.8m','1m').replace('1.79m','0.99m').replace('1.2m','0.45m')
  deck=deck.replace('pg out out l2','pg raw raw l2').replace('Resr out c ',f"""Craw core 0 {cl}u
Rlocal raw core 6m
Rpre raw 0 187k
.ic v(core)=0 v(raw)=0 v(c)=0
* Split-window test. Isolated follower initializes bulk only. No long CT ramp represented here.
Efollow aux 0 raw 0 1
Vgate gate 0 pwl(0 0 340u 0 340.1u 1)
Bneg inv 0 v=1-v(gate)
Sinit aux out inv 0 pre
.model pre sw(ron=.001 roff=1e9 vt=.5 vh=.01)
S14 raw out gate 0 closed
.model closed sw(ron={15 if n=='stage_typ' else 30}m roff=1e9 vt=.5 vh=.01)
Resr out c """).replace('Rload out','Rload out').replace('v(out) v(vin)','v(out) v(raw) v(vin)').replace('tstart when v(out)','tstart when v(raw)').replace('startmax max v(out) from=0 to=0.45m','startmax max v(raw) from=0 to=335u').replace('from=0 to=0.45m','from=0 to=335u')
  if n=='stage_weak':deck=deck.replace('Rin src vin 20m','Rin src vin 340m').replace('4.1 0.65m 4.1 0.68m 3.1','3.6 0.65m 3.6 0.68m 3.5')
 if n.startswith('limit'):
  lim=1.15 if n=='limit15' else 2.16
  deck=Path('trial.cir').read_text().replace('src 0 3.6','src 0 3.7').replace('Rin src vin 20m',f'Bsrc src vin i=min({lim},max(0,(v(src)-v(vin))/.04))').replace('20u','67u').replace('66u','61u').replace('0 33','0 187k').replace('10n 1m','10n 330u').replace('990u','325u').replace('trial.dat',n+'.dat').replace('wrdata',"""meas tran sysmin min v(vin)
meas tran isrcmin min i(Vsrc)
meas tran ilmax max i(L1)
wrdata""")
 if n.startswith('limit'):deck=deck.replace('.options','.ic v(c)=0 v(out)=0\n.options')
 if n.startswith('fig'):
  vin={'fig21':'2.4','fig22':'4.2','fig23':'pwl(0 3.0 500u 3.0 510u 3.7 750u 3.7 760u 3.0)'}[n]
  pulse='0 0 260u 0 270u 1.5' if n=='fig23' else '0 0 260u 0 270u .5 500u .5 501u 1.5 750u 1.5 751u .5'
  deck=Path('trial.cir').read_text().replace('src 0 3.6','src 0 '+vin).replace('20m','1m').replace('Rload out 0 33','Rload out 0 1meg\nIst out 0 pwl('+pulse+')\n.ic v(out)=0 v(c)=0').replace('trial.dat',n+'.dat').replace('wrdata',"""meas tran before avg v(out) from=470u to=500u
meas tran dip min v(out) from=500u to=590u
meas tran peak max v(out) from=500u to=590u
meas tran post avg v(out) from=600u to=640u
meas tran hold avg v(out) from=715u to=750u
meas tran dip2 min v(out) from=750u to=840u
meas tran peak2 max v(out) from=750u to=840u
meas tran after avg v(out) from=850u to=890u
wrdata""")
 deck='TI SLIM141A TPS63021 / '+n+' / see source and load below'+chr(10)+deck.split(chr(10),1)[1]
 (folder/(n+'.cir')).write_text(deck)
 tmp=folder/(n+'.dat')
 if not (tmp.exists() and 'ngspice-44.2 done' in (folder/(n+'.log')).read_text()):
  with open(folder/(n+'.log'),'w') as f:
   subprocess.run([str(exe),'-b',n+'.cir'],cwd=folder,stdout=f,stderr=subprocess.STDOUT,check=True)
 log=(folder/(n+'.log')).read_text()
 assert not re.search(r'error:|failed|aborted',log,re.I),log[-700:]
 vals=re.findall(r'^([a-z][a-z0-9_]*)\s*=\s*([-+0-9.eE]+)',log,re.M)
 assert len(vals)==deck.count('meas tran'),(n,vals,log[-680:])
 print(n,vals,flush=True)
 with open(tmp) as fin,open(folder/(n+'.csv'),'w',newline='') as out:
  w=csv.writer(out);w.writerow(next(fin).split());t=0
  for line in fin:
   if float(line.split()[0])>=t:
    w.writerow(line.split());t+=.5e-6
 return [(n,c,esr,*p) for p in vals]
rows=test(('trial',66,5))
with concurrent.futures.ThreadPoolExecutor(4) as pool:
 for result in pool.map(test,[('old',90,15),('floor',157.5,15),('mid',253,6),('high',475,3),('stage_min',157.5,15),('stage_typ',253,6),('stage_max',475,3),('stage_weak',475,3),('limit15',61,5),('limit30',61,5),('fig21',66,5),('fig22',66,5),('fig23',66,5)]):rows.extend(result)
with open('vendor_summary.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['case','uF','mOhm','metric','value_SI']);w.writerows(rows)

