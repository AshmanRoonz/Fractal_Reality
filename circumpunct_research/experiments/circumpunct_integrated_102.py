"""102: oscillator feedback + learned neural surface + 101 recursive hypothesis learning."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np, torch, json, hashlib
from torch import nn
from pathlib import Path
from circumpunct_integrated_101 import Surface, build, world, query, N,W,STEP
from circumpunct_euler_95 import band,G,GA,GB,K,BETA
from circumpunct_translating_surface_97 import fit as ridge,pred as apply
P=Path(__file__).parent;torch.set_num_threads(1)
MODES=['baseline','dynamic_only','neural_only','full','direct_neural'];CASES=['standard','xor','shared_corruption']
class NeuralSurface(Surface):
 def __init__(self,seed):
  r=np.random.default_rng(seed+307);torch.manual_seed(seed+307);self.ids=[np.array([0,1,2]),np.array([1,2,3])];self.nets=[];self.params=[];cal=r.choice([-1.,1.],(512,4));test=r.choice([-1.,1.],(768,4));hc=[];ht=[]
  for i,ids in enumerate(self.ids):
   A=r.normal(size=(3,14))/np.sqrt(3);bias=r.normal(size=14)*.15;hsize=16+4*i
   enc=nn.Sequential(nn.Linear(14,32+8*i),[nn.Tanh,nn.SiLU][i](),nn.Linear(32+8*i,hsize),[nn.Tanh,nn.ReLU][i]());dec=nn.Linear(hsize,14);head=nn.Linear(hsize,3)
   opt=torch.optim.Adam(list(enc.parameters())+list(dec.parameters())+list(head.parameters()),lr=.004)
   z=r.choice([-1.,1.],(2048,3));v=np.tanh(z@A+bias)+.12*r.normal(size=(len(z),14));x=torch.tensor(v,dtype=torch.float32);y=torch.tensor((z+1)/2,dtype=torch.float32)
   for ep in range(12):
    for idx in torch.randperm(len(x)).split(128):
     h=enc(x[idx]);loss=nn.functional.binary_cross_entropy_with_logits(head(h),y[idx])+2*nn.functional.mse_loss(dec(h),x[idx]);opt.zero_grad();loss.backward();opt.step()
   self.nets.append((enc,A,bias,head));hc.append(self.encode(i,cal,r));ht.append(self.encode(i,test,r))
  combined=np.concatenate([(h-h.mean(0))/np.maximum(h.std(0),.05) for h in hc],axis=1);u,s,v=np.linalg.svd(combined,full_matrices=False);hub=u[:,:8]*np.sqrt(len(cal));self.E=[ridge(h,hub) for h in hc];self.R=[ridge(hub,h) for h in hc];self.bitdec=[]
  for i,ids in enumerate(self.ids):
   h=apply(hc[i],self.E[i]);D=ridge(h,cal[:,ids]);rel=1/(np.mean((apply(h,D)-cal[:,ids])**2,axis=0)+.01);self.bitdec.append(D);self.params.append((None,None,rel))
  acc=[];translated=[];unique=[]
  for i,j in [(0,1),(1,0)]:
   h=apply(apply(ht[i],self.E[i]),self.R[j]);head=self.nets[j][3]
   with torch.no_grad():native=head(torch.tensor(ht[j],dtype=torch.float32)).numpy()>0;tr=head(torch.tensor(h,dtype=torch.float32)).numpy()>0
   labels=test[:,self.ids[j]]>0;shared=np.isin(self.ids[j],self.ids[i]);acc.append(np.mean(native==labels));translated.append(np.mean(tr[:,shared]==labels[:,shared]));unique.append(np.mean(tr[:,~shared]==labels[:,~shared]))
  self.metrics=dict(native=float(np.mean(acc)),translated_overlap=float(np.mean(translated)),translated_unseen=float(np.mean(unique)))
 def encode(self,i,b,r):
  enc,A,bias,_=self.nets[i];v=np.tanh(b[:,self.ids[i]]@A+bias)+.12*r.normal(size=(len(b),14))
  with torch.no_grad():return enc(torch.tensor(v,dtype=torch.float32)).numpy().astype(float)
 def observe(self,b,r):
  self.latents=[apply(self.encode(i,2*b-1,r),self.E[i]) for i in range(2)];return [apply(h,D) for h,D in zip(self.latents,self.bitdec)]
class Field:
 def __init__(self,seed):
  self.r=np.random.default_rng(seed);self.x=.035*(self.r.normal(size=(2,24))+1j*self.r.normal(size=(2,24)));self.drive=np.zeros(24);self.advance(1000)
 def rhs(self,x,g):
  a,b=x;y=-np.fft.ifft(np.fft.fft(x,axis=-1)*band,axis=-1)+.2j*(np.roll(x,1,axis=-1)+np.roll(x,-1,axis=-1));y[0]+=(g-GA-BETA*abs(a)**2)*a-1j*K*b;y[1]+=-GB*b-1j*K*a;return y
 def advance(self,n,gain=G):
  for _ in range(n):
   x=self.x;d=.15;g=gain+self.drive if gain else 0.;p=self.rhs(x,g);q=self.rhs(x+d*p/2,g);r=self.rhs(x+d*q/2,g);s=self.rhs(x+d*r,g);self.x=x+d*(p+2*q+2*r+s)/6
 def stats(self):
  f=abs(np.fft.fft(self.x[0]))**2;p,q=f[1],f[-1];purity=(p+q)/max(f.sum(),1e-30);chir=(p-q)/max(p+q,1e-30);energy=np.sum(abs(self.x)**2);cur=np.mean(.4*np.imag(self.x.conj()*np.roll(self.x,-1,axis=-1)));return dict(purity=float(purity),chirality=float(chir),energy=float(energy),current=float(cur),coherent=bool(purity>.9 and abs(chir)>.9 and energy>1e-5))
 def disturb(self):self.x[:,:6]*=np.exp(1j*self.r.uniform(-np.pi,np.pi,6))
 def communicate(self,node,b,x,r,birth,t,context):
  ls=node.leaves();L=len(ls);ports=np.arange(L)*24//L;phase=np.angle(self.x[0,ports]);amp=abs(self.x[0,ports]);gain=np.clip(amp/max(np.sqrt(np.mean(amp**2)),1e-8),.1,2.);w=np.ones((len(x),L));pr=w.copy()
  for i,l in enumerate(ls):
   w[:,i]=l.n+.1
   for f,j in l.path:w[:,i]*=(b[:,f]==j)|(b[:,f]==-1)
   pr[:,i]=l.m[0]+l.m[1]*x
  w/=np.maximum(w.sum(1,keepdims=True),1e-12);direct=np.sum(w*pr,1);w*=.65+.35*gain;w/=np.maximum(w.sum(1,keepdims=True),1e-12);probes=max(4,L);angle=2*np.pi*np.arange(L)/probes;delay=np.array([2*(1+min(15,(t-birth[l.path])//128)) for l in ls]);sig=np.exp(1j*(np.arange(probes)[:,None]*angle+.39*delay+phase))/np.sqrt(probes);rec=np.zeros((len(x),L,2))
  for de in np.unique(delay):
   ids=np.where(delay==de)[0];S=sig[:,ids];values=np.stack([w[:,ids],(w*pr)[:,ids]],-1);wave=np.einsum('pi,nic->npc',S,values);wave+=.018/np.sqrt(2*probes)*(r.normal(size=wave.shape)+1j*r.normal(size=wave.shape));rec[:,ids]=np.einsum('pi,npc->nic',S.conj(),wave).real
  active=rec[:,:,0]>.07;out=np.sum(rec[:,:,1]*active,1)/np.maximum(np.sum(np.maximum(rec[:,:,0],0)*active,1),.1)
  d=np.zeros(24);d[ports]=.12*(w.mean(0)*np.tanh(abs(pr).mean(0))+.10*context);self.drive=.7*self.drive+.3*(d-d.mean());return out,direct

def run(seed,case,mode,surf,save=False):
 b,x,y=world(seed,case if case!='shared_corruption' else 'standard');r=np.random.default_rng(seed+901);p=surf.observe(b,r);neural=isinstance(surf,NeuralSurface)
 if case=='shared_corruption':
  mask=np.random.default_rng(seed+199).random(len(b))<.3;p[0][mask,1]*=-1;p[1][mask,0]*=-1
 decoded=surf.fuse(p,np.ones((len(b),2),bool));rr=np.random.default_rng(seed+1001);wr=np.random.default_rng(seed+1002);avail=np.ones((len(b),2),bool);missing=rr.random(len(b))<.25;avail[missing,rr.integers(0,2,missing.sum())]=False;partial=surf.fuse(p,avail)
 field=Field(seed+1024) if mode in ('dynamic_only','full') else None;initial=field.stats() if field else None;states={};old=set();birth={};errors=[];counts=[];gaps=[];trace=[];history=[];prev='0'*64;fs=[];recovery=None;switches=0
 for t in range(0,len(x),STEP):
  start=max(0,t-W);d=decoded[start:t];good=np.all(d>=0,1);log=[];node=build(d[good],x[start:t][good],y[start:t][good],'integrated_wave',states,old,log);keys=node.keys();switches+=len(keys^old);old=keys;states={k:v for k,v in states.items() if k in {(q['path'],q['hypothesis'][0]) for q in log}};ls=node.leaves();birth={l.path:birth.get(l.path,t) for l in ls};s=slice(t,t+STEP)
  if field:
   if t==2048:field.disturb()
   field.advance(12);st=field.stats();fs.append(st)
   if t>=2048 and recovery is None and st['coherent'] and np.sign(st['chirality'])==np.sign(initial['chirality']):recovery=t-2048
   context=float(np.mean(np.tanh(np.abs(np.concatenate([a[s]*avail[s,i,None] for i,a in enumerate(surf.latents)],axis=1))))) if neural else float(np.mean(partial[s]>=0))
   out,direct=field.communicate(node,partial[s],x[s],wr,birth,t,context)
  else:out,direct,_=query(node,partial[s],x[s],'integrated_direct' if mode=='direct_neural' else 'integrated_wave',wr,birth,t)
  errors.extend((out-y[s])**2);counts.extend([len(ls)]*len(out));gaps.extend((out-direct)**2)
  if save:
   trace.append(dict(t=t,leaves=len(ls),tree=node.asdict(),field=field.stats() if field else None))
   for j,v in enumerate(out):
    h=dict(t=t+j,prediction=float(v),observation=float(y[t+j]),previous=prev);prev=hashlib.sha256(json.dumps(h,sort_keys=True).encode()).hexdigest();h['hash']=prev;history.append(h)
 e=np.array(errors);cnt=np.array(counts);result=dict(mse=float(e[W:].mean()),partial_mse=float(e[W:][missing[W:]].mean()),leaves=float(cnt[W:].mean()),surface_accuracy=float(np.mean(decoded==b)),wave_gap=float(np.mean(gaps)),switches=switches,phases=[float(e[(i+1)*N-384:(i+1)*N].mean()) for i in range(4)])
 if field:
  before=field.stats();field.drive[:]=0;field.advance(200);idle=field.stats();field.advance(167,gain=0);off=field.stats();result['field']=dict(initial=initial,coherent_fraction=float(np.mean([f['coherent'] for f in fs])),recovery_events=recovery,idle_coherent=idle['coherent'],idle_energy_ratio=idle['energy']/before['energy'],off_energy_ratio=off['energy']/idle['energy'],mean_abs_current=float(np.mean([abs(f['current']) for f in fs])))
 if save:
  prev='0'*64
  for h in history:
   assert h['previous']==prev and h['hash']==hashlib.sha256(json.dumps({k:v for k,v in h.items() if k!='hash'},sort_keys=True).encode()).hexdigest();prev=h['hash']
  (P/'circumpunct_integrated_102_trace.json').write_text(json.dumps(dict(history_valid=True,history=history,structures=trace),indent=2))
 return result

def main():
 results={c:[] for c in CASES};trans=[]
 for seed in range(10200,10204):
  ns=NeuralSurface(seed);trans.append(ns.metrics)
  for case in CASES:
   row={}
   for mode in MODES:
    surf=ns if mode in ('neural_only','full','direct_neural') else Surface(np.random.default_rng(seed+901));row[mode]=run(seed,case,mode,surf,save=seed==10200 and case=='xor' and mode=='full')
   results[case].append(row);print(seed,case,[(m,round(v['mse'],4),round(v['leaves'],2)) for m,v in row.items()],flush=True)
  (P/'circumpunct_integrated_102_results.json').write_text(json.dumps(dict(results=results,translation=trans,seeds=list(range(10200,seed+1)),primary_count=3),indent=2))
if __name__=='__main__':main()
