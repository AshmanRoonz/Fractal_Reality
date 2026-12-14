"""Coordinate-free local loop-driven rewiring; finite-size diagnostics, not a spacetime derivation."""
import math, random, csv
from pathlib import Path
import numpy as np
import networkx as nx
from scipy.sparse.csgraph import shortest_path
from scipy.linalg import eigvalsh
ROOT=Path(__file__).parent

def count_edge(g,u,v):
    a=g[u]-{v}; b=g[v]-{u}
    return len(a&b), sum(len(g[x]&b) for x in a)

def remove(g,u,v):
    t,q=count_edge(g,u,v);g[u].remove(v);g[v].remove(u);return t,q

def add(g,u,v):
    t,q=count_edge(g,u,v);g[u].add(v);g[v].add(u);return t,q

def make(l,kind,seed):
    n=l**3
    if kind=='random': G=nx.random_regular_graph(6,n,seed=seed)
    else: G=nx.convert_node_labels_to_integers(nx.grid_graph(dim=[range(l)]*3,periodic=True))
    return [set(G[i]) for i in range(n)]

def step(g,rng,wt,wq):
    a=rng.randrange(len(g));b=rng.choice(tuple(sorted(g[a])))
    c=rng.choice(tuple(sorted(g[b]-{a})));d=rng.choice(tuple(sorted(g[c]-{b})))
    if len({a,b,c,d})<4 or c in g[a] or d in g[b]:return 0
    t1,q1=remove(g,a,b);t2,q2=remove(g,c,d)
    t3,q3=add(g,a,c);t4,q4=add(g,b,d)
    ds=wt*(t3+t4-t1-t2)+wq*(q3+q4-q1-q2)
    if ds>=0 or rng.random()<math.exp(ds):return 1
    remove(g,a,c);remove(g,b,d);add(g,a,b);add(g,c,d);return 0

def metrics(g):
    n=len(g); A=np.zeros((n,n))
    for i,adj in enumerate(g): A[i,list(adj)]=1
    assert np.all(A.sum(1)==6) and np.array_equal(A,A.T)
    T,Q=map(sum,zip(*(count_edge(g,i,j) for i in range(n) for j in g[i] if i<j)))
    D=shortest_path(A,directed=False,unweighted=True)
    assert np.isfinite(D).all()
    lam=np.maximum(eigvalsh(np.eye(n)-A/6),0)
    out=dict(triangles_per_node=T/3/n,squares_per_node=Q/4/n,mean_distance=D.sum()/n/(n-1),diameter=int(D.max()),gap=lam[1])
    for r in [1,2,3,4]:out[f'ball{r}']=np.mean(np.sum(D<=r,axis=1))
    for t in [2,4,8,16,32]:out[f'ds{t}']=2*t*np.dot(lam,np.exp(-t*lam))/np.exp(-t*lam).sum()
    return out

def main():
    rows=[]
    for l in [6,8]:
        for kind in ['random','cubic']:
            for rep in range(4):
                seed=1200+l*100+rep; base=make(l,kind,seed)
                rows.append(dict(l=l,n=l**3,start=kind,rep=rep,rule='initial',attempts=0,accepted=0,**metrics(base)))
                for rule,wt,wq in [('neutral',0,0),('triangles',1,0),('squares',0,.7),('squares_no_triangles',-2,.7)]:
                    g=[s.copy() for s in base];rng=random.Random(seed+{'neutral':10,'triangles':20,'squares':30,'squares_no_triangles':40}[rule]); attempts=60*len(g)
                    acc=sum(step(g,rng,wt,wq) for _ in range(attempts))
                    rows.append(dict(l=l,n=l**3,start=kind,rep=rep,rule=rule,attempts=attempts,accepted=acc,**metrics(g)))
            print(l,kind, 'done',flush=True)
    with (ROOT/'fractal_local_rewiring.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
if __name__=='__main__':main()
