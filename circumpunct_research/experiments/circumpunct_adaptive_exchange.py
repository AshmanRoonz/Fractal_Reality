import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np, itertools as it, json
from scipy.linalg import eigh, null_space
from scipy.optimize import minimize
from scipy.special import logsumexp
from pathlib import Path
n=6; edges=list(it.combinations(range(n),2)); m=len(edges)
A=np.zeros((n,m))
for a,(i,j) in enumerate(edges): A[i,a]=A[j,a]=1
Z=null_space(A); w0=np.full(m,1/(n-1)); floor=.01; T=.02

def ops(d,full=False):
 b=list(it.product(range(d),repeat=n)) if full else sorted(set(it.permutations([i for i in range(d) for _ in range(n//d)])))
 lookup={v:i for i,v in enumerate(b)}; p=np.empty((m,len(b)),int)
 for a,(i,j) in enumerate(edges):
  for k,v in enumerate(b):
   u=list(v); u[i],u[j]=u[j],u[i]; p[a,k]=lookup[tuple(u)]
 return p

def hmat(w,p,d):
 dim=p.shape[1]; H=np.eye(dim)*(-w.sum()/(2*d)); c=np.arange(dim)
 for a in range(m): H[p[a],c]+=w[a]/2
 return H

def evaluate(w,p,d,kappa):
 ev,v=eigh(hmat(w,p,d),check_finite=False); prob=np.exp(-(ev-ev[0])/T); prob/=prob.sum(); F=ev[0]-T*logsumexp(-(ev-ev[0])/T)
 corr=np.einsum('akl,kl,l->a',v[p],v,prob,optimize=True)
 return F+kappa*np.sum((w-w0)**2)/2,(corr-1/d)/2+kappa*(w-w0),ev,corr

def summarize(w,p,d,kappa):
 f,g,ev,c=evaluate(w,p,d,kappa); lap=np.zeros((n,n))
 for a,(i,j) in enumerate(edges): lap[i,i]+=w[a];lap[j,j]+=w[a];lap[i,j]-=w[a];lap[j,i]-=w[a]
 components=[]; remaining=set(range(n))
 while remaining:
  s={remaining.pop()}; change=True
  while change:
   old=len(s)
   for a,(i,j) in enumerate(edges):
    if w[a]>.2001 and (i in s or j in s):s.update([i,j])
   change=len(s)!=old
  remaining-=s;components.append(sorted(s))
 return dict(weights=w.tolist(),objective=float(f),E0=float(ev[0]),gap=float(next((x-ev[0] for x in ev if x-ev[0]>1e-7),0)),components=components,contrast=float(np.std(w)),lambda2=float(np.linalg.eigvalsh(lap)[1]),correlations=c.tolist())

rng=np.random.default_rng(992); results={}
for d in [2,3]:
 p=ops(d); results[str(d)]={}
 for kap in [.15,.35,.7,1.5,4.]:
  base=summarize(w0,p,d,kap); runs=[]
  for r in range(8):
   x=Z.T@rng.normal(size=m);x*=.012/max(abs(Z@x)); hist=[]
   def fun(x):
    f,g,*_=evaluate(w0+Z@x,p,d,kap);return f,Z.T@g
   def cb(x):hist.append(float(fun(x)[0]))
   sol=minimize(fun,x,jac=True,method='SLSQP',constraints=[{'type':'ineq','fun':lambda x:w0+Z@x-floor,'jac':lambda x:Z}],callback=cb,options={'ftol':1e-11,'maxiter':160})
   row=summarize(w0+Z@sol.x,p,d,kap);row.update(success=bool(sol.success),iterations=int(sol.nit),history=hist,degree_error=float(max(abs(A@(w0+Z@sol.x)-1))));runs.append(row)
  best=min(runs,key=lambda x:x['objective']); results[str(d)][str(kap)]={'uniform':base,'runs':runs,'best':best}
  print(d,kap,'base',round(base['objective'],6),'best',round(best['objective'],6),'components', [len(x) for x in best['components']], 'contrast',round(best['contrast'],4),'gap',round(best['gap'],4),'success',sum(r['success'] for r in runs),'types', [sorted(map(len,r['components'])) for r in runs],flush=True)
for d in [2,3]:
 p=ops(d,True)
 for k in ['0.35','0.7','4.0']:
  row=results[str(d)][k]; check={}
  for key in ['uniform','best']:
   w=np.array(row[key]['weights']); ev=eigh(hmat(w,p,d),eigvals_only=True,check_finite=False);check[key]={'ground':float(ev[0]),'gap':float(next(x-ev[0] for x in ev if x-ev[0]>1e-7)), 'free_energy_total':float(-T*logsumexp(-ev/T)+float(k)*sum((w-w0)**2)/2)}
  row['full_tensor_check']=check
results['parameters']={'n':n,'edges':edges,'J':1,'degree_budget':1,'floor':floor,'temperature':T,'seed':992,'optimization':'SLSQP, balanced occupation sector, annealed adiabatic free energy'}
Path(__file__).with_name('circumpunct_adaptive_exchange_results.json').write_text(json.dumps(results,indent=2))
