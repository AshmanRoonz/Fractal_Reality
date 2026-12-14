"""Single-channel adaptive diffusion boundaries. No group labels in dynamics.
Run OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python fractal_boundary_timescales.py.
Requires numpy, scikit-learn, networkx, and prior fractal_multiscale_validation.py and fractal_autonomous.py.
"""
import numpy as np, json
from pathlib import Path
from fractal_multiscale_validation import assess, eig, gaps, scores, membership, fit, flux

def sym(a): return (a+a.T)/2

def norm(a): return a/a.sum(1,keepdims=True)

def corr(a):
 a=a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-15)
 return a@a.T

def weights(x,floor):
 w=np.exp(x-np.max(x))+floor; np.fill_diagonal(w,0);return w

def run(seed,n=96,T=300,beta=5.,broad=.5,floor=.003,mode='coupled'):
 rng=np.random.default_rng(seed); x=sym(rng.normal(0,.5,(n,n))); np.fill_diagonal(x,0)
 out=[]
 for t in range(T+1):
  w=weights(x,floor); p=norm(w); pi=w.sum(1)/w.sum(); d=p-pi
  l=corr(d); d2=d@d; d4=d2@d2; h=corr(d4)
  if mode=='shuffled':
   ix=rng.permutation(n); h=h[ix[:,None],ix[None,:]]
  b=0 if mode=='local' else 1 if mode=='broad' else broad
  if t in (T//2,T):out.append(w.copy())
  if t==T:break
  noise=sym(rng.normal(0,.15,(n,n)))
  x=.94*x+.06*(beta*((1-b)*l+b*h)+noise);np.fill_diagonal(x,0)
 return out

def pilot():
 for beta in [3,5,8]:
  for broad in [.2,.4,.6,.8]:
   for floor in [.001,.01]:
    rr=[]
    for seed in [0,1,2]:
     a,b=run(seed,beta=beta,broad=broad,floor=floor,T=240)
     v=eig(a)[0]; rr.append((gaps(v),np.round(v[1:9],2).tolist()))
    print(beta,broad,floor,rr,flush=True)
def planted(seed,n=96):
 rng=np.random.default_rng(seed); f=np.arange(n)//(n//8); c=f//4
 base=np.where(f[:,None]==f[None,:],1.,np.where(c[:,None]==c[None,:],.10,.012))
 return [np.where(np.eye(n),0,base*np.exp(sym(rng.normal(0,.06,(n,n))))) for _ in range(2)]

def perturb(w,seed):
 rng=np.random.default_rng(seed+95000); return w*np.exp(sym(rng.normal(0,.5,w.shape)))

def evaluate():
 results={}
 for mode in ['coupled','local','broad','shuffled','planted_positive']:
  rows=[]
  for seed in range(1000,1016):
   a,b=planted(seed,96) if mode=='planted_positive' else run(seed,beta=8,broad=.2,floor=.001,mode=mode)
   row=assess(a,b,seed); k=row['fine_k']; j=row['coarse_k']; bp=perturb(b,seed)
   if k:
    m=membership(a,k,seed); q=fit(a,m); row['fine_perturbed']=scores(bp,m,q)
    if j:
     aw=flux(a,m); h=membership(aw,j,seed); c=m@h; r=fit(aw,h); row['coarse_perturbed']=scores(bp,c,r)
     pp=row['coarse_perturbed'];row['robust']=bool(row['qualified'] and pp['1']['nrmse']<=.15 and pp['5']['skill']>=.5 and pp['5']['signal']>=.2)
   rows.append(row)
  results[mode]=rows
  print(mode, 'fine',sum(r['fine_k']>0 for r in rows),'nested',sum(r['coarse_k']>0 for r in rows),'qualified',sum(r['qualified'] for r in rows),'robust',sum(r.get('robust',False) for r in rows),flush=True)
  print([(r['seed'],r['fine_k'],r['coarse_k'],r['qualified'],r.get('robust',False)) for r in rows],flush=True)
  Path(__file__).with_name('fractal_boundary_timescales_results.json').write_text(json.dumps(results,indent=2))
 return results
if __name__=='__main__':
 import sys
 pilot() if '--pilot' in sys.argv else evaluate()
