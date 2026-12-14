"""Exact six-vertex flag-complex enumeration, with a local closure score.
No spatial coordinates. Gibbs probabilities are equilibrium weights, not trajectories.
"""
from itertools import combinations
from collections import Counter
from math import exp
from pathlib import Path
import csv
N=6
edges=list(combinations(range(N),2)); idx={e:i for i,e in enumerate(edges)}
def mask(s): return sum(1<<idx[e] for e in combinations(s,2))
cliques={k:[(s,mask(s)) for s in combinations(range(N),k)] for k in range(2,5)}
def rank(cols):
    basis={}
    for c in cols:
        while c:
            k=c.bit_length()-1
            if k in basis: c^=basis[k]
            else: basis[k]=c; break
    return len(basis)
tri_idx={s:i for i,(s,m) in enumerate(cliques[3])}
counts=Counter(); by_score=Counter()
for g in range(1<<len(edges)):
    e=g.bit_count(); tris=[(s,m) for s,m in cliques[3] if g&m==m]
    tets=[s for s,m in cliques[4] if g&m==m]
    b2=len(tris)-rank(m for s,m in tris)-rank(sum(1<<tri_idx[t] for t in combinations(s,3)) for s in tets)
    counts[e,'total']+=1; counts[e,'b2_positive']+=b2>0
    if e==12:
        defect=sum((sum(bool(m&(1<<i)) for s,m in tris)-2)**2 for i in range(15) if g&(1<<i))
        by_score[len(tris),defect,b2>0]+=1
out=Path(__file__).parent
with (out/'fractal_boundary_closure_results.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['edges','graphs','graphs_with_H2']);w.writerows((e,counts[e,'total'],counts[e,'b2_positive']) for e in range(16))
print('H2 by edges:',[(e,counts[e,'b2_positive']) for e in range(16) if counts[e,'b2_positive']]); print('12-edge score groups:',sorted(by_score.items()))
with (out/'fractal_boundary_closure_weights.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['beta','triangle_reward_H2_probability','closure_reward_H2_probability'])
    for beta in [0,.25,.5,1,2,4]:
        def prob(fn):
            a=sum(n*exp(fn(t,d)) for (t,d,h),n in by_score.items() if h); z=sum(n*exp(fn(t,d)) for (t,d,h),n in by_score.items());return a/z
        row=[beta,prob(lambda t,d:beta*t),prob(lambda t,d:-beta*d)];w.writerow(row);print(row)
