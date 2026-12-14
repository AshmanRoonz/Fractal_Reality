"""Experiment 126: data-dependent choice of normalized linear measurements.
Uses actual learned dictionaries from 123 via 124/125. Synthetic static faults.
All policies share a mixture Bayesian estimator (finite sparse templates + dense Gaussian).
Information score is Gaussian moment proxy, not exact mixture mutual information.
"""
import json,pathlib,numpy as np
from circumpunct_harmonic_identity_125 import signatures
from circumpunct_cross_scale_124 import Graph, DICTS
P=pathlib.Path(__file__).parent
POL=['fixed_harmonic','random_orthogonal','direct','gaussian_design','adaptive_harmonic','adaptive_mixed']
SC=['single','cancel','dense','null4','none']

def library(n):
 h=[np.zeros(n)]; w=[.15]
 for i in range(n):
  for a in [-1.15,-.65,.65,1.15]:
   v=np.zeros(n);v[i]=a;h.append(v);w.append(.30/(4*n))
 for i in range(n):
  for j in range(i+1,n):
   for a in [-.9,.9]:
    for b in [-.9,.9]:
     v=np.zeros(n);v[i]=a;v[j]=b;h.append(v);w.append(.35/(2*n*(n-1)))
 return np.array(h),np.log(w)

def lse(a,axis=1):
 m=a.max(axis=axis,keepdims=True);return (m+np.log(np.exp(a-m).sum(axis=axis,keepdims=True))).squeeze(axis)

def run(X,noise,bank,template,logprior,V,VY,Z,policy,n,trace=False):
 B=len(X); M=len(bank); sigma=max(noise,.015); var=sigma**2
 # posterior of discrete hypotheses; dense component has exact Gaussian updates
 lp=np.broadcast_to(logprior,(B,len(template))).copy(); ld=np.full(B,np.log(.20))
 mu=np.zeros((B,n)); cov=np.tile(np.eye(n)*.5**2,(B,1,1)); gcov=np.tile(np.eye(n),(B,1,1))
 T=template@bank.T; T2=T*T; used=np.zeros((B,M),bool); rr=np.arange(B); chosen=[]; out={}
 def posterior():
  norm=np.logaddexp(lse(lp),ld);p=np.exp(lp-norm[:,None]);d=np.exp(ld-norm);mean=p@template+d[:,None]*mu
  return p,d,mean
 for t in range(8):
  p,d,mean=posterior()
  if policy=='fixed_harmonic': idx=np.full(B,t)
  elif policy=='random_orthogonal':idx=np.full(B,2*n+t)
  elif policy=='direct':idx=np.full(B,n+t)
  else:
   if policy=='gaussian_design':
    vv=np.einsum('mi,bij,mj->bm',bank,gcov,bank,optimize=True)
   else:
    dm=mu@bank.T; vv=p@T2+d[:,None]*(np.einsum('mi,bij,mj->bm',bank,cov,bank,optimize=True)+dm*dm)-(mean@bank.T)**2
   score=.5*np.log1p(np.maximum(vv,0)/var);score[used]=-np.inf
   if policy=='adaptive_harmonic':score[:,n:]=-np.inf
   # initial aggregate for harmonic and mixed approaches, then genuine adaptive selection
   idx=np.zeros(B,dtype=int) if t==0 else score.argmax(1)
  chosen.append(idx.copy());used[rr,idx]=True; a=bank[idx]; y=np.sum(a*X,axis=1)+noise*Z[:,t]
  lp+=-.5*((y[:,None]-T[:,idx].T)**2/var+np.log(2*np.pi*var))
  ca=np.einsum('bij,bj->bi',cov,a); s=np.sum(ca*a,axis=1)+var; residual=y-np.sum(a*mu,axis=1)
  ld+=-.5*(residual**2/s+np.log(2*np.pi*s));mu+=ca*(residual/s)[:,None];cov-=ca[:,:,None]*ca[:,None,:]/s[:,None,None]
  ga=np.einsum('bij,bj->bi',gcov,a); gs=np.sum(ga*a,axis=1)+var;gcov-=ga[:,:,None]*ga[:,None,:]/gs[:,None,None]
  if t+1 in [4,8]:
   p,d,mean=posterior(); base=np.mean(X*X,axis=1); raw=np.mean((X-mean)**2,axis=1)
   old=np.sum(VY**2,axis=1); new=np.sum((VY-mean@V.T)**2,axis=1); accepted=new<old-2*noise**2-1e-12
   corrected=mean*accepted[:,None]; err=np.mean((X-corrected)**2,axis=1)
   # orthogonal verification is not assumed; fresh random directions, withheld from fitting.
   audit=np.max(abs(VY-mean@V.T),axis=1)>max(1e-6,3*noise)
   out[t+1]=dict(base=base,raw=raw,error=err,accepted=accepted,audit=audit,dense=d,postvar=np.maximum(0,(p@(template*template)).sum(1)+d*(np.trace(cov,axis1=1,axis2=2)+np.sum(mu*mu,axis=1))-np.sum(mean*mean,axis=1))/n,choices=np.array(chosen).T.copy(),estimate=mean.copy())
 return out

def main():
 rows=[];meta=[];examples=[];N=16
 for di,d in enumerate(DICTS):
  g=Graph(d['definitions'])
  for j in g.roots:
   rng=np.random.default_rng(126000+100*di+j);ids,D,H,modes,O,R=signatures(g,j,rng);n=len(ids)
   # use first four original harmonic rows for null-space scenario, not selected using controller
   _,s,vh=np.linalg.svd(O[:4],full_matrices=True);null=vh[4:].T
   Q=np.linalg.qr(rng.normal(size=(n,n)))[0].T; direct=np.eye(n)[rng.permutation(n)]
   bank=np.vstack([O,direct,Q]);template,lp=library(n)
   X=np.zeros((len(SC)*N,n))
   for k,sc in enumerate(SC):
    for z in range(N):
     x=X[k*N+z]
     if sc=='single':x[rng.integers(n)]=rng.choice([-1,1])*rng.uniform(.5,1.3)
     elif sc=='cancel':
      a,b=rng.choice(n,2,replace=False);x[a]=O[0,b];x[b]=-O[0,a];x*=rng.uniform(.5,1.3)/np.max(abs(x))
     elif sc=='dense':x[:]=rng.normal(0,.5,n)
     elif sc=='null4':x[:]=null@rng.normal(size=null.shape[1]);x*=rng.uniform(.5,1.3)/np.max(abs(x))
   V=rng.normal(size=(2,n));V/=np.linalg.norm(V,axis=1,keepdims=True);Z=rng.normal(size=(len(X),8));VZ=rng.normal(size=(len(X),2))
   meta.append(dict(dictionary=di,root=j,n=n,templates=len(template)))
   for noise in [0.,.08,.18]:
    VY=X@V.T+noise*VZ
    for policy in POL:
     res=run(X,noise,bank,template,lp,V,VY,Z,policy,n)
     for k,r in res.items():
      for si,sc in enumerate(SC):
       for group,offset in [('primary',0),('replication',8)]:
        sl=slice(si*N+offset,si*N+offset+8); row=dict(dictionary=di,root=j,n=n,noise=noise,policy=policy,budget=k,scenario=sc,group=group)
        row.update({v:float(np.mean(r[v][sl])) for v in ['base','raw','error','accepted','audit','dense','postvar']});row['direct_fraction']=float(np.mean((r['choices'][sl]>=n)&(r['choices'][sl]<2*n)));row['rank']=float(np.mean([np.linalg.matrix_rank(bank[i]) for i in r['choices'][sl]]));rows.append(row)
      if di==0 and j==g.roots[0] and noise==.08 and policy in ['adaptive_mixed','adaptive_harmonic','fixed_harmonic']:
       examples.append(dict(policy=policy,budget=k,choices=r['choices'][:3].tolist(),faults=X[:3].tolist(),remaining=r['error'][:3].tolist()))
   print('completed',di,j,n,flush=True)
   (P/'circumpunct_self_tuning_attention_126_results.json').write_text(json.dumps(dict(meta=meta,runs=rows,examples=examples),indent=1))
 print('rows',len(rows),'evaluations',len(rows)*8)
 for noise in [0.,.08,.18]:
  for k in [4,8]:
   print('\nnoise',noise,'budget',k)
   for p in POL:
    print(p,[(sc,round(np.mean([r['error'] for r in rows if r['noise']==noise and r['budget']==k and r['policy']==p and r['scenario']==sc]),5)) for sc in SC])
if __name__=='__main__':main()
