"""Exact and numerical boundary/transport benchmarks, no fitted dimension."""
import csv, math
from pathlib import Path
from collections import defaultdict
import networkx as nx
import numpy as np
ROOT=Path(__file__).parent

def boundary(chain):
    out=defaultdict(int)
    for simplex,c in chain.items():
        if len(simplex)<2: continue
        for i in range(len(simplex)):
            out[simplex[:i]+simplex[i+1:]]+=c*(-1)**i
    return {s:c for s,c in out.items() if c}

for d in range(2,7):
    b=boundary({tuple(range(d+1)):1}); bb=boundary(b)
    assert not bb
    print('simplex',d,'facets',len(b),'residual',len(bb))
rows=[]
for N in [2**12,2**24]:
    for d in range(1,5):
        L=round(N**(1/d)); assert L**d==N
        A=2*d*L**(d-1)
        # Each of 2d directions has attempt rate 1/(2d), with blocked attempts reflected.
        # Product of paths; exact smallest nonzero relaxation eigenvalue.
        lam=2*math.sin(math.pi/(2*L))**2/d
        tau=1/lam
        rows.append(dict(N=N,d=d,L=L,boundary=A,interface_fraction=A/(2*d*N),relaxation_time=tau,exchange_to_relaxation= tau/L))
with (ROOT/'fractal_boundary_results.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
for r in rows: print(r)
for N in [2**12,2**24]:
    subset=[r for r in rows if r['N']==N]
    for w in [0,1e-9,1e-6,1e-4,1e-3,1e-2,1]:
        winner=min(subset,key=lambda r:r['interface_fraction']+w*r['relaxation_time'])
        print('N,w,winner',N,w,winner['d'])
    for a,b in zip(subset,subset[1:]):
        w=(b['interface_fraction']-a['interface_fraction'])/(a['relaxation_time']-b['relaxation_time'])
        print('adjacent crossing',N,a['d'],b['d'],w)
# Check finite graphs without requiring any geometric embedding to define the relationships.
for name,G in [('triangle',nx.complete_graph(3)),('tetrahedron graph',nx.complete_graph(4)),('K5',nx.complete_graph(5)),('K6',nx.complete_graph(6)),('K3,3',nx.complete_bipartite_graph(3,3)),('octahedron',nx.octahedral_graph())]:
    print('planarity',name,G.number_of_nodes(),G.number_of_edges(),nx.check_planarity(G)[0])
# Moment-curve determinant for all quadruples of six distinct vertices.
from itertools import combinations
pts=[(1,t,t*t,t*t*t) for t in range(6)]
dets=[round(np.linalg.det(np.array([pts[i] for i in q],dtype=float))) for q in combinations(range(6),4)]
assert min(dets)>0
print('six vertices: quadruples',len(dets),'minimum determinant',min(dets))
