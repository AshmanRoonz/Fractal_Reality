"""Integrated prototype: recursive hypotheses, calibrated surface, phase-coded delayed responses.
Synthetic regression experiment. Requires NumPy and Experiment 100 (world, fit, avg).
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np, json, hashlib, itertools
from pathlib import Path
from circumpunct_fractal_100 import world,fit,avg
P=Path(__file__).parent; N=1024; W=512; STEP=64; MIN=16
MODES=['single','fixed4','greedy_wave','integrated_direct','integrated_wave']
CASES=['standard','xor','high_noise','shared_corruption']
class Surface:
 def __init__(self,r):
  self.ids=[np.array([0,1,2]),np.array([1,2,3])];self.params=[]
  cal=r.integers(0,2,(512,4))*2-1
  for ids in self.ids:
   A=r.normal(size=(3,9));A/=np.linalg.norm(A,axis=1)[:,None]
   H=np.c_[np.tanh(cal[:,ids]@A)+.04*r.normal(size=(len(cal),9)),np.ones(len(cal))]
   D=np.linalg.solve(H.T@H+.1*np.eye(10),H.T@cal[:,ids]);rel=1/(np.mean((H@D-cal[:,ids])**2,axis=0)+.01);self.params.append((A,D,rel))
 def observe(self,b,r):
  return [np.c_[np.tanh((b[:,ids]*2-1)@A)+.12*r.normal(size=(len(b),9)),np.ones(len(b))]@D for ids,(A,D,rel) in zip(self.ids,self.params)]
 def fuse(self,p,available):
  s=np.zeros((len(p[0]),4));w=s.copy()
  for ids,(_,_,rel),h,ok in zip(self.ids,self.params,p,available.T):
   s[:,ids]+=h*rel*ok[:,None];w[:,ids]+=rel*ok[:,None]
  w[:,1:3]*=~((np.abs(p[0][:,1:]-p[1][:,:2])>1.2)&available.all(1)[:,None]);z=s/np.maximum(w,1e-12)
  return np.where((w>0)&(np.abs(z)>.25),(z>0).astype(int),-1)
class Node:
 def __init__(self,x,y,path):self.m=fit(x,y);self.n=len(y);self.path=path;self.f=None;self.ch=[]
 def leaves(self):return [self] if self.f is None else self.ch[0].leaves()+self.ch[1].leaves()
 def keys(self):return set() if self.f is None else {(self.path,self.f)}|self.ch[0].keys()|self.ch[1].keys()
 def asdict(self):return dict(path=self.path,n=self.n,model=self.m.tolist(),feature=self.f,children=[q.asdict() for q in self.ch])
def predict_partition(b,x,y,bv,xv,fs):
 if not fs:
  a=fit(x,y);return a[0]+a[1]*xv
 p=np.empty(len(xv));a=sum(b[:,f]*(1<<i) for i,f in enumerate(fs));v=sum(bv[:,f]*(1<<i) for i,f in enumerate(fs))
 for k in range(2**len(fs)):
  m=a==k;q=v==k
  if m.sum()<MIN or q.sum()<3:return None
  h=fit(x[m],y[m]);p[q]=h[0]+h[1]*xv[q]
 return p
def build(b,x,y,mode,states,old,log,path=(),avail=(0,1,2,3),forced=()):
 node=Node(x,y,path)
 if not avail or mode=='single' or len(y)<2*MIN:return node
 if mode=='fixed4':f=avail[0];follow=()
 elif forced:f=forced[0];follow=forced[1:]
 else:
  cut=int(.7*len(y));bt,bv=b[:cut],b[cut:];xt,xv=x[:cut],x[cut:];yt,yv=y[:cut],y[cut:];ic=int(.75*len(yt))
  if len(yv)<12:return node
  base=np.mean((predict_partition(bt,xt,yt,bv,xv,())-yv)**2);cand=[]
  for d in range(1,1+(1 if mode=='greedy_wave' else min(2,len(avail)))):
   for fs in itertools.combinations(avail,d):
    pp=predict_partition(bt[:ic],xt[:ic],yt[:ic],bt[ic:],xt[ic:],fs)
    if pp is not None:cand.append((np.mean((pp-yt[ic:])**2)+.035*(2**d-1),fs))
  if not cand:return node
  _,fs=min(cand);pp=predict_partition(bt,xt,yt,bv,xv,fs)
  if pp is None:return node
  gain=float(base-np.mean((pp-yv)**2)-.035*(2**len(fs)-1));f=fs[0];follow=fs[1:];key=(path,f);c=float(np.clip(-.75-.5*(gain-.06),-1.12,-.4));z=states.get(key,0.);orbit=[]
  for _ in range(64):z=z*z+c;orbit.append(z)
  states[key]=z;amp=abs(np.mean(orbit[-16::2])-np.mean(orbit[-15::2]))/2;active=amp>(.045 if key in old else .075)
  log.append(dict(path=path,hypothesis=fs,gain=gain,c=c,amplitude=float(amp),accepted=bool(active)))
  if not active:return node
 node.f=int(f)
 for j in (0,1):
  m=b[:,f]==j;node.ch.append(build(b[m],x[m],y[m],mode,states,old,log,path+((int(f),j),),tuple(a for a in avail if a!=f),follow))
 return node
def query(node,b,x,mode,r,birth,t,record=False):
 leaves=node.leaves();L=len(leaves);w=np.ones((len(x),L));pred=w.copy()
 for i,l in enumerate(leaves):
  w[:,i]=l.n+.1
  for f,j in l.path:w[:,i]*=(b[:,f]==j)|(b[:,f]==-1)
  pred[:,i]=l.m[0]+l.m[1]*x
 w/=np.maximum(w.sum(1,keepdims=True),1e-12);direct=np.sum(w*pred,1)
 if not mode.endswith('wave'):return direct,direct,None
 # Pulse travels d steps backward, then d steps back to tip. Orthogonal angular channels
 # encode local response. Only bins with responses are simulated (analytical delay line).
 probes=max(4,L);angle=2*np.pi*np.arange(L)/probes;delay=np.array([2*(1+min(15,(t-birth[l.path])//128)) for l in leaves]);sig=np.exp(1j*(np.arange(probes)[:,None]*angle+.39*delay))/np.sqrt(probes)
 recovered=np.zeros((len(x),L,2))
 for d in np.unique(delay):
  ids=np.where(delay==d)[0];S=sig[:,ids];values=np.stack([w[:,ids],(w*pred)[:,ids]],-1);wave=np.einsum('pi,nic->npc',S,values);wave+=.018/np.sqrt(2*probes)*(r.normal(size=wave.shape)+1j*r.normal(size=wave.shape));recovered[:,ids]=np.einsum('pi,npc->nic',S.conj(),wave).real
 active=recovered[:,:,0]>.07;out=np.sum(recovered[:,:,1]*active,1)/np.maximum(np.sum(np.maximum(recovered[:,:,0],0)*active,1),.1)
 rec=dict(delays=delay.tolist(),paths=[l.path for l in leaves],angular_phases=angle.tolist(),query=b[0].tolist(),ideal_weights=w[0].tolist(),returned_weights=recovered[0,:,0].tolist(),returned_values=recovered[0,:,1].tolist(),direct=float(direct[0]),wave=float(out[0])) if record else None
 return out,direct,rec
def run(seed,case,mode,save=False):
 b,x,y=world(seed,case if case!='shared_corruption' else 'standard');r=np.random.default_rng(seed+901);surf=Surface(r);p=surf.observe(b,r)
 if case=='shared_corruption':
  mask=r.random(len(b))<.3;p[0][mask,1]*=-1;p[1][mask,0]*=-1
 decoded=surf.fuse(p,np.ones((len(b),2),bool));rr=np.random.default_rng(seed+1001);wr=np.random.default_rng(seed+1002);avail=np.ones((len(b),2),bool);missing=rr.random(len(b))<.25;avail[missing,rr.integers(0,2,missing.sum())]=False;partial=surf.fuse(p,avail)
 states={};old=set();birth={};errors=[];counts=[];depths=[];hist=[];trace=[];prev='0'*64;switches=0;gap=[]
 for t in range(0,len(x),STEP):
  start=max(0,t-W);d=decoded[start:t];good=np.all(d>=0,1);log=[];node=build(d[good],x[start:t][good],y[start:t][good],mode,states,old,log);keys=node.keys();switches+=len(keys^old);old=keys;states={k:v for k,v in states.items() if k in {(q['path'],q['hypothesis'][0]) for q in log}};ls=node.leaves();birth={l.path:birth.get(l.path,t) for l in ls}
  s=slice(t,t+STEP);pred,direct,rec=query(node,partial[s],x[s],mode,wr,birth,t,save);gap.extend((pred-direct)**2);errors.extend((pred-y[s])**2);counts.extend([len(ls)]*len(pred));depths.extend([max(len(l.path) for l in ls)]*len(pred))
  if save:
   if t%256==0 or t%N==N-STEP:trace.append(dict(t=t,tree=node.asdict(),decisions=log,wave=rec))
   for j,v in enumerate(pred):
    h=dict(t=t+j,query=partial[t+j].tolist(),prediction=float(v),observation=float(y[t+j]),previous=prev);prev=hashlib.sha256(json.dumps(h,sort_keys=True).encode()).hexdigest();h['hash']=prev;hist.append(h)
 e=np.array(errors);cnt=np.array(counts);dep=np.array(depths);out=dict(mse=float(e[W:].mean()),full_mse=float(e[W:][~missing[W:]].mean()),partial_mse=float(e[W:][missing[W:]].mean()),leaves=float(cnt[W:].mean()),switches=switches,wave_mse=float(np.mean(gap)),surface_accuracy=float(np.mean(decoded==b)),phases=[])
 for j in range(4):
  s=slice((j+1)*N-384,(j+1)*N);out['phases'].append(dict(mse=float(e[s].mean()),leaves=float(cnt[s].mean()),depth=float(dep[s].mean())))
 if save:
  prev='0'*64
  for h in hist:
   assert h['previous']==prev and h['hash']==hashlib.sha256(json.dumps({k:v for k,v in h.items() if k!='hash'},sort_keys=True).encode()).hexdigest();prev=h['hash']
  (P/'circumpunct_integrated_101_trace.json').write_text(json.dumps(dict(history_valid=True,history=hist,structures=trace),indent=2))
 return out
if __name__=='__main__':
 res={}
 for case in CASES:
  trials=[]
  for seed in range(10100,10112):trials.append({m:run(seed,case,m,save=(case=='xor' and seed==10100 and m=='integrated_wave')) for m in MODES})
  res[case]=dict(primary=avg(trials[:8]),replication=avg(trials[8:]),per_seed=trials)
  for m,v in res[case]['primary'].items():print(case,m,'MSE',round(v['mse'],4),'leaves',round(v['leaves'],2),'partial',round(v['partial_mse'],3),'phases',[(round(q['mse'],3),round(q['leaves'],2),round(q['depth'],2)) for q in v['phases']],'surface',round(v['surface_accuracy'],4),'wave',round(v['wave_mse'],5),flush=True)
  (P/'circumpunct_integrated_101_results.json').write_text(json.dumps(res,indent=2))
