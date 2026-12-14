"""Online growth of random-feature neural branches and learned shared latent adapters.
Coherent delay-line readout is analytic, not a Maxwell simulation."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,json,hashlib
from pathlib import Path
P=Path(__file__).parent; N=300; D=6; CAP=8
class Net:
 def __init__(self,r,dim,w,forget):
  self.W=r.normal(size=(dim,w))/np.sqrt(dim);self.b=r.uniform(-1,1,w);self.B=np.zeros((w+1,D));self.P=np.eye(w+1)*5;self.err=np.ones(D);self.f=forget
 def feat(self,x):return np.r_[np.tanh(x@self.W+self.b),1.]
 def pred(self,x):return self.feat(x)@self.B
 def learn(self,x,z):
  a=self.feat(x);e=z-a@self.B;p=self.P@a;g=p/(self.f+a@p);self.B+=np.outer(g,e);self.P=(self.P-np.outer(g,p))/self.f;self.err=.97*self.err+.03*np.minimum(e**2,9)
def world(seed):
 r=np.random.default_rng(seed);proto=[]
 while len(proto)<6:
  a=r.normal(size=12);a/=np.linalg.norm(a)
  if all(a@b<.35 for b in proto):proto.append(a)
 missing=[(0,1),(2,3),(4,5),(0,2),(1,4),(3,5)];mats=[]
 for d in range(6):
  a=r.normal(size=(D,12))/2;a[list(missing[d])]=0;mats.append(a)
 for t in range(4*N):
  st=t//N;active=2+2*min(st,2);z=r.choice([-1.,1.],D)
  d=int(r.integers(active-2,active)) if st in (1,2) and t%N<75 else int(r.integers(active))
  others=[j for j in range(active) if j!=d and not set(missing[j])&set(missing[d])];d2=int(r.choice(others));views=[]
  for j in (d,d2):
   s=proto[j]+.12*r.normal(size=12);s/=np.linalg.norm(s);zz=-z if st==3 and j in (0,2) else z
   x=np.tanh(zz@mats[j])+.06*r.normal(size=12);views.append((j,s,x))
  eps=(r.normal(size=(2,CAP))+1j*r.normal(size=(2,CAP)))/np.sqrt(2)
  yield z,views,eps

def run(seed,mode,rows):
 r=np.random.default_rng(seed+100000);branches=[];cap=2 if mode=='fixed_two' else CAP;forget=1. if mode=='lifetime' else .99;mono=Net(r,24,192,forget) if mode=='monolithic' else None
 code=np.exp(2j*np.pi*np.outer(np.arange(CAP),np.arange(CAP))/CAP)/np.sqrt(CAP);rec=[];counts=[];history=[];tip='0'*64
 for t,(z,views,eps) in enumerate(rows):
  est=[];weights=[];chosen=[]
  for k,(d,s,x) in enumerate(views):
   if mono is not None: net=mono;j=-1;xx=np.r_[s,x]
   else:
    scores=np.array([s@b['sig'] for b in branches]);xx=x
    if mode=='oracle':scores=np.array([1. if b['domains'][d]>0 else -1. for b in branches])
    elif len(scores) and mode!='direct':
     delay=np.array([2*(t-b['birth']+1) for b in branches]);att=np.exp(-.00008*delay);C=code[:,:len(scores)]*np.exp(-1j*.37*delay);y=C@(np.maximum(scores,0)*att)+.035*eps[k];scores=np.real(C.conj().T@y)/att
    if not len(scores) or (scores.max()<.65 and len(branches)<cap):
     branches.append(dict(sig=s.copy(),birth=t,net=Net(r,12,32,forget),domains=np.zeros(6,int)));j=len(branches)-1
    else:j=int(np.argmax(scores))
    net=branches[j]['net']
   est.append(np.clip(net.pred(xx),-2,2));weights.append(1/(net.err+.1));chosen.append((j,net,xx,d,s))
  a=np.array(est);w=np.array(weights);f=(a*w).sum(0)/w.sum(0);truth=z>0
  rec.append([np.mean((f>0)==truth),np.mean((a[0]>0)==truth),np.mean((a.mean(0)>0)==truth),float(np.all((f>0)==truth)),any(d in (0,2) for d,_,_ in views)])
  for j,net,xx,d,s in chosen:
   if j>=0:branches[j]['domains'][d]+=1
   if not(mode=='frozen' and t>=3*N):
    net.learn(xx,z)
    if j>=0:
     b=branches[j];b['sig']=.98*b['sig']+.02*s;b['sig']/=np.linalg.norm(b['sig'])
  row=dict(t=t,prediction=(f>0).astype(int).tolist(),observed=truth.astype(int).tolist(),routes=[x[0] for x in chosen],prev=tip);tip=hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest();row['hash']=tip;history.append(row);counts.append(len(branches))
 a=np.array(rec);stage={}
 for i in range(4):
  q=a[i*N:(i+1)*N];l=q[-150:];stage[str(i)]=dict(all=q[:,0].mean(),early=q[:75,0].mean(),late=l[:,0].mean(),first_view=l[:,1].mean(),equal_fusion=l[:,2].mean(),exact=l[:,3].mean(),branches=counts[(i+1)*N-1])
 l=a[-150:];stage['reversal']=dict(affected=l[l[:,4]==1,0].mean(),unaffected=l[l[:,4]==0,0].mean())
 p='0'*64;valid=True
 for h in history:
  valid=valid and h['prev']==p and hashlib.sha256(json.dumps({k:v for k,v in h.items() if k!='hash'},sort_keys=True).encode()).hexdigest()==h['hash'];p=h['hash']
 purity=sum(b['domains'].max() for b in branches)/max(1,sum(b['domains'].sum() for b in branches))
 out=dict(stages=stage,purity=purity,history_valid=valid,branch_count=len(branches));trace=dict(births=[dict(t=b['birth'],domain_counts=b['domains'].tolist()) for b in branches],history=history,counts=counts)
 return out,trace

def avg(rows):return {k:avg([r[k] for r in rows]) if isinstance(rows[0][k],dict) else float(np.mean([r[k] for r in rows])) for k in rows[0]}
if __name__=='__main__':
 allrows=[];trace=None;modes=['growing_wave','direct','fixed_two','monolithic','oracle','frozen','lifetime']
 for seed in range(9800,9816):
  rows=list(world(seed));out={}
  for m in modes:
   out[m],tr=run(seed,m,rows)
   if seed==9800 and m=='growing_wave':trace=tr
  allrows.append(out);print(seed,{k:(round(v['stages']['2']['late'],3),round(v['stages']['3']['late'],3),v['branch_count']) for k,v in out.items()},flush=True)
 result=dict(primary=avg(allrows[:12]),replication=avg(allrows[12:]),per_seed=allrows,setup=dict(seeds=16,events_per_seed=4*N,views_per_event=2,branch_width=32,monolithic_width=192,threshold=.65,noise=.035,cap=CAP,forgetting=.99))
 (P/'circumpunct_growing_surface_98_results.json').write_text(json.dumps(result,indent=2,default=lambda x:x.item()));(P/'circumpunct_growing_surface_98_trace.json').write_text(json.dumps(trace,indent=2));print(json.dumps({k:result[k] for k in ['primary','replication']},indent=2),flush=True)
