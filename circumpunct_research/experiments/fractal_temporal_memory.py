"""Temporal memory experiment. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python fractal_temporal_memory.py
Requires prior fractal_autonomous and fractal_multiscale_validation modules. No group labels enter dynamics.
"""
import json
from pathlib import Path
import numpy as np
from fractal_autonomous import sym,cosine,weights,norm
from fractal_multiscale_validation import assess
RATES=np.array([.01,.03,.10,.30]); SEEDS=range(700,712)
MODES=['fixed','global','adaptive','shuffled']
def softmax(x):
 z=np.exp(x-x.max(axis=0,keepdims=True)); return z/z.sum(axis=0,keepdims=True)
def simulate(seed,mode,n=128,T=400):
 rng=np.random.default_rng(seed); permrng=np.random.default_rng(seed+123456)
 X=sym(rng.normal(0,.7,(n,n))); Y=sym(rng.normal(0,.7,(n,n)))
 np.fill_diagonal(X,-np.inf); np.fill_diagonal(Y,-np.inf)
 bank=np.repeat(np.where(np.isfinite(Y),Y/50,0)[None,:,:],len(RATES),axis=0)
 loss=np.zeros_like(bank); tri=np.triu_indices(n,1); snapshots=[]; stats=[]
 for t in range(T+1):
  W=weights(X,.02); P=norm(W); L=cosine(P)
  gate=np.maximum(.005,(1-np.clip(L,0,1))**2)
  V=weights(Y,.005)*gate; Q=norm(V)
  S=cosine(.85*norm(.3*Q+.7*P@Q@P.T)+.15*P)
  if t in (T//2,T):snapshots.append(.7*W/W.sum()+.3*V/V.sum())
  if t==T:break
  noise1=sym(rng.normal(0,.12,(n,n))); noise2=sym(rng.normal(0,.12,(n,n)))
  X=.9*X+.1*(30*(.95*L+.05*S)+noise1)
  target=S+noise2/50
  if mode=='fixed':Y=.97*Y+.03*50*target
  else:
   loss=.97*loss+.03*(bank-target[None,:,:])**2
   bank=bank*(1-RATES[:,None,None])+RATES[:,None,None]*target[None,:,:]
   if mode=='global':mix=softmax(-loss[:,tri[0],tri[1]].mean(axis=1)[:,None,None]/.0002)
   else:
    mix=softmax(-loss/.0002)
    if mode=='shuffled':
     vals=mix[:,tri[0],tri[1]][:,permrng.permutation(len(tri[0]))]
     mix[:,tri[0],tri[1]]=vals; mix[:,tri[1],tri[0]]=vals
   Y=50*np.sum(mix*bank,axis=0)
   if t in (199,399):
    lag=np.broadcast_to(np.sum(mix/RATES[:,None,None],axis=0),(n,n))[tri]
    stats.append(dict(t=t+1,mean_lag=float(lag.mean()),sd_lag=float(lag.std()),quantiles=np.quantile(lag,[.1,.5,.9]).tolist(),mix=np.broadcast_to(mix,(4,n,n))[:,tri[0],tri[1]].mean(1).tolist()))
  np.fill_diagonal(X,-np.inf);np.fill_diagonal(Y,-np.inf)
 return snapshots,stats
def main():
 results={}
 for mode in MODES:
  rows=[]
  for seed in SEEDS:
   (w0,w1),stats=simulate(seed,mode); row=assess(w0,w1,seed);row['memory']=stats; rows.append(row)
   print(mode,seed,row['fine_k'],row['coarse_k'],row['qualified'],flush=True)
  results[mode]=rows;Path(__file__).with_name('fractal_temporal_memory_results.json').write_text(json.dumps(results,indent=2))
 for mode,rows in results.items():
  fine=[r for r in rows if r['fine_k']]; passed=[r for r in fine if r['fine']['1']['nrmse']<=.15 and r['fine']['5']['skill']>=.5 and r['fine']['5']['signal']>=.2]; print(mode,'fine',len(fine),'finepass',len(passed),'nested',sum(r['coarse_k']>0 for r in rows),'qualified',sum(r['qualified'] for r in rows),'lambda2',np.mean([r['eigenvalues'][1] for r in rows]),'five_skill',np.mean([r['fine']['5']['skill'] for r in fine]) if fine else None,flush=True)
  if mode!='fixed':print('memory',np.mean([r['memory'][-1]['mix'] for r in rows],axis=0),np.mean([r['memory'][-1]['sd_lag'] for r in rows]),flush=True)
if __name__=='__main__':main()
