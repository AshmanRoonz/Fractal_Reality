import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
import numpy as np, torch, json
from torch import nn
from pathlib import Path
from sklearn.metrics import roc_auc_score
from itertools import permutations
P=Path(__file__).parent; torch.set_num_threads(1)
D=6; K=5; widths=[16,20,24,18,22]; acts=[nn.Tanh,nn.ReLU,nn.SiLU,nn.Tanh,nn.GELU]
def fit(x,y,reg=.01):
 x=np.c_[x,np.ones(len(x))];return np.linalg.solve(x.T@x+reg*np.eye(x.shape[1]),x.T@y)
def pred(x,w):return np.c_[x,np.ones(len(x))]@w
def onehot(x):return np.eye(4)[x]
def task(z,i):
 b=(z>0).astype(int);return 2*b[:,i%6]+(b[:,(i+2)%6]^b[:,(i+3)%6])
def run(seed):
 rng=np.random.default_rng(seed);torch.manual_seed(seed)
 def world(n):return rng.choice([-1.,1.],(n,D))+.30*rng.normal(size=(n,D))
 cal=world(512);test=world(768);nets=[];states=[];tests=[];labels=[];base=[]
 for i in range(K):
  mat=rng.normal(size=(D,14))/np.sqrt(D);bias=rng.normal(size=14)*.15
  def view(z):return np.tanh(z@mat+bias)+.025*rng.normal(size=(len(z),14))
  enc=nn.Sequential(nn.Linear(14,32+i*3),acts[i](),nn.Linear(32+i*3,widths[i]),acts[i]());dec=nn.Sequential(nn.Linear(widths[i],32),nn.SiLU(),nn.Linear(32,14));head=nn.Linear(widths[i],4)
  opt=torch.optim.Adam(list(enc.parameters())+list(dec.parameters())+list(head.parameters()),lr=.004)
  z=world(2048);x=torch.tensor(view(z),dtype=torch.float32);y=torch.tensor(task(z,i))
  for epoch in range(16):
   for idx in torch.randperm(len(x)).split(128):
    h=enc(x[idx]);loss=nn.functional.cross_entropy(head(h),y[idx])+3*nn.functional.mse_loss(dec(h),x[idx]);opt.zero_grad();loss.backward();opt.step()
  def encode(z):
   with torch.no_grad():return enc(torch.tensor(view(z),dtype=torch.float32)).numpy().astype(float)
  a=encode(cal);b=encode(test);states.append(a);tests.append(b);labels.append(task(test,i));nets.append(head)
  base.append(float(np.mean(head(torch.tensor(b,dtype=torch.float32)).argmax(1).detach().numpy()==labels[-1])))
 def classify(i,h):
  with torch.no_grad():return nets[i](torch.tensor(h,dtype=torch.float32)).argmax(1).numpy()
 def acc(i,h):return float(np.mean(classify(i,h)==labels[i]))
 def mse(i,h):return float(np.mean((h-tests[i])**2)/np.mean((tests[i]-states[i].mean(0))**2))
 # Shared surface learned from first four branches, before fifth is attached.
 combined=np.concatenate([(a-a.mean(0))/np.maximum(a.std(0),.05) for a in states[:4]],axis=1)
 u,s,v=np.linalg.svd(combined,full_matrices=False);hub=u[:,:12]*np.sqrt(len(cal))
 E=[fit(a,hub) for a in states];R=[fit(hub,a) for a in states];W={(i,j):fit(states[i],states[j]) for i,j in permutations(range(K),2)}
 T={(i,j):fit(onehot(classify(i,states[i])),states[j]) for i,j in W}
 out={};errors={}
 def aggregate(group):
  vals={k:[] for k in ['pair','surface','label_message','shuffled']};es={k:[] for k in vals}
  for i,j in group:
   a=tests[i];h=pred(a,E[i]);options={'pair':pred(a,W[i,j]),'surface':pred(h,R[j]),'label_message':pred(onehot(classify(i,a)),T[i,j]),'shuffled':pred(h[rng.permutation(len(h))],R[j])}
   for k,b in options.items():vals[k].append(acc(j,b));es[k].append(mse(j,b))
  return {k:float(np.mean(v)) for k,v in vals.items()},{k:float(np.mean(v)) for k,v in es.items()}
 out['existing'],errors['existing']=aggregate(list(permutations(range(4),2)));out['new'],errors['new']=aggregate([(i,j) for i,j in W if 4 in (i,j)])
 hop={k:[] for k in ['pair','surface_reencode','surface_retained']}
 for order in permutations(range(4)):
  i=order[0];a=tests[i];h=pred(a,E[i]);h0=h.copy()
  for j,k in zip(order,order[1:]):
   a=pred(a,W[j,k]);b=pred(h,R[k]);h=pred(b,E[k])
  j=order[-1];hop['pair'].append(acc(j,a));hop['surface_reencode'].append(acc(j,b));hop['surface_retained'].append(acc(j,pred(h0,R[j])))
 h=[pred(t,e) for t,e in zip(tests,E)];bad=rng.random(len(test))<.25;corrupted=h[0].copy();corrupted[bad]=h[0][rng.permutation(len(test))][bad]
 reference=(h[1]+h[2])/2;distance=np.mean((corrupted-reference)**2,axis=1);robust=np.median(np.stack([corrupted,h[1],h[2]]),axis=0)
 corr={'auc':float(roc_auc_score(bad,distance)),'corrupt_source':float(np.mean(classify(3,pred(corrupted,R[3]))[bad]==labels[3][bad])),'consensus':float(np.mean(classify(3,pred(robust,R[3]))[bad]==labels[3][bad])),'clean_consensus':acc(3,pred(np.median(np.stack(h[:3]),axis=0),R[3]))}
 noisy=[x.copy() for x in h[:3]];badroute=rng.integers(0,3,len(test))
 for i in range(3):
  mask=badroute==i;noisy[i][mask]=noisy[i][rng.permutation(len(test))][mask]
 stack=np.stack(noisy);center=np.median(stack,axis=0);dist=np.mean((stack-center)**2,axis=2);sel=np.argmin(dist,axis=0);chosen=stack[sel,np.arange(len(test))]
 route={'fixed':acc(3,pred(stack[0],R[3])),'mean':acc(3,pred(stack.mean(0),R[3])),'agreement_routed':acc(3,pred(chosen,R[3])),'median':acc(3,pred(center,R[3])),'select_clean':float(np.mean(sel!=badroute))}
 return {'native':float(np.mean(base)),'transfer':out,'normalized_mse':errors,'three_hop':{k:float(np.mean(v)) for k,v in hop.items()},'corruption':corr,'routing':route}
def avg(rows):return {k:avg([r[k] for r in rows]) if isinstance(rows[0][k],dict) else float(np.mean([r[k] for r in rows])) for k in rows[0]}
if __name__=='__main__':
 rows=[]
 for seed in range(9700,9712):
  r=run(seed);rows.append(r);print(seed,round(r['native'],3),r['transfer']['existing'],flush=True)
 data={'primary':avg(rows[:8]),'replication':avg(rows[8:]),'seeds':list(range(9700,9712)),'per_seed':rows,'setup':{'branches':5,'calibration':512,'test':768,'independent_train_per_branch':2048,'hub_dim':12,'widths':widths}}
 (P/'circumpunct_translating_surface_97_results.json').write_text(json.dumps(data,indent=2));print(json.dumps({k:data[k] for k in ['primary','replication']},indent=2),flush=True)
