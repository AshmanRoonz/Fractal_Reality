import numpy as np, json
from numba import njit
from scipy.sparse.csgraph import connected_components
from scipy.sparse import csr_matrix
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent
M=np.array([1,1,2,1,3,2,3,1,4]); N=np.array([1,2,1,3,1,3,2,4,1]); dt=.05
@njit(cache=True)
def step(x,edges,deg,r,s,mode,K):
 f=np.zeros(len(x))
 for e in range(len(edges)):
  i,j=edges[e]; w=np.zeros(9); sn=np.zeros(9)
  for h in range(9):
   p=M[h]*x[i]-N[h]*x[j]; sn[h]=np.sin(p)
   r[e,h]+=(dt/4)*(np.cos(p)-r[e,h]);s[e,h]+=(dt/4)*(sn[h]-s[e,h])
   if mode==0:w[h]=1. if h==0 else 0.
   elif mode==1:w[h]=1/9
   else:w[h]=max(0.,(np.sqrt(r[e,h]**2+s[e,h]**2)-.35)/.65)**4
  d=max(1.,w.sum())
  for h in range(9):
   v=K*w[h]*sn[h]/(d*(M[h]**2+N[h]**2));f[i]-=v*M[h]/max(1.,deg[i]);f[j]+=v*N[h]/max(1.,deg[j])
 return f
@njit(cache=True)
def run(x,omega,edges,mode,K,shock,mapping,ge,KG):
 n=len(x); deg=np.zeros(n); ng=max(0,mapping.max()+1); gd=np.zeros(ng); cnt=np.zeros(ng); gp=np.zeros(ng)
 for i,j in edges:deg[i]+=1;deg[j]+=1
 for i,j in ge:gd[i]+=1;gd[j]+=1
 for i in range(n):
  if mapping[i]>=0:cnt[mapping[i]]+=1;gp[mapping[i]]+=x[i]
 for g in range(ng):gp[g]/=cnt[g]
 r=np.zeros((len(edges),9));s=r.copy();gr=np.zeros((len(ge),9));gs=gr.copy();H=np.zeros((401,n));G=np.zeros((401,ng));H[0]=x;G[0]=gp
 for t in range(4000):
  if t==2000:
   x+=shock
   for i in range(n):
    if mapping[i]>=0:gp[mapping[i]]+=shock[i]/cnt[mapping[i]]
  d=omega+step(x,edges,deg,r,s,mode,K if t>=200 else 0.)
  gf=step(gp,ge,gd,gr,gs,2,KG if t>=200 else 0.)
  for i in range(n):
   if mapping[i]>=0:d[i]+=gf[mapping[i]]
  x+=dt*d
  for i in range(n):
   if mapping[i]>=0:gp[mapping[i]]+=dt*d[i]/cnt[mapping[i]]
  if (t+1)%10==0:H[(t+1)//10]=x;G[(t+1)//10]=gp
 return H,G

def locked(H,e):
 ans=[]
 for v in [H[-121:-61],H[-60:]]:
  p=v[:,e[:,0],None]*M-v[:,e[:,1],None]*N
  ans.append((abs(np.exp(1j*p).mean(0))>.95)&(abs(p[-1]-p[0])/((len(v)-1)*.5)<.035))
 return ans[0]&ans[1]

def groups(H,e):
 a=e[locked(H,e)[:,0]];adj=np.zeros((H.shape[1],H.shape[1]));adj[a[:,0],a[:,1]]=1;adj+=adj.T
 _,lab=connected_components(csr_matrix(adj));gg=[np.flatnonzero(lab==i) for i in np.unique(lab)];gg=[g for g in gg if len(g)>=3];mp=np.full(H.shape[1],-1)
 for j,g in enumerate(gg):mp[g]=j
 ge=np.array(sorted({tuple(sorted((mp[i],mp[j]))) for i,j in e if mp[i]>=0 and mp[j]>=0 and mp[i]!=mp[j]}),dtype=np.int64).reshape(-1,2)
 return gg,mp,ge

def main():
 results=[];higher=[];empty=np.empty((0,2),dtype=np.int64);n=36;example=None
 for pop in ['near_harmonic','uniform']:
  for seed in range(6):
   rng=np.random.default_rng(seed+100*(pop=='uniform'));omega=np.repeat([.93,1.91,2.96],12)+rng.normal(0,.065,n) if pop=='near_harmonic' else rng.uniform(.65,3.25,n);rng.shuffle(omega);x=rng.uniform(-np.pi,np.pi,n);e=np.argwhere(np.triu(rng.random((n,n))<.28,1));shock=np.zeros(n);ids=rng.choice(n,n//4,False);shock[ids]=rng.uniform(-np.pi,np.pi,len(ids));det=abs(omega[e[:,0]]-omega[e[:,1]])>.08
   for mode,name in enumerate(['ordinary','fixed_harmonic','adaptive_harmonic']):
    H,G=run(x.copy(),omega,e,mode,3.2,shock,np.full(n,-1),empty,0.);l=locked(H,e);results.append(dict(pop=pop,seed=seed,model=name,eligible=int(det.sum()),harmonic=int((l[:,1:].any(1)&det).sum()),ordinary=int(l[:,0].sum()),edges=len(e)))
    if mode!=2:continue
    gg,mp,ge=groups(H,e)
    if len(gg)<2 or not len(ge):continue
    for name,ks,kg in [('readout',3.2,0.),('recursive',3.2,3.2),('extra_flat',6.4,0.)]:
     h,g=run(H[-1].copy(),omega,e,2,ks,shock,mp,ge,kg);ll=locked(g,ge);coh=np.mean([abs(np.exp(1j*h[-120:,a]).mean(1)).mean() for a in gg]);higher.append(dict(pop=pop,seed=seed,model=name,sizes=[len(a) for a in gg],edges=len(ge),harmonic=int(ll[:,1:].any(1).sum()),ordinary=int(ll[:,0].sum()),coherence=float(coh),freq=((g[-1]-g[-60])/29.5).tolist()))
     if name=='recursive' and example is None:example=(g,gg)
   print(pop,seed,flush=True)
 (P/'circumpunct_local_resonance_results.json').write_text(json.dumps(dict(parameters=dict(n=n,steps=4000,dt=dt,seeds_per_population=6,channels=list(zip(M.tolist(),N.tolist())),coupling=3.2,edge_probability=.28),stage1=results,stage2=higher),indent=2))
 fig,ax=plt.subplots(figsize=(8,4.5));xx=np.arange(3)
 for i,pop in enumerate(['near_harmonic','uniform']):
  vals=[]
  for name in ['ordinary','fixed_harmonic','adaptive_harmonic']:
   rr=[r for r in results if r['pop']==pop and r['model']==name];vals.append(np.mean([100*r['harmonic']/r['eligible'] for r in rr]));print(pop,name,vals[-1],np.mean([r['ordinary'] for r in rr]))
  ax.bar(xx+(i-.5)*.34,vals,.34,label=pop.replace('_',' '))
 ax.set_xticks(xx,['Ordinary','Fixed harmonics','Adaptive harmonics']);ax.set_ylabel('Nontrivially locked eligible edges (%)');ax.set_title('Local harmonic discovery (6 seeds per population)');ax.legend();fig.tight_layout();fig.savefig(P/'circumpunct_local_resonance.png',dpi=160);plt.close(fig)
 for pop in ['near_harmonic','uniform']:
  for name in ['readout','recursive','extra_flat']:
   rr=[r for r in higher if r['pop']==pop and r['model']==name];print('HIGHER',pop,name,len(rr),[(r['sizes'],r['harmonic'],r['edges']) for r in rr],np.mean([r['coherence'] for r in rr]) if rr else None)
 if example:
  g,gg=example;fig,ax=plt.subplots(figsize=(8,4.5));t=np.arange(len(g)-20)*.5+5
  for i,a in enumerate(gg):ax.plot(t,(g[20:,i]-g[:-20,i])/10,label=f'Group {i+1} (n={len(a)})')
  ax.axvline(100,ls='--',color='gray',label='Disruption');ax.set(xlabel='Time',ylabel='Rolling frequency',title='Example: group-level feedback');ax.legend();fig.tight_layout();fig.savefig(P/'circumpunct_local_resonance_groups.png',dpi=160);plt.close(fig)
if __name__=='__main__':main()
