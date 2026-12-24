"""Supplement to ERC: independently check collinear wire overlap and two-pin bypass."""
import re,glob
from decimal import Decimal as D
def parse(s):
 stack=[[]]
 for t in re.findall(r'"(?:[^"\\]|\\.)*"|[^\s()"]+|[()]',s):
  if t=='(':
   a=[];stack[-1].append(a);stack.append(a)
  elif t==')':stack.pop()
  else:stack[-1].append(t)
 return stack[0][0]
def els(a,k):return [x for x in a if isinstance(x,list) and x[0]==k]
def el(a,k):return els(a,k)[0]
def xy(a):return tuple(map(D,a[1:3]))
def segment(p,q):
 a,b=p;c,d=q
 assert (a==c)!=(b==d)
 return ('V',a,min(b,d),max(b,d)) if a==c else ('H',b,min(a,c),max(a,c))
def overlap(x,y):return x[:2]==y[:2] and min(x[3],y[3])>max(x[2],y[2])
def check(f):
 a=parse(open(f,encoding='utf8').read());w=[]
 for z in els(a,'wire'):
  seg=segment(*map(xy,els(el(z,'pts'),'xy')))
  assert all(not overlap(seg,r) for r in w),(f,seg)
  w.append(seg)
 syms={s[1]:s for s in els(el(a,'lib_symbols'),'symbol')}
 n=0
 for s in els(a,'symbol'):
  u=syms[el(s,'lib_id')[1]]
  pins=[p for v in els(u,'symbol') for p in els(v,'pin')]
  if len(pins)!=2:continue
  x,y=xy(el(s,'at'));angle=int(el(s,'at')[3])
  def abspos(p):
   dx,dy=xy(el(p,'at'))
   for i in range(angle//90):dx,dy=-dy,dx
   return x+dx,y-dy
  seg=segment(*map(abspos,pins))
  assert all(not overlap(seg,r) for r in w),(f,s[1],seg)
  n+=1
 print(f,len(w),'wires;',n,'two-pin symbols: no overlapping wire segments.')
files=sorted(glob.glob('*.kicad_sch'));assert len(files)==8
for f in files:check(f)



