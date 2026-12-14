"""Experiment 125: normalized DCT signatures of expanded learned wholes.
Static snapshot benchmark; independent Gaussian measurements; sparse correction.
Requires Experiment 123 results and Experiment 124 Graph implementation.
"""
import json, pathlib, numpy as np
from circumpunct_cross_scale_124 import Graph, DICTS
P=pathlib.Path(__file__).parent

def normrows(a):
 n=np.linalg.norm(a,axis=1); return a/np.maximum(n[:,None],1e-14)
def expand(g,j):
 return [j] if j<16 else [x for c in g.d[j] for x in expand(g,c)]
def signatures(g,j,rng):
 seq=expand(g,j); ids=list(dict.fromkeys(seq)); n=len(ids); L=len(seq)
 E=np.eye(n)[[ids.index(x) for x in seq]]
 D=normrows(np.cos(np.pi*np.arange(L)[:,None]*(np.arange(L)+.5)/L)@E)
 # Select the earliest modes adding independent information; retain original rows.
 rows=[]; basis=[]; modes=[]
 for m,row in enumerate(D):
  res=row.copy()
  for b in basis:res-=np.dot(res,b)*b
  if np.linalg.norm(res)>1e-8:
   rows.append(row);basis.append(res/np.linalg.norm(res));modes.append(m)
  if len(rows)==n:break
 return ids,D,np.array(rows),modes,np.array(basis),normrows(np.vstack([D[0],rng.normal(size=(n-1,n))]))
def fit(A,Y,noise,direct=False):
 k,n=A.shape; N=Y.shape[1]; out=np.zeros((n,N))
 if direct:return A.T@Y
 if k<4:return out
 # enumerate all one/two-constituent hypotheses; same data, no ground truth
 best=np.sum(Y*Y,axis=0); penalty=(noise*2.5)**2
 for i in range(n):
  for j in range(i,n):
   ix=[i] if i==j else [i,j]; B=A[:,ix]
   if np.linalg.matrix_rank(B)<len(ix):continue
   x=np.linalg.pinv(B)@Y; loss=np.sum((Y-B@x)**2,axis=0)+len(ix)*penalty
   mask=loss<best-1e-13
   if mask.any():
    best[mask]=loss[mask];out[:,mask]=0;out[np.ix_(ix,np.where(mask)[0])]=x[:,mask]
 return out

def main():
 rows=[]; meta=[]; N=16
 for di,d in enumerate(DICTS):
  g=Graph(d['definitions'])
  for j in g.roots:
   rng=np.random.default_rng(125000+100*di+j); ids,D,H,modes,O,R=signatures(g,j,rng); n=len(ids)
   low=D[:4]; _,s,vh=np.linalg.svd(low,full_matrices=True); rank=int(np.sum(s>1e-8)); null=vh[rank:].T
   meta.append(dict(dictionary=di,root=j,n=n,expanded=len(expand(g,j)),low4_rank=rank,selected_modes=modes,full_rank=int(np.linalg.matrix_rank(H))))
   V=normrows(rng.normal(size=(2,n))) # held-out measurement directions
   direct=np.eye(n)[rng.permutation(n)]
   for scenario in ['single','cancel','dense','null4','none']:
    X=np.zeros((n,N))
    for z in range(N):
     if scenario=='single': X[rng.integers(n),z]=rng.choice([-1,1])*.9
     if scenario=='cancel':
      a,b=rng.choice(n,2,replace=False); X[a,z]=D[0,b];X[b,z]=-D[0,a]; X[:,z]*=.9/np.max(abs(X[:,z]))
     if scenario=='dense':X[:,z]=rng.normal(0,.5,n)
     if scenario=='null4':
      X[:,z]=null@rng.normal(size=null.shape[1]);X[:,z]*=.9/np.max(abs(X[:,z]))
    truth=np.mean(X**2,axis=0)
    for noise in [0.,.08]:
     Z=rng.normal(size=(n,N)); VY=V@X+noise*rng.normal(size=(2,N))
     for policy,M in [('low_harmonics',D),('independent_harmonics',H),('random_projections',R),('orthogonalized_harmonics',O),('direct_probes',direct)]:
      for k in sorted(set([1,4,8,n])):
       if k>n:continue
       A=M[:k]; Y=A@X+noise*Z[:k]; detect=np.max(abs(Y),axis=0)>max(1e-8,3.5*noise)
       if k==n and np.linalg.matrix_rank(A)==n: guess=np.linalg.pinv(A)@Y
       else:guess=fit(A,Y,noise,policy=='direct_probes')
       guess[:,~detect]=0
       # Guard proposed corrections with independent projections; count only if proposal exists.
       proposed=np.linalg.norm(guess,axis=0)>1e-10
       old=np.sum(VY**2,axis=0); new=np.sum((VY-V@guess)**2,axis=0)
       accepted=proposed & (new<old-2*noise**2-1e-12)
       corrected=guess*accepted; err=np.mean((X-corrected)**2,axis=0); rawerr=np.mean((X-guess)**2,axis=0)
       for group,sl in [('primary',slice(0,8)),('replication',slice(8,16))]:
        mean=lambda x:float(np.mean(x[sl]))
        rows.append(dict(dictionary=di,root=j,n=n,scenario=scenario,noise=noise,policy=policy,k=k,budget='full' if k==n else str(k),group=group,detect=mean(detect),baseline_mse=mean(truth),corrected_mse=mean(err),unguarded_mse=mean(rawerr),exact=mean(np.max(abs(X-corrected),axis=0)<1e-6),accepted=mean(accepted),measurements=k+2*mean(proposed),rank=int(np.linalg.matrix_rank(A))))
   print('root',di,j,'unique',n,'expanded',len(expand(g,j)),'rank4',rank,flush=True)
  (P/'circumpunct_harmonic_identity_125_results.json').write_text(json.dumps(dict(meta=meta,runs=rows),indent=1))
 print('rows',len(rows),'evaluated snapshots (including repeated policy/budget)',len(rows)*8)
 for noise in [0.,.08]:
  for scenario in ['single','cancel','dense','null4','none']:
   print('\n',noise,scenario)
   for policy in ['low_harmonics','independent_harmonics','random_projections','orthogonalized_harmonics','direct_probes']:
    for budget in ['1','4','8','full']:
     a=[r for r in rows if r['noise']==noise and r['scenario']==scenario and r['policy']==policy and r['budget']==budget]
     if a:print(policy,budget,{key:round(float(np.mean([r[key] for r in a])),5) for key in ['detect','baseline_mse','corrected_mse','unguarded_mse','exact','accepted','measurements']})
if __name__=='__main__':main()
