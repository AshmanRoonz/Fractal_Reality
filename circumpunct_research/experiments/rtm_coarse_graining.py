import numpy as np
import csv
from pathlib import Path
out=Path(__file__).resolve().parent
s=np.array([-1.,0.,1.]); a,b=np.meshgrid(s,s,indexing='ij')
X=np.stack([np.ones_like(a), a*b, a*a+b*b,a*a*b*b],axis=-1).reshape(9,4)
rows=[]
for J0 in [.3,1.,2.]:
 T=np.exp(J0*a*b)
 for n in range(6):
  T=T/T[1,1]
  c,J,D,K=np.linalg.lstsq(X,np.log(T).ravel(),rcond=None)[0]
  err=np.max(np.abs(X@np.array([c,J,D,K])-np.log(T).ravel()))
  assert err<1e-12
  trunc=np.exp(J*a*b+D*(a*a+b*b)); exact=T/T.sum(); approx=trunc/trunc.sum()
  tv=np.abs(exact-approx).sum()/2
  rows.append([J0,n,3**n,J,D,K,tv,err])
  T=T@T@T
with open(out/'rtm_coarse_graining_results.csv','w',newline='') as f:
 w=csv.writer(f); w.writerow(['J_initial','step','spacing','J','D','K','TV_equal_boundary_prior_drop_K','max_log_residual']);w.writerows(rows)
for r in rows: print(' '.join(f'{v:.8g}' for v in r))
# exact marginal of a ternary hub interacting with four retained binary boundary spins
from itertools import product
for J in [.3,1.,2.]:
 states=np.array(list(product([-1.,1.],repeat=4)))
 logw=np.log(np.exp(J*states.sum(axis=1)[:,None]*s).sum(axis=1))
 pairs=sum(states[:,i]*states[:,j] for i in range(4) for j in range(i+1,4))
 four=states.prod(axis=1)
 c,A,B=np.linalg.lstsq(np.stack([np.ones(16),pairs,four],axis=1),logw,rcond=None)[0]
 print('hub',J,c,A,B)
