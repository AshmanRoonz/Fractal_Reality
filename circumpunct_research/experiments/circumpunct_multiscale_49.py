import numpy as np,json
from pathlib import Path
from scipy.cluster.hierarchy import fclusterdata
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import circumpunct_hierarchy_48 as e48
OUT=Path(__file__).parent

def detect(x,s,extra=None):
 n=len(x);m=np.ones(n)/n;p=x.copy() if extra is None else np.vstack([x,extra])
 for it in range(350):
  d=p[:,None,:]-x;w=m/(np.sum(d*d,axis=-1)+s*s)**1.5;new=w@x/w.sum(1)[:,None];step=np.max(np.linalg.norm(new-p,axis=1));p=new
  if step<1e-9*max(s,1e-3):break
 d=p[:,None,:]-x;r2=np.sum(d*d,axis=-1)+s*s
 H=np.eye(3)[None,:,:]*np.sum(m/r2**1.5,axis=1)[:,None,None]-3*np.einsum('ij,ijk,ijl->ikl',m/r2**2.5,d,d)
 grad=np.linalg.norm(np.sum(m[None,:,None]*d/r2[:,:,None]**1.5,axis=1),axis=1)
 stable=(np.linalg.eigvalsh(H)[:,0]>0)&(grad*s*s<1e-7)
 labs=fclusterdata(p,max(1e-4*s,1e-8),criterion='distance',method='single')
 groups=sorted([tuple(np.flatnonzero((labs[:n]==l)&stable[:n]).tolist()) for l in set(labs[stable])]);return [g for g in groups if g],int(np.sum(~stable[:n])),len(set(labs[stable]))
def scan(x,scales):return [dict(s=float(s),groups=g,unresolved=b) for s in scales for g,b,_ in [detect(x,s)]]
def sets(rows):return [set(g) for r in rows if not r['unresolved'] for g in r['groups']]
def chain(rows):
 z=list({frozenset(g) for g in sets(rows)});return any(1<len(a)<len(b)<len(c) and a<b<c for a in z for b in z for c in z)
def violations(rows):
 r=[z for z in rows if not z['unresolved']];return sum(any(not any(set(g)<=set(h) for h in b['groups']) for g in a['groups']) for a,b in zip(r,r[1:]))
def energy(x,v,g):
 p=x[list(g)];u=v[list(g)];u=u-u.mean(0);m=1/len(x);i,j=np.triu_indices(len(p),1)
 return float(.5*m*np.sum(u*u)-m*m*np.sum(1/np.sqrt(np.sum((p[i]-p[j])**2,axis=1)+e48.EPS**2)))
scales=np.geomspace(.06,12,65);x=np.array([[a*4,b*1,c*.2] for a in [-1,1] for b in [-1,1] for c in [-1,1]])
rows=scan(x,scales);expected=[[(0,),(1,),(2,),(3,),(4,),(5,),(6,),(7,)],[(0,1),(2,3),(4,5),(6,7)],[(0,1,2,3),(4,5,6,7)],[tuple(range(8))]]
plateau={str(len(g)):[r['s'] for r in rows if r['groups']==g and not r['unresolved']] for g in expected}
rng=np.random.default_rng(49);extra=rng.uniform([-5,-2,-1],[5,2,1],(120,3));reps=[.12,.55,2.2,8.]
gridcheck=[dict(s=s,source_minima=len(detect(x,s)[0]),all_seed_minima=detect(x,s,extra)[2]) for s in reps]
pair=np.array([[-1.,0,0],[1.,0,0]]);paircheck=[dict(s=s,n=len(detect(pair,s)[0]),unresolved=detect(pair,s)[1]) for s in [1.30,1.37,1.46,1.55]]
y=(x*7.3+np.array([3.,-5.,2.]))@np.linalg.qr(rng.normal(size=(3,3)))[0];scaled=scan(y,scales*7.3);matches=sum(a['groups']==b['groups'] and a['unresolved']==b['unresolved'] for a,b in zip(rows,scaled))
random=[]
for k in range(12):
 y=rng.normal(size=(8,3));y=y/np.linalg.norm(y,axis=1)[:,None]*rng.random(8)[:,None]**(1/3);y-=y.mean(0);y*=np.linalg.norm(x)/np.linalg.norm(y);z=scan(y,scales)
 random.append(dict(chain=chain(z),violations=violations(z),counts=[len(r['groups']) for r in z],balanced=all(any(sorted(map(len,r['groups']))==sizes and not r['unresolved'] for r in z) for sizes in [[2]*4,[4]*2])))
print('static checks finished',flush=True)
X,V,m=e48.initial([.5]);X=X[:6].copy();V=V[:6].copy();dt=.00125;a=e48.acc(X,m);e0=e48.energy(X,V,m);err=np.zeros(len(X));dynamics=[];ds=np.geomspace(.02,4,19)
for step in range(3201):
 if step%800==0:
  rec=[]
  for xx,vv in zip(X,V):
   rad=np.sqrt(np.mean(np.sum((xx-xx.mean(0))**2,axis=1)));rr=scan(xx,ds*rad);groups=sorted(set(g for r in rr if not r['unresolved'] for g in r['groups'] if 1<len(g)<len(xx)))
   bound=[g for g in groups if energy(xx,vv,g)<0];fast=[g for g in groups if energy(xx,10*vv,g)<0];rec.append(dict(groups=groups,bound=bound,fast_bound=fast,chain=chain(rr),violations=violations(rr),bound_nested=any(set(g)<set(h) for g in bound for h in bound)))
  dynamics.append(dict(t=step*dt,records=rec));print('snapshot',step*dt,flush=True)
 err=np.maximum(err,np.abs(e48.energy(X,V,m)-e0)/np.abs(e0))
 if step==3200:break
 V+=.5*dt*a;X+=dt*V;a=e48.acc(X,m);V+=.5*dt*a
flat=[r for d in dynamics for r in d['records']]
summary=dict(snapshots=len(flat),chains=sum(r['chain'] for r in flat),bound_nested=sum(r['bound_nested'] for r in flat),groups=sum(len(r['groups']) for r in flat),bound=sum(len(r['bound']) for r in flat),fast_bound=sum(len(r['fast_bound']) for r in flat),violations=sum(r['violations']>0 for r in flat),median_energy_error=float(np.median(err)),max_energy_error=float(max(err)))
results=dict(plateau=plateau,rows=rows,gridcheck=gridcheck,paircheck=paircheck,scale_covariance_matches=matches,scale_count=len(scales),structured_violations=violations(rows),random=random,dynamics=dynamics,dynamics_summary=summary,energy_error=err.tolist())
(OUT/'circumpunct_multiscale_49_results.json').write_text(json.dumps(results,indent=2))
fig,axs=plt.subplots(1,3,figsize=(13,4));ax=axs[0];ax.step(scales,[len(r['groups']) for r in rows],where='mid',label='Seeded hierarchy');ax.plot(scales,np.median([r['counts'] for r in random],axis=0),label='Random median');ax.set_xscale('log');ax.set_xlabel('Observation scale');ax.set_ylabel('Source-seeded minima');ax.legend()
ax=axs[1]
for j,s in enumerate(reps):
 gr,_,_=detect(x,s);ax.scatter(np.full(len(x),j),x@np.array([1,.23,.2]),s=10,alpha=.3)
 for g in gr:ax.scatter(j,(x[list(g)]@np.array([1,.23,.2])).mean(),s=25*len(g))
ax.set_xticks(range(4),[str(s) for s in reps]);ax.set_xlabel('Observation scale');ax.set_ylabel('Projected member centroid');ax.set_title('Groups (size = membership)')
ax=axs[2];ax.bar(['Geometric','Negative E','10× speed\nnegative E'],[summary['groups'],summary['bound'],summary['fast_bound']]);ax.set_ylabel('Group occurrences across snapshots');ax.set_title('Same positions, different energy');fig.tight_layout();fig.savefig(OUT/'circumpunct_multiscale_49.png',dpi=160);plt.close(fig)
print(json.dumps(dict(plateau={k:[min(v),max(v),len(v)] if v else [] for k,v in plateau.items()},gridcheck=gridcheck,paircheck=paircheck,covariance=matches,structured_violations=violations(rows),random_chains=sum(r['chain'] for r in random),random_balanced=sum(r['balanced'] for r in random),random_violations=sum(r['violations']>0 for r in random),summary=summary),indent=2))
