import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,itertools as it,json,math
from scipy.linalg import eigh,null_space
from scipy.optimize import minimize
from scipy.special import logsumexp
from pathlib import Path
from functools import lru_cache

def parts(n,d,cap=None):
 if n==0:yield ();return
 if not d:return
 for k in range(min(n,cap or n),0,-1):
  for rest in parts(n-k,d-1,k):yield (k,)+rest
@lru_cache(None)
def tabs(s):
 if not s:return [()]
 out=[]
 for r,k in enumerate(s):
  if r+1==len(s) or s[r+1]<k:
   sh=list(s);sh[r]-=1;out.extend(t+((r,k-1),) for t in tabs(tuple(x for x in sh if x)))
 return out

def rep(s,edges,d):
 ts=tabs(s);lookup={t:i for i,t in enumerate(ts)};q=len(ts);adj=[]
 for k in range(sum(s)-1):
  M=np.zeros((q,q))
  for i,t in enumerate(ts):
   a,b=t[k:k+2];x=b[1]-b[0]-a[1]+a[0];M[i,i]=1/x
   if abs(x)>1:
    u=list(t);u[k],u[k+1]=u[k+1],u[k];M[lookup[tuple(u)],i]=np.sqrt(1-1/x**2)
  adj.append(M)
 ops=[]
 for i,j in edges:
  M=adj[j-1].copy()
  for k in range(j-2,i-1,-1):M=adj[k]@M@adj[k]
  ops.append((M-np.eye(q)/d)/2)
 sh=s+(0,)*(d-len(s));mult=round(math.prod((sh[i]-sh[j]+j-i)/(j-i) for i in range(d) for j in range(i+1,d)))
 return np.array(ops).reshape(len(edges),-1),q,mult

def setup(n,d):
 edges=list(it.combinations(range(n),2));A=np.zeros((n,len(edges)))
 for k,(i,j) in enumerate(edges):A[i,k]=A[j,k]=1
 w0=np.full(len(edges),1/(n-1));blocks=[rep(s,edges,d) for s in parts(n,d)];assert sum(q*m for _,q,m in blocks)==d**n
 return edges,A,w0,null_space(A),blocks

def evaluate(w,blocks,kappa,w0,T=.02):
 es=[];vs=[];ms=[]
 for O,q,m in blocks:
  e,v=eigh((w@O).reshape(q,q),check_finite=False);es.extend(e);vs.append(v);ms.extend([m]*q)
 e=np.array(es);logs=np.log(ms)-e/T;lz=logsumexp(logs);p=np.exp(logs-lz);g=np.zeros_like(w);i=0
 for (O,q,m),v in zip(blocks,vs):
  g+=O@((v*p[i:i+q])@v.T).ravel();i+=q
 return -T*lz+kappa/2*sum((w-w0)**2),g+kappa*(w-w0),e

def summary(w,edges,blocks,kappa,w0,n):
 f,g,e=evaluate(w,blocks,kappa,w0);W=np.zeros((n,n))
 for (i,j),x in zip(edges,w):W[i,j]=W[j,i]=x
 rem=set(range(n));cs=[]
 while rem:
  c={rem.pop()}
  while True:
   z=c|{j for i in c for j in range(n) if W[i,j]>w0[0]+1e-5}
   if z==c:break
   c=z
  rem-=c;cs.append(sorted(c))
 B=np.array([[sum(W[i,j] for i in a for j in b)/np.sqrt(len(a)*len(b)) if a!=b else 0 for b in cs] for a in cs]);e=np.sort(e)
 return dict(objective=float(f),ground=float(e[0]),gap=float(next(x-e[0] for x in e if x-e[0]>1e-7)),components=cs,weights=w.tolist(),laplacian=np.linalg.eigvalsh(np.diag(W.sum(1))-W).tolist(),block_weights=B.tolist(),block_offdiag_std=float(np.std(B[np.triu_indices(len(B),1)])) if len(B)>1 else None)

def fullcheck(n,d,edges,w,blocks):
 if d**n>1000:return None
 b=np.array(list(it.product(range(d),repeat=n)));N=len(b);p=d**np.arange(n-1,-1,-1);H=np.eye(N)*(-sum(w)/(2*d));idx=np.arange(N)
 for (i,j),x in zip(edges,w):H[idx+(b[:,j]-b[:,i])*(p[i]-p[j]),idx]+=x/2
 e=eigh(H,eigvals_only=True);r=np.sort(np.concatenate([np.repeat(eigh((w@O).reshape(q,q),eigvals_only=True),m) for O,q,m in blocks]));return float(max(abs(e-r)))

rng=np.random.default_rng(1234);results={}
for n,d in [(6,2),(6,3),(8,2),(9,3),(10,2)]:
 edges,A,w0,Z,blocks=setup(n,d);out={'edges':edges,'blocks':[(q,m) for _,q,m in blocks],'uniform':summary(w0,edges,blocks,.35,w0,n),'runs':[],'full_check':fullcheck(n,d,edges,w0+Z@(rng.normal(size=Z.shape[1])*.005),blocks)}
 for kappa in [.35,.7]:
  for r in range(3):
   x=rng.normal(size=Z.shape[1]);x*=.012/max(abs(Z@x))
   def fun(x):
    f,g,_=evaluate(w0+Z@x,blocks,kappa,w0);return f,Z.T@g
   sol=minimize(fun,x,jac=True,method='SLSQP',constraints=[{'type':'ineq','fun':lambda x:w0+Z@x-.01,'jac':lambda x:Z}],options={'ftol':1e-10,'maxiter':130})
   w=w0+Z@sol.x;row=summary(w,edges,blocks,kappa,w0,n);row.update(kappa=kappa,success=bool(sol.success),iterations=int(sol.nit),degree_error=float(max(abs(A@w-1))),min_weight=float(min(w)));out['runs'].append(row)
   print(n,d,kappa,r,sol.success,sol.nit,'clusters',list(map(len,row['components'])),'F',round(row['objective'],7),'gap',round(row['gap'],6),'L',np.round(row['laplacian'],4),'between std',row['block_offdiag_std'],flush=True)
 results[f'{n}_{d}']=out
 Path(__file__).with_name('circumpunct_recursive_exchange_results.json').write_text(json.dumps(results,indent=2))
