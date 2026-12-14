"""Follow-up: use initial uncertainty and withheld residual to decide on direct full audit.
The threshold is an engineered policy, not learned; new faults and random seeds.
"""
from circumpunct_self_tuning_attention_126 import *

def main():
 rows=[]; N=16
 for di,d in enumerate(DICTS):
  g=Graph(d['definitions'])
  for j in g.roots:
   rng=np.random.default_rng(126900+100*di+j);ids,D,H,modes,O,R=signatures(g,j,rng);n=len(ids)
   _,_,vh=np.linalg.svd(O[:4],full_matrices=True);null=vh[4:].T
   Q=np.linalg.qr(rng.normal(size=(n,n)))[0].T; direct=np.eye(n)[rng.permutation(n)];bank=np.vstack([O,direct,Q]);template,lp=library(n)
   X=np.zeros((len(SC)*N,n))
   for k,sc in enumerate(SC):
    for z in range(N):
     x=X[k*N+z]
     if sc=='single':x[rng.integers(n)]=rng.choice([-1,1])*rng.uniform(.5,1.3)
     elif sc=='cancel':
      a,b=rng.choice(n,2,replace=False);x[a]=O[0,b];x[b]=-O[0,a];x*=rng.uniform(.5,1.3)/np.max(abs(x))
     elif sc=='dense':x[:]=rng.normal(0,.5,n)
     elif sc=='null4':x[:]=null@rng.normal(size=null.shape[1]);x*=rng.uniform(.5,1.3)/np.max(abs(x))
   V=rng.normal(size=(2,n));V/=np.linalg.norm(V,axis=1,keepdims=True);V2=rng.normal(size=(2,n));V2/=np.linalg.norm(V2,axis=1,keepdims=True)
   Z=rng.normal(size=(len(X),8));VZ=rng.normal(size=(len(X),2));VZ2=rng.normal(size=(len(X),2));DZ=rng.normal(size=X.shape)
   for noise in [.08,.18]:
    VY=X@V.T+noise*VZ;VY2=X@V2.T+noise*VZ2; full=X+noise*DZ
    # independent corroboration for full direct estimate, same rule as initial policies
    accept=np.sum((VY2-full@V2.T)**2,axis=1)<np.sum(VY2**2,axis=1)-2*noise**2
    fullerr=np.mean((X-full*accept[:,None])**2,axis=1)
    # direct measurements are new independent samples; initial projection data not used by fallback
    for policy in ['fixed_harmonic','random_orthogonal','adaptive_harmonic']:
     r=run(X,noise,bank,template,lp,V,VY,Z,policy,n)[4]
     esc=r['audit']|(r['postvar']>.04)
     e=np.where(esc,fullerr,r['error']); cost=6+(n+2)*esc
     for sc_i,sc in enumerate(SC):
      for group,off in [('primary',0),('replication',8)]:
       sl=slice(sc_i*N+off,sc_i*N+off+8)
       rows.append(dict(dictionary=di,root=j,n=n,noise=noise,policy=policy,scenario=sc,group=group,base=float(r['base'][sl].mean()),initial=float(r['error'][sl].mean()),escalated=float(e[sl].mean()),full=float(fullerr[sl].mean()),full_raw=float(np.mean((X[sl]-full[sl])**2)),probes=float(cost[sl].mean()),full_probes=n+2,escalation=float(esc[sl].mean())))
   print('completed',di,j,flush=True)
  (P/'circumpunct_self_tuning_attention_126_escalation_results.json').write_text(json.dumps(rows,indent=1))
 print('rows',len(rows),'evaluations',len(rows)*8)
 for noise in [.08,.18]:
  for policy in ['fixed_harmonic','random_orthogonal','adaptive_harmonic']:
   print(noise,policy)
   for sc in SC:
    a=[r for r in rows if r['noise']==noise and r['policy']==policy and r['scenario']==sc];print(sc,{k:round(float(np.mean([r[k] for r in a])),5) for k in ['initial','escalated','full','full_raw','probes','full_probes','escalation']})
if __name__=='__main__':main()
