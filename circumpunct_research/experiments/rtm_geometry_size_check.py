"""Finite-size check for emergent geometry. Run with OPENBLAS_NUM_THREADS=1."""
import csv
from pathlib import Path
import numpy as np
import networkx as nx
import rtm_emergent_geometry as m
rows=[]
for side in [8,12]:
    m.N=side**3;m.STEPS=30*m.N
    for seed in range(3):
        q=np.random.default_rng(seed+500).integers(-1,2,m.N);g=nx.random_regular_graph(m.DEG,m.N,seed=seed)
        for mode,tri,hom in [('random',0,0),('closure',2,0),('combined',2,2)]:
            h,acc=(g,0) if mode=='random' else m.rewire(g,q,seed+100,tri,hom)
            rows.append(dict(N=m.N,**m.metrics(h,q,mode,seed,acc)))
    g=m.lattice((side,)*3,[(1,0,0),(0,1,0),(0,0,1)])
    rows.append(dict(N=m.N,**m.metrics(g,q,'3D cubic',0)))
    for mode in ['random','closure','combined','3D cubic']:
        rs=[r for r in rows if r['N']==m.N and r['mode']==mode]
        print(m.N,mode,[round(float(np.mean([r[k] for r in rs])),2) for k in ['clustering','ball_4','d_4','d_8','d_16','d_32','d_64']],flush=True)
with Path(__file__).with_name('rtm_geometry_size_check_results.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
