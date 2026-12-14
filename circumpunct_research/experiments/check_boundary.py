import numpy as np, json
from pathlib import Path
from fractal_boundary_timescales import run,planted,membership,flux,eig
from sklearn.metrics import adjusted_rand_score
p=Path(__file__).with_name('fractal_boundary_timescales_results.json'); results=json.loads(p.read_text())
for mode,rows in results.items():
 for r in rows:
  k,j=r['fine_k'],r['coarse_k']; seed=r['seed']
  if not j:continue
  a,b=planted(seed,96) if mode=='planted_positive' else run(seed,beta=8,broad=.2,floor=.001,mode=mode)
  m=membership(a,k,seed); h=membership(flux(a,m),j,seed); f=m.argmax(1); coarse=h.argmax(1); g=coarse[f]
  # Between-fine-group density, same greater group vs different greater group.
  # Pairwise block means weighted equally, so size alone cannot produce a ratio.
  def metrics(w):
   z=np.eye(k)[f]; n=z.sum(0); den=z.T@w@z/np.maximum(np.outer(n,n),1e-30)
   u,v=np.triu_indices(k,1); good=(n[u]>0)&(n[v]>0); u,v=u[good],v[good]; vals=den[u,v]; inside=coarse[u]==coarse[v]; out=~inside
   if not inside.any() or not out.any():return None
   ratio=float(vals[inside].mean()/vals[out].mean()); rng=np.random.default_rng(seed+4567); null=[]
   for _ in range(999):
    cc=rng.permutation(coarse); mask=cc[u]==cc[v];
    if mask.any() and (~mask).any():null.append(vals[mask].mean()/vals[~mask].mean())
   return dict(ratio=ratio,p=float((1+sum(x>=ratio-1e-12 for x in null))/(1+len(null))),fine_sizes=n.astype(int).tolist(),coarse_fine_counts=np.bincount(coarse,minlength=j).tolist())
  r['boundary_train']=metrics(a);r['boundary_test']=metrics(b)
  r['timescale_ratio']=float((1-r['eigenvalues'][k-1])/max(1-r['eigenvalues'][j-1],1e-12))
  r['structural']=bool(r['qualified'] and r['boundary_test'] and r['boundary_test']['ratio']>=2 and r['boundary_test']['p']<=.05 and sum(x>=2 for x in r['boundary_test']['coarse_fine_counts'])>=2)
 print(mode,'nested',sum(r['coarse_k']>0 for r in rows),'structural',sum(r.get('structural',False) for r in rows), 'ratios',[(r['seed'],round(r['boundary_test']['ratio'],2),round(r['boundary_test']['p'],3),r['boundary_test']['coarse_fine_counts']) for r in rows if r.get('boundary_test')],flush=True)
p.write_text(json.dumps(results,indent=2))
