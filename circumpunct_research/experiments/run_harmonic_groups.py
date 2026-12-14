from harmonic_groups import *
from collections import Counter
for name,condition,K,adapt in [('banded adaptive','bands',3,True),('banded fixed','bands',3,False),('banded uncoupled','bands',0,False),('continuous adaptive','uniform',3,True),('identical adaptive','identical',3,True),('banded high coupling','bands',12,True)]:
    rows=[]; sizes=[]
    for seed in range(8):
        w,f,b,C,A,gs,ph=simulate(seed,condition,K,adapt)
        mask=np.triu(np.ones_like(C,bool),1)
        masks=[(f[:,None]==f)&mask,(b[:,None]==b)&(f[:,None]!=f)&mask,(b[:,None]!=b)&mask]
        a,bb=gs[0],gs[3]
        rows.append([len(np.unique(a)),len(np.unique(bb)),adjusted_rand_score(f,a),adjusted_rand_score(b,bb),*([C[m].mean() for m in masks]),C[mask].mean(),np.abs(np.exp(1j*ph).mean(axis=1)).mean()])
        sizes.append((tuple(sorted(np.unique(a,return_counts=True)[1])),tuple(sorted(np.unique(bb,return_counts=True)[1]))))
    arr=np.array(rows)
    print(name, 'mean',np.round(arr.mean(0),3),'sd',np.round(arr.std(0),3),'sizes',Counter(sizes),flush=True)
