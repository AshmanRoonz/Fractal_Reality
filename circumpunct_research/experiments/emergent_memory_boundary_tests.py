"""Stress-test category allocation under increasing within-family variability."""
import numpy as np,csv
from pathlib import Path
from emergent_memory_wholes import learn
rows=[]
for flips in [2,4,6,8]:
 for threshold in [.60,.72,.85]:
  for seed in range(120,132):
   rng=np.random.default_rng(seed);centers=[]
   while len(centers)<6:
    p=rng.choice([-1,1],24)
    if all(abs(p@q)<=8 for q in centers):centers.append(p)
   X=np.repeat(centers,12,axis=0);labels=np.repeat(np.arange(6),12)
   for x in X:x[rng.choice(24,flips,False)]*=-1
   perm=rng.permutation(len(X));X=X[perm];labels=labels[perm]
   groups,ids=learn(X,threshold);tr=np.triu_indices(len(X),1)
   s=(labels[:,None]==labels)[tr];b=(ids[:,None]==ids)[tr];tp=np.sum(s&b)
   rows.append(dict(flips=flips,threshold=threshold,seed=seed,modules=len(groups),precision=tp/max(np.sum(b),1),recall=tp/np.sum(s)))
with open(Path(__file__).parent/'emergent_memory_boundary_tests.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
for flips in [2,4,6,8]:
 for th in [.60,.72,.85]:
  a=[r for r in rows if r['flips']==flips and r['threshold']==th]
  print(flips,th,*(round(np.mean([r[k] for r in a]),3) for k in ['modules','precision','recall']))
