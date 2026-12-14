"""Online predictive split/merge controlled by the real quadratic map."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np, json, hashlib
from pathlib import Path
P=Path(__file__).parent
N=480; W=160; STEP=16; SEEDS=32
MODES=['quadratic','threshold','single','always_split','residual_only']
CASES=['standard','noisy_context','noise_only','rare_group']
def world(seed,case):
 r=np.random.default_rng(seed); t=np.arange(4*N); phase=t//N
 g=r.choice([-1,1],len(t),p=[.9,.1] if case=='rare_group' else [.5,.5]); q=g+(.95 if case=='noisy_context' else .35)*r.normal(size=len(t)); x=r.normal(size=len(t)); delta=np.where(phase==1,1.5,np.where(phase==3,-1.5,0.))
 if case=='noise_only':delta*=0
 y=(.5+delta*g)*x+.2*q+np.where((case=='noise_only') & ((phase==1)|(phase==3)),1.5,.3)*r.normal(size=len(t))
 return np.c_[x,q,y]
def design(rows,split=None):
 x,q=rows[:,:2].T; A=np.c_[np.ones(len(x)),x,q]
 if split is not None:
  b=q>split; A=np.c_[A,b,b*x,b*q]
 return A
def fit(rows,split=None):
 A=design(rows,split);return np.linalg.solve(A.T@A+.2*np.eye(A.shape[1]),A.T@rows[:,2])
def candidate(rows):
 a,b=rows[:-48],rows[-48:]; single=fit(a); e0=np.mean((design(b)@single-b[:,2])**2);best=None
 for s in np.quantile(a[:,1],[.15,.3,.5,.7,.85]):
  model=fit(a,s);err=np.mean((design(a,s)@model-a[:,2])**2)
  if best is None or err<best[0]:best=(err,s,model)
 _,s,m=best;e1=np.mean((design(b,s)@m-b[:,2])**2)
 return float(s),float(e0-e1),float(e0)
def run(rows,mode,trace=False,cache=None):
 state=0.;active=False;split=0.;b=np.zeros(3);hist=[];prev='0'*64;errors=[];counts=[];decisions=[]
 for t in range(0,len(rows),STEP):
  if t>=W:
   recent=rows[t-W:t];split,gain,e0=cache[t] if cache is not None else candidate(recent);c=float(np.clip(-.75-.5*(gain-.08),-1.12,-.4));orbit=[]
   for k in range(48):state=state*state+c;orbit.append(state)
   amp=abs(np.mean(orbit[-16::2])-np.mean(orbit[-15::2]))/2;old=active
   if mode=='quadratic':
    if not active and amp>.12:active=True
    if active and amp<.06:active=False
   elif mode=='threshold':
    if not active and gain>.1088:active=True
    if active and gain<.0872:active=False
   elif mode=='always_split':active=True
   elif mode=='residual_only':
    if not active and e0>.75:active=True
    if active and e0<.45:active=False
   else:active=False
   b=fit(recent,split if active else None)
   decisions.append(dict(t=t,gain=gain,c=c,amplitude=float(amp),branches=1+int(active),event=('split' if active else 'merge') if old!=active else None,threshold=split))
  elif t>=16:b=fit(rows[:t])
  predictions=design(rows[t:t+STEP],split if active else None)@b
  errors.extend((predictions-rows[t:t+STEP,2])**2);counts.extend([1+int(active)]*len(predictions))
  if trace:
   for j,pred in enumerate(predictions):
    row=dict(t=t+j,pred=float(pred),observed=float(rows[t+j,2]),branches=1+int(active),previous=prev);prev=hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest();row['hash']=prev;hist.append(row)
 out={}
 for j in range(4):
  start=j*N;end=(j+1)*N;late=slice(end-160,end)
  out[str(j)]=dict(mse=float(np.mean(errors[late])),all_mse=float(np.mean(errors[start:end])),split_fraction=float(np.mean(np.array(counts[late])==2)))
 out['switches']=sum(d['event'] is not None for d in decisions);out['all_mse']=float(np.mean(errors[W:]));out['mean_branches']=float(np.mean(counts[W:]));out['early_change_mse']=float(np.mean([np.mean(errors[j*N:j*N+160]) for j in (1,2,3)]))
 if trace:
  p='0'*64
  for h in hist:
   assert h['previous']==p and hashlib.sha256(json.dumps({k:v for k,v in h.items() if k!='hash'},sort_keys=True).encode()).hexdigest()==h['hash'];p=h['hash']
 return out,dict(decisions=decisions,history=hist,history_valid=True) if trace else None
def avg(rs):return {k:avg([r[k] for r in rs]) if isinstance(rs[0][k],dict) else float(np.mean([r[k] for r in rs])) for k in rs[0]}
if __name__=='__main__':
 results={};example=None
 for case in CASES:
  trials=[]
  for seed in range(9900,9900+SEEDS):
   rows=world(seed,case);trial={};cache={t:candidate(rows[t-W:t]) for t in range(W,len(rows),STEP)}
   for mode in MODES:
    trial[mode],tr=run(rows,mode,trace=(case=='standard' and seed==9900 and mode=='quadratic'),cache=cache)
    if tr:example=tr
   trials.append(trial)
  results[case]=dict(primary=avg(trials[:24]),replication=avg(trials[24:]),per_seed=trials)
  print(case,flush=True)
  for m,v in results[case]['primary'].items():print(m,'mse',round(v['all_mse'],3),'late MSE',[round(v[str(j)]['mse'],3) for j in range(4)],'split',[round(v[str(j)]['split_fraction'],3) for j in range(4)],'switches',round(v['switches'],2),'early',round(v['early_change_mse'],3),flush=True)
 (P/'circumpunct_bifurcation_99_results.json').write_text(json.dumps(results,indent=2));(P/'circumpunct_bifurcation_99_trace.json').write_text(json.dumps(example,indent=2))
