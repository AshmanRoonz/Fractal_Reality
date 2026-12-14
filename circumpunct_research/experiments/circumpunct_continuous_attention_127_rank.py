"""Continuous mixture inference with adaptive harmonic/direct measurements.
Reuses Experiment 126 prior and learned whole signatures. All probes assimilated;
independent final verification withheld. Matched reset ablation fits direct probes only.
"""
from circumpunct_self_tuning_attention_126 import library,lse,signatures,Graph,DICTS,SC
import numpy as np,json,pathlib
P=pathlib.Path(__file__).parent
POL=['direct_full','continuous','rankaware']
class Belief:
 def __init__(self,T,lp,B,n,noise):
  self.T=T;self.lp=np.broadcast_to(lp,(B,len(lp))).copy();self.ld=np.full(B,np.log(.2));self.mu=np.zeros((B,n));self.cov=np.tile(np.eye(n)*.25,(B,1,1));self.v=noise**2
 def update(self,a,y,pred,mask):
  v=self.v;self.lp+=(-.5*((y[:,None]-pred)**2/v+np.log(2*np.pi*v)))*mask[:,None]
  ca=np.einsum('bij,bj->bi',self.cov,a);s=np.sum(ca*a,axis=1)+v;r=y-np.sum(a*self.mu,axis=1)
  self.ld+=-.5*(r*r/s+np.log(2*np.pi*s))*mask;self.mu+=ca*(r/s*mask)[:,None];self.cov-=ca[:,:,None]*ca[:,None,:]*(mask/s)[:,None,None]
 def posterior(self,T):
  norm=np.logaddexp(lse(self.lp),self.ld);p=np.exp(self.lp-norm[:,None]);d=np.exp(self.ld-norm);m=p@T+d[:,None]*self.mu
  risk=np.maximum(0,(p@(T*T)).sum(1)+d*(np.trace(self.cov,axis1=1,axis2=2)+np.sum(self.mu*self.mu,axis=1))-np.sum(m*m,axis=1))/m.shape[1]
  return p,d,m,risk

def run(X,noise,bank,T,lp,Z,V,VY,policy):
 B,n=X.shape;F=T@bank.T;b=Belief(T,lp,B,n,noise);reset=Belief(T,lp,B,n,noise);active=np.ones(B,bool);used=np.zeros((B,3*n),bool);count=np.zeros(B,int);direct=np.zeros(B,int);rr=np.arange(B);trace=[];switched=np.zeros(B,bool);basis=[]
 for t in range(6 if policy=='mixed6' else n):
  if not active.any():break
  p,d,m,risk=b.posterior(T)
  if policy=='harmonic_full':idx=np.full(B,t)
  elif policy=='random_full':idx=np.full(B,2*n+t)
  elif policy=='direct_full':idx=np.full(B,n+t)
  else:
   dm=b.mu@bank.T;score=p@(F*F)+d[:,None]*(np.einsum('mi,bij,mj->bm',bank,b.cov,bank,optimize=True)+dm*dm)-(m@bank.T)**2
   score[used]=-np.inf
   if policy!='continuous_no_random':score[:,2*n:2*n+2]=-np.inf
   if t<4:score[:,n:]=-np.inf;idx=np.zeros(B,int) if t==0 else score.argmax(1)
   elif t in (4,5) and policy!='continuous_no_random':idx=np.full(B,2*n+t-4)
   else:
    sw=((d>.55)|(risk>.035))&np.isfinite(score[:,n:2*n]).any(1);switched|=sw&active
    if policy=='rankaware':
     novelty=np.ones_like(score)
     for u in basis:novelty-=(u@bank.T)**2
     score=np.where(np.isfinite(score),np.maximum(score,0)*np.maximum(novelty,0)**2,-np.inf)
    else:score[sw,:n]=-np.inf;score[sw,2*n:]=-np.inf
    idx=score.argmax(1)
  a=bank[idx];y=np.sum(a*X,axis=1)+noise*Z[:,t];pred=F[:,idx].T
  u=a.copy()
  for q in basis:u-=np.sum(u*q,axis=1)[:,None]*q
  norm=np.linalg.norm(u,axis=1);basis.append(np.where((norm>1e-8)[:,None],u/np.maximum(norm[:,None],1e-8),0))
  b.update(a,y,pred,active);isdir=(idx>=n)&(idx<2*n)&active;reset.update(a,y,pred,isdir)
  count+=active;direct+=isdir;used[rr[active],idx[active]]=True
  p,d,m,risk=b.posterior(T)
  trace.append([int(idx[0]),float(y[0]),float(risk[0]),float(d[0]),int(count[0])])
  if policy in ('continuous','continuous_no_random','rankaware') and t>=5:active&=(risk>(.006+.5*noise**2))|((policy=='rankaware')&(d>.55))
 p,d,m,risk=b.posterior(T);_,_,rm,_=reset.posterior(T)
 def evaluate(m):
  old=np.sum(VY**2,axis=1);new=np.sum((VY-m@V.T)**2,axis=1);accept=new<old-2*noise**2
  return np.mean((X-m*accept[:,None])**2,axis=1),np.mean((X-m)**2,axis=1),accept
 err,raw,acc=evaluate(m);re,rraw,_=evaluate(rm)
 return dict(error=err,raw=raw,accepted=acc,probes=count+2,direct=direct,risk=risk,dense=d,switched=switched,reset_error=re,reset_raw=rraw,trace=trace)

def main():
 rows=[];examples=[];N=16
 for di,d in enumerate(DICTS):
  g=Graph(d['definitions'])
  for j in g.roots:
   rng=np.random.default_rng(127800+100*di+j);ids,D,H,modes,O,R=signatures(g,j,rng);n=len(ids);Q=np.linalg.qr(rng.normal(size=(n,n)))[0].T;bank=np.vstack([O,np.eye(n)[rng.permutation(n)],Q]);T,lp=library(n);null=np.linalg.svd(O[:4],full_matrices=True)[2][4:].T
   X=np.zeros((len(SC)*N,n))
   for k,sc in enumerate(SC):
    for z in range(N):
     x=X[k*N+z]
     if sc=='single':x[rng.integers(n)]=rng.choice([-1,1])*rng.uniform(.5,1.3)
     elif sc=='cancel':
      a,b=rng.choice(n,2,replace=False);x[a]=O[0,b];x[b]=-O[0,a];x*=rng.uniform(.5,1.3)/np.max(abs(x))
     elif sc=='dense':x[:]=rng.normal(0,.5,n)
     elif sc=='null4':x[:]=null@rng.normal(size=null.shape[1]);x*=rng.uniform(.5,1.3)/np.max(abs(x))
   V=rng.normal(size=(2,n));V/=np.linalg.norm(V,axis=1,keepdims=True);Z=rng.normal(size=(len(X),n));VZ=rng.normal(size=(len(X),2))
   for noise in [.08,.18]:
    VY=X@V.T+noise*VZ
    for policy in POL:
     r=run(X,noise,bank,T,lp,Z,V,VY,policy)
     for k,sc in enumerate(SC):
      for group,off in [('primary',0),('replication',8)]:
       sl=slice(k*N+off,k*N+off+8);row=dict(dictionary=di,root=j,n=n,scenario=sc,noise=noise,policy=policy,group=group);row.update({v:float(np.mean(r[v][sl])) for v in ['error','raw','accepted','probes','direct','risk','dense','switched']});mask=r['direct'][sl]>0;row['direct_cases']=int(mask.sum());row.update({v+'_sum':float(r[v][sl][mask].sum()) for v in ['error','raw','reset_error','reset_raw']});rows.append(row)
     if di==0 and j==g.roots[0] and policy=='continuous':examples.append(dict(noise=noise,n=n,trace=r['trace'],fault=X[0].tolist()))
   print('completed',di,j,n,flush=True);(P/'circumpunct_continuous_attention_127_rank_results.json').write_text(json.dumps(dict(rows=rows,examples=examples),indent=1))
 print('evaluations',len(rows)*8)
 for noise in [.08,.18]:
  print('noise',noise)
  for policy in POL:
   print(policy,[(sc,*[round(float(np.mean([r[key] for r in rows if r['noise']==noise and r['policy']==policy and r['scenario']==sc])),5) for key in ['error','probes','direct','raw']]) for sc in SC])
  for sc in SC:
   a=[r for r in rows if r['noise']==noise and r['policy']=='continuous' and r['scenario']==sc];nc=sum(r['direct_cases'] for r in a);print('fusion',sc,nc,[(k,sum(r[k] for r in a)/max(1,nc)) for k in ['error_sum','reset_error_sum','raw_sum','reset_raw_sum']])
if __name__=='__main__':main()
