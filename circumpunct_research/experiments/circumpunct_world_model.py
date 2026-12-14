"""Experiment 22: learned compressed outcomes of prior wave dynamics, held-out seed evaluation."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from circumpunct_counterfactual_test import restart,start,clone,evolve,corr,smooth,prepare,N,DECISION,STEPS,TARGET,CANDIDATES
OUT=Path(__file__).parent
TRAIN=list(range(100,110)); TEST=list(range(200,206))
def collect(seed):
 _,_,_,M,ref=prepare(seed);ref=smooth(ref);rng=np.random.default_rng(seed+22000);x,y=np.indices((N,N));records=[]
 for ep in range(3):
  c=rng.integers(N,size=2);c2=(c+np.array([N//2,N//3]))%N
  def bump(c,width):return np.exp(-(np.minimum(abs(x-c[0]),N-abs(x-c[0]))**2+np.minimum(abs(y-c[1]),N-abs(y-c[1]))**2)/width)
  width=rng.uniform(12,26);cue=bump(c,width);cue2=bump(c2,width);amp=rng.uniform(.3,1.6);dur=int(rng.integers(45,101));s=start(restart(rng),np.repeat(M[None],3,axis=0))
  kind='single' if seed in TRAIN or ep==0 else ('double' if ep==1 else 'phase_shock')
  def stim(t):return amp*cue*(t<dur)+(0.8*amp*cue2*(20<=t<90) if kind=='double' else 0)
  if kind=='phase_shock':
   s,_,_,_=evolve(s,0,40,.5,stim);s[0]*=np.exp(1j*rng.uniform(-np.pi,np.pi,(N,N))*(cue>.5));s,_,obs,_=evolve(s,40,DECISION,.5,stim)
  else:s,_,obs,_=evolve(s,0,DECISION,.5,stim)
  r=ref-ref.mean();nov=obs-obs.mean();nov-=r*(np.sum(nov*r)/(np.sum(r*r)+1e-12))
  q,w,b,m,tr=s;feat=[]
  for a in [smooth(abs(q)**2),obs,*[smooth(z) for z in m],smooth(tr)]:feat.extend([corr(a,ref),corr(a,nov),float(a.std())])
  feat.extend([float(abs(w).mean()),float(b.mean()),float(np.abs(tr).mean())]);outcomes=[]
  for a in CANDIDATES:
   _,pat,_,err=evolve(clone(s),DECISION,STEPS,a);outcomes.append([corr(pat,ref),corr(pat,nov),float(err)])
  records.append(dict(seed=seed,episode=ep,kind=kind,features=feat,persistence=[corr(obs,ref),corr(obs,nov)],outcomes=outcomes))
 return records

def pick(v):
 good=np.where(v[:,0]>=TARGET)[0]
 return int(max(good,key=lambda j:(v[j,1],v[j,0]))) if len(good) else int(max(range(len(v)),key=lambda j:(v[j,0],v[j,1])))
def main():
 rows=[]
 with ProcessPoolExecutor(max_workers=4) as p:
  for r in p.map(collect,TRAIN+TEST):rows+=r;print('completed',r[0]['seed'],flush=True)
 tr=[r for r in rows if r['seed'] in TRAIN];te=[r for r in rows if r['seed'] in TEST]
 X=np.array([r['features'] for r in tr]);Y=np.array([r['outcomes'] for r in tr])[:,:,:2];sc=StandardScaler().fit(X)
 model=Ridge(alpha=10.).fit(sc.transform(X),Y.reshape(len(Y),-1))
 actual=np.array([r['outcomes'] for r in te])[:,:,:2];pred=model.predict(sc.transform([r['features'] for r in te])).reshape(actual.shape).clip(-1,1)
 mean=np.broadcast_to(Y.mean(0),actual.shape);persist=np.repeat(np.array([r['persistence'] for r in te])[:,None,:],3,axis=1)
 names=['uniform','mixture','selective','training_mean','learned','oracle'];summary={};records=[]
 for i,r in enumerate(te):
  a=actual[i];choices=dict(uniform=0,mixture=1,selective=2,training_mean=pick(mean[i]),learned=pick(pred[i]),oracle=pick(a));records.append(dict(**r,predicted=pred[i].tolist(),choices=choices))
 for name in names:
  idx=np.array([r['choices'][name] for r in records]);chosen=actual[np.arange(len(te)),idx];feas=actual[:,:,0].max(1)>=TARGET
  summary[name]=dict(integrity=float(chosen[:,0].mean()),learning=float(chosen[:,1].mean()),pass_rate=float((chosen[:,0]>=TARGET).mean()),avoidable_failure=int(((chosen[:,0]<TARGET)&feas).sum()),oracle_agreement=float(np.mean(idx==[r['choices']['oracle'] for r in records])),choices=np.bincount(idx,minlength=3).tolist())
 errors={n:np.sqrt(np.mean((p-actual)**2,axis=(0,1))).tolist() for n,p in [('learned',pred),('training_mean',mean),('persistence',persist)]}
 by_kind={}
 for kind in ['single','double','phase_shock']:
  sel=np.array([r['kind']==kind for r in te]);by_kind[kind]={n:np.sqrt(np.mean((p[sel]-actual[sel])**2,axis=(0,1))).tolist() for n,p in [('learned',pred),('training_mean',mean),('persistence',persist)]}
 result=dict(train_seeds=TRAIN,test_seeds=TEST,train_states=len(tr),test_states=len(te),target=TARGET,summary=summary,rmse=errors,rmse_by_kind=by_kind,feasible_states=int((actual[:,:,0].max(1)>=TARGET).sum()),max_norm_error=max(o[2] for r in rows for o in r['outcomes']),test=records,train=tr)
 (OUT/'circumpunct_world_model_results.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k not in ('test','train')},indent=2),flush=True)
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 fig,ax=plt.subplots(1,2,figsize=(11,4.5),constrained_layout=True)
 for j,key in enumerate(['integrity','learning']):ax[0].scatter(actual[:,:,j].ravel(),pred[:,:,j].ravel(),alpha=.5,label=key)
 ax[0].plot([-1,1],[-1,1],'k--',lw=1);ax[0].set(xlabel='Actual outcome',ylabel='Predicted outcome',title='Held-out predictions');ax[0].legend()
 for name in names:
  z=summary[name];ax[1].scatter(z['integrity'],z['learning'],label=name)
 ax[1].axvline(TARGET,ls='--',color='gray');ax[1].set(xlabel='Mean integrity',ylabel='Mean novelty correlation',title='Decision outcomes');ax[1].legend(fontsize=8)
 fig.savefig(OUT/'circumpunct_world_model.png',dpi=160)
if __name__=='__main__':main()
