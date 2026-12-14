"""Adaptive Kuramoto experiment. Run with OPENBLAS_NUM_THREADS=1."""
import numpy as np,json
from pathlib import Path
from scipy.cluster.hierarchy import linkage,fcluster
from scipy.spatial.distance import squareform
from sklearn.metrics import adjusted_rand_score
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
N=64; dt=.05; KS=[.8,1.6,3.2]; SEEDS=range(8)
def analyze(ph,w,omega):
 ph=np.array(ph); z=np.exp(1j*ph); coh=np.abs(z.T@z.conj()/len(z)); d=np.clip(1-coh,0,1);np.fill_diagonal(d,0)
 tree=linkage(squareform(d,checks=False),method='average');fine=fcluster(tree,.1,criterion='distance');coarse=fcluster(tree,.35,criterion='distance')
 fc=np.bincount(fine);cc=np.bincount(coarse);iu=np.triu_indices(N,1);a=fine[iu[0]]==fine[iu[1]];b=w[iu]
 freq=(ph[-1]-ph[0])/((len(ph)-1)*4*dt); natural_gap=np.abs(omega[iu[0]]-omega[iu[1]]); actual_gap=np.abs(freq[iu[0]]-freq[iu[1]]); eligible=natural_gap>.05
 branches=sum(sum(fc[f]>=3 for f in np.unique(fine[coarse==c]))>=2 for c in np.unique(coarse))
 return dict(entrained=float(np.mean((actual_gap[eligible]<.005)&(coh[iu][eligible]>=.9))),order=float(np.abs(z.mean(axis=1)).mean()),locked=float(np.mean(coh[iu]>=.9)),fine_sizes=sorted(fc[1:].tolist(),reverse=True),coarse_sizes=sorted(cc[1:].tolist(),reverse=True),branches=int(branches),within=float(b[a].mean()) if a.any() else None,between=float(b[~a].mean()) if (~a).any() else None),fine,coarse,coh

def run(seed,k,adaptive,detail=False):
 rng=np.random.default_rng(seed);omega=rng.uniform(-1,1,N);theta=rng.uniform(-np.pi,np.pi,N);w=np.full((N,N),.5);np.fill_diagonal(w,0)
 samples={x:[] for x in ('pre1','pre2','post1','post2')};weights={};trace=[]
 for step in range(2800):
  t=step*dt
  if step==1600:
   ix=rng.choice(N,N//4,replace=False);theta[ix]=rng.uniform(-np.pi,np.pi,len(ix))
  c=np.cos(theta);s=np.sin(theta)
  if adaptive:
   target=.5*(1+np.outer(c,c)+np.outer(s,s));np.fill_diagonal(target,0);target*=.5*N*(N-1)/target.sum();w+=dt/4*(target-w)
  theta+=dt*(omega+k/N*(c*(w@s)-s*(w@c)))
  if step%4==0:
   trace.append((t,float(abs(np.exp(1j*theta).mean()))))
   for name,lo,hi in [('pre1',40,60),('pre2',60,80),('post1',100,120),('post2',120,140)]:
    if lo<=t<hi:samples[name].append(theta.copy());weights[name]=w.copy()
 r={};labels={};cs={}
 for name in samples:
  r[name],f,c,cs[name]=analyze(samples[name],weights[name],omega);labels[name]=(f,c)
 for idx,label in enumerate(('fine','coarse')):
  for a,b in [('pre1','pre2'),('pre2','post2'),('post1','post2')]:r[f'{label}_ARI_{a}_{b}']=float(adjusted_rand_score(labels[a][idx],labels[b][idx]))
 r.update(seed=seed,K=k,adaptive=adaptive)
 return (r,cs,labels,trace,omega) if detail else r

def main():
 results=[run(s,0,False) for s in SEEDS]+[run(s,k,a) for k in KS for a in (False,True) for s in SEEDS]
 (OUT/'circumpunct_hierarchy_results.json').write_text(json.dumps(results,indent=2))
 for k in KS:
  for a in (False,True):
   rs=[r for r in results if r['K']==k and r['adaptive']==a]
   print(k,a,'R',np.mean([r['pre2']['order'] for r in rs]),'locked',np.mean([r['pre2']['locked'] for r in rs]),'groups',np.mean([sum(s>=3 for s in r['pre2']['fine_sizes']) for r in rs]),'branch',[r['pre2']['branches'] for r in rs],'ARI',np.mean([r['fine_ARI_pre2_post2'] for r in rs]),'preARI',np.mean([r['fine_ARI_pre1_pre2'] for r in rs]),'sizes',[r['pre2']['fine_sizes'][:5] for r in rs],flush=True)
 fig,ax=plt.subplots(2,3,figsize=(12,7),constrained_layout=True)
 for i,a in enumerate((False,True)):
  r,cs,l,tr,om=run(0,1.6,a,True);order=np.lexsort((om,l['pre2'][0],l['pre2'][1]));tr=np.array(tr)
  for j,key in enumerate(('pre2','post2')):
   im=ax[i,j].imshow(cs[key][np.ix_(order,order)],vmin=0,vmax=1,cmap='viridis');ax[i,j].set_title(('Fixed' if not a else 'Adaptive')+' / '+('before' if j==0 else 'after'));ax[i,j].set_xlabel('Oscillator (pre-reset ordering)')
  ax[i,2].plot(tr[:,0],tr[:,1]);ax[i,2].axvline(80,ls='--',color='gray');ax[i,2].set_ylim(0,1);ax[i,2].set_title('Global phase coherence');ax[i,2].set_xlabel('Time');ax[i,2].set_ylabel('Order parameter')
 fig.colorbar(im,ax=ax[:,:2],shrink=.75,label='Pairwise phase locking');fig.suptitle('Adaptive resonance: seed 0, K=1.6, 25% phase reset at t=80');fig.savefig(OUT/'circumpunct_hierarchy_test.png',dpi=160);plt.close(fig)
if __name__=='__main__':main()
