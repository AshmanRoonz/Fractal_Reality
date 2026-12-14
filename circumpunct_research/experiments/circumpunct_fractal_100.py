import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,json,hashlib
from pathlib import Path
P=Path(__file__).parent; N=1024; W=512; STEP=32; MIN=24
MODES=['single','fixed1','fixed4','threshold','quadratic']; CASES=['standard','high_noise','xor']
def coeff(b,p,case):
 if p in (0,2):return np.full(len(b),.8)
 if case=='xor':return np.where(b[:,0]^b[:,1],1.7,-1.7)
 if p==1:return np.where(b[:,0]==0,-1.4,np.where(b[:,1]==0,.35,np.where(b[:,2]==0,1.6,3.3)))
 return np.where(b[:,1]==0,1.7,np.where(b[:,3]==0,-.4,np.where(b[:,0]==0,-1.8,-3.4)))
def world(seed,case):
 r=np.random.default_rng(seed); b=r.integers(0,2,(4*N,4));x=r.normal(size=4*N);s=np.concatenate([coeff(b[j*N:(j+1)*N],j,case) for j in range(4)]);y=s*x+.15+(.8 if case=='high_noise' else .25)*r.normal(size=len(x));return b,x,y
def fit(x,y):
 return np.linalg.solve(np.array([[len(x)+.1,x.sum()],[x.sum(),x@x+.1]]),np.array([y.sum(),x@y]))
def err(m,x,y):return np.sum((m[0]+m[1]*x-y)**2)
class Node:
 def __init__(self,m,n,path):self.m=m;self.n=n;self.path=path;self.f=None;self.ch=[]
 def pred(self,b,x):
  if self.f is None:return self.m[0]+self.m[1]*x
  out=np.empty(len(x))
  for j,k in enumerate(self.ch):
   mask=b[:,self.f]==j;out[mask]=k.pred(b[mask],x[mask])
  return out
 def missing(self,b,x):
  if self.f is None:return self.m[0]+self.m[1]*x
  if b[self.f]>=0:return self.ch[b[self.f]].missing(b,x)
  return sum(k.n*k.missing(b,x) for k in self.ch)/self.n
 def stats(self):
  if self.f is None:return 1,len(self.path),set()
  a,b=[k.stats() for k in self.ch];return a[0]+b[0],max(a[1],b[1]),{(self.path,self.f)}|a[2]|b[2]
 def asdict(self):return dict(n=self.n,model=self.m.tolist(),feature=self.f,children=[k.asdict() for k in self.ch])
def build(b,x,y,mode,states,old,ds,path=(),avail=(0,1,2,3)):
 node=Node(fit(x,y),len(x),path)
 if not avail or mode=='single' or (mode=='fixed1' and path) or len(x)<2*MIN:return node
 if mode.startswith('fixed'):f=avail[0]
 else:
  cut=int(.7*len(x));bt,bv=b[:cut],b[cut:];xt,xv=x[:cut],x[cut:];yt,yv=y[:cut],y[cut:]
  if len(yv)<12:return node
  e0=err(fit(xt,yt),xv,yv)/len(yv);best=None
  for f in avail:
   tm=[bt[:,f]==j for j in (0,1)];vm=[bv[:,f]==j for j in (0,1)]
   if min(map(np.sum,tm))<MIN or min(map(np.sum,vm))<6:continue
   ms=[fit(xt[m],yt[m]) for m in tm];et=sum(err(m,xt[k],yt[k]) for m,k in zip(ms,tm));ev=sum(err(m,xv[k],yv[k]) for m,k in zip(ms,vm))/len(yv)
   if best is None or et<best[0]:best=(et,f,ev)
  if best is None:return node
  _,f,e1=best;gain=float(e0-e1);key=(path,f);was=key in old;c=float(np.clip(-.75-.5*(gain-.055),-1.12,-.4));z=states.get(key,0.);orbit=[]
  for _ in range(48):z=z*z+c;orbit.append(z)
  states[key]=z;amp=abs(np.mean(orbit[-16::2])-np.mean(orbit[-15::2]))/2
  active=amp>(.055 if was else .10) if mode=='quadratic' else gain>(.06105 if was else .075)
  ds.append(dict(path=path,feature=int(f),gain=gain,c=c,amplitude=float(amp),active=bool(active)))
  if not active:return node
 node.f=int(f)
 for j in (0,1):
  m=b[:,f]==j;node.ch.append(build(b[m],x[m],y[m],mode,states,old,ds,path+((int(f),j),),tuple(k for k in avail if k!=f)))
 return node
def run(b,x,y,mode,case,seed,trace=False):
 states={};old=set();errs=[];counts=[];depths=[];switches=0;hist=[];prev='0'*64;events=[];missing=None
 for t in range(0,len(x),STEP):
  start=max(0,t-W);ds=[];node=build(b[start:t],x[start:t],y[start:t],mode,states,old,ds);n,d,keys=node.stats();switches+=len(keys^old);old=keys
  states={k:v for k,v in states.items() if k in {(q['path'],q['feature']) for q in ds}}
  pred=node.pred(b[t:t+STEP],x[t:t+STEP]);errs.extend((pred-y[t:t+STEP])**2);counts.extend([n]*len(pred));depths.extend([d]*len(pred))
  if trace:
   if t%128==0 or t in (N-STEP,2*N-STEP,3*N-STEP,4*N-STEP):events.append(dict(t=t,leaves=n,depth=d,tree=node.asdict(),decisions=ds))
   for j,p in enumerate(pred):
    h=dict(t=t+j,prediction=float(p),observed=float(y[t+j]),leaves=n,depth=d,previous=prev);prev=hashlib.sha256(json.dumps(h,sort_keys=True).encode()).hexdigest();h['hash']=prev;hist.append(h)
  if t==2*N-STEP:
   r=np.random.default_rng(seed+800000);bb=r.integers(0,2,(512,4));xx=r.normal(size=512);masked=bb.copy()
   for row in masked:row[r.choice(4,2,replace=False)]=-1
   truth=.15+coeff(bb,1,case)*xx;pp=np.array([node.missing(k,v) for k,v in zip(masked,xx)]);local=node.m[0]+node.m[1]*xx;allb=np.array([[i>>j&1 for j in range(4)] for i in range(16)])
   oracle=np.array([.15+v*np.mean(coeff(allb[np.all((k==-1)|(allb==k),axis=1)],1,case)) for k,v in zip(masked,xx)])
   missing=dict(mse=float(np.mean((pp-truth)**2)),local_mse=float(np.mean((local-truth)**2)),oracle_mse=float(np.mean((oracle-truth)**2)),conditional_mse=float(np.mean((pp-oracle)**2)))
 e=np.array(errs);out=dict(mse=float(e[W:].mean()),leaves=float(np.mean(counts[W:])),switches=switches,missing=missing,phases=[])
 for j in range(4):
  sl=slice((j+1)*N-384,(j+1)*N);out['phases'].append(dict(mse=float(e[sl].mean()),leaves=float(np.mean(counts[sl])),depth=float(np.mean(depths[sl])),early_mse=float(e[j*N:j*N+384].mean())))
 if trace:
  p='0'*64
  for h in hist:
   assert h['previous']==p and hashlib.sha256(json.dumps({k:v for k,v in h.items() if k!='hash'},sort_keys=True).encode()).hexdigest()==h['hash'];p=h['hash']
  return out,dict(history_valid=True,history=hist,structures=events)
 return out,None
def avg(rs):
 a=rs[0]
 if isinstance(a,dict):return {k:avg([r[k] for r in rs]) for k in a}
 if isinstance(a,list):return [avg([r[j] for r in rs]) for j in range(len(a))]
 return float(np.mean(rs))
if __name__=='__main__':
 result={};example=None
 for case in CASES:
  trials=[]
  for seed in range(10000,10016):
   b,x,y=world(seed,case);trial={}
   for m in MODES:
    trial[m],tr=run(b,x,y,m,case,seed,trace=(case=='standard' and seed==10000 and m=='quadratic'))
    if tr:example=tr
   trials.append(trial)
  result[case]=dict(primary=avg(trials[:12]),replication=avg(trials[12:]),per_seed=trials)
  for m,v in result[case]['primary'].items():print(case,m,'mse',round(v['mse'],3),'leaves',round(v['leaves'],2),'switches',round(v['switches'],1),'phases',[(round(q['mse'],3),round(q['leaves'],2),round(q['depth'],2)) for q in v['phases']],'missing',v['missing'],flush=True)
 (P/'circumpunct_fractal_100_results.json').write_text(json.dumps(result,indent=2));(P/'circumpunct_fractal_100_trace.json').write_text(json.dumps(example,indent=2))
