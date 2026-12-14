"""Coordinate-free edge-substitution test; reliability from exact edge-state enumeration."""
import itertools, math, csv
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

MOTIFS = {'chain':(1,[]),'diamond':(2,[]),'crosswoven diamond':(2,[(2,3)]),'four parallel branches':(4,[]),'three crosswoven branches':(3,[(2,3),(3,4)]),'eight parallel branches':(8,[])}
def motif(q,ties):
    return [(a,i) for i in range(2,q+2) for a in (0,1)]+ties

def connected_counts(edges,n):
    counts=np.zeros(len(edges)+1,dtype=int)
    for flags in itertools.product((0,1), repeat=len(edges)):
        parent=list(range(n))
        def root(a):
            while parent[a]!=a: a=parent[a]
            return a
        for (a,b),f in zip(edges,flags):
            if f: parent[root(a)]=root(b)
        if root(0)==root(1): counts[sum(flags)]+=1
    return counts

def reliability(p,c):
    E=len(c)-1
    return sum(int(v)*p**k*(1-p)**(E-k) for k,v in enumerate(c))

def expand(edges,n,base,q):
    new=[]
    for a,b in edges:
        ids=[a,b]+list(range(n,n+q)); n+=q
        new.extend((ids[i],ids[j]) for i,j in base)
    return new,n

def conductance(edges,n):
    a,b=np.asarray(edges).T
    L=coo_matrix((np.concatenate([np.ones(len(a)),np.ones(len(a)),-np.ones(len(a)),-np.ones(len(a))]),(np.concatenate([a,b,a,b]),np.concatenate([a,b,b,a]))),shape=(n,n)).tocsr()
    v=np.zeros(n);v[0]=1
    if n>2: v[2:]=spsolve(L[2:,2:],-L[2:,0].toarray().ravel())
    return float((L@v)[0])

rows=[]
for name,(q,ties) in MOTIFS.items():
    base=motif(q,ties); E=len(base); c=connected_counts(base,q+2)
    threshold=1.0 if q==1 else brentq(lambda p:reliability(p,c)-p,1e-7,1-1e-7)
    edges=[(0,1)]; n=2; p=.6
    for level in range(5):
        g=conductance(edges,n); expected=(q/2)**level
        assert np.isclose(g,expected,rtol=1e-10,atol=1e-10), (name,level,g,expected)
        rows.append(dict(motif=name,level=level,edges=len(edges),vertices=n,cycle_rank=len(edges)-n+1,terminal_distance=2**level,growth_exponent=math.log2(E),conductance=g,reliability_at_initial_0_6=p,critical_reliability=threshold))
        if level<4: edges,n=expand(edges,n,base,q); p=reliability(p,c)
    print(name,'d',math.log2(E),'G factor',q/2,'p*',threshold,'p4',p,'counts',c)
path=Path(__file__).with_name('fractal_trinity_network_results.csv')
with path.open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
