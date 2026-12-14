"""Coordinate-free, degree-preserving network rewiring; finite graph diffusion.
Run: OPENBLAS_NUM_THREADS=1 python rtm_emergent_geometry.py
Requires numpy, scipy, networkx. Writes CSV alongside this script.
"""
import csv, itertools, math
from pathlib import Path
import numpy as np
import networkx as nx
from scipy.linalg import eigvalsh
from scipy.sparse.csgraph import shortest_path
N=1000; DEG=6; SEEDS=range(6); STEPS=30000
TIMES=np.array([1,2,4,8,16,32,64],float)

def rewire(g,q,seed,triangle,homophily):
    rng=np.random.default_rng(seed); adj=[set(g[i]) for i in range(N)]; accept=0
    for _ in range(STEPS):
        a=int(rng.integers(N)); m=int(rng.choice(sorted(adj[a])))
        c=int(rng.choice(sorted(adj[m])))
        if c==a or c in adj[a]: continue
        b=int(rng.choice(sorted(adj[a]))); d=int(rng.choice(sorted(adj[c])))
        if len({a,b,c,d})<4 or d in adj[b]: continue
        old=len(adj[a]&adj[b])+len(adj[c]&adj[d]);
        adj[a].remove(b);adj[b].remove(a);adj[c].remove(d);adj[d].remove(c)
        new=len(adj[a]&adj[c])+len(adj[b]&adj[d]);
        ds=int(q[a]==q[c])+int(q[b]==q[d])-int(q[a]==q[b])-int(q[c]==q[d])
        gain=triangle*(new-old)+homophily*ds
        if gain>=0 or rng.random()<math.exp(gain):
            adj[a].add(c);adj[c].add(a);adj[b].add(d);adj[d].add(b);accept+=1
        else:
            adj[a].add(b);adj[b].add(a);adj[c].add(d);adj[d].add(c)
    out=nx.Graph();out.add_nodes_from(range(N));out.add_edges_from((i,j) for i in range(N) for j in adj[i] if i<j)
    assert all(d==DEG for _,d in out.degree())
    return out,accept

def lattice(shape,steps):
    g=nx.Graph(); coords=list(itertools.product(*(range(n) for n in shape))); idx={x:i for i,x in enumerate(coords)}
    g.add_nodes_from(range(N))
    for x,i in idx.items():
        for step in steps:
            y=tuple((a+b)%n for a,b,n in zip(x,step,shape));g.add_edge(i,idx[y])
    assert all(d==DEG for _,d in g.degree())
    return g

def metrics(g,q,mode,seed,accept=0):
    a=nx.to_scipy_sparse_array(g,nodelist=range(N),dtype=float,format='csr'); l=np.eye(N)-a.toarray()/DEG
    lam=np.maximum(eigvalsh(l,check_finite=False),0); w=np.exp(-TIMES[:,None]*lam)
    ret=w.mean(1); dim=2*TIMES*(w@lam)/w.sum(1)
    ccs=list(nx.connected_components(g)); rng=np.random.default_rng(seed+1000)
    from scipy.sparse import csr_matrix
    # csgraph requires 32-bit indices for this scipy version
    a=csr_matrix(a); a.indices=a.indices.astype(np.int32);a.indptr=a.indptr.astype(np.int32)
    dist=shortest_path(a,directed=False,unweighted=True,indices=rng.choice(N,64,replace=False))
    row=dict(mode=mode,seed=seed,accepted=accept,clustering=nx.average_clustering(g),components=len(ccs),largest=max(map(len,ccs))/N,same_state=np.mean([q[i]==q[j] for i,j in g.edges]),gap=lam[1])
    for r in [1,2,3,4,5,6,8]: row[f'ball_{r}']=np.mean((dist<=r).sum(1))
    for t,p,d in zip(TIMES,ret,dim): row[f'P_{int(t)}']=p;row[f'd_{int(t)}']=d
    return row

def main():
    rows=[]
    for seed in SEEDS:
        q=np.random.default_rng(seed+500).integers(-1,2,N);g=nx.random_regular_graph(DEG,N,seed=seed)
        rows.append(metrics(g,q,'random',seed))
        for mode,tri,hom in [('closure',2,0),('homophily',0,2),('combined',2,2)]:
            h,acc=rewire(g,q,seed+100,tri,hom);rows.append(metrics(h,q,mode,seed,acc))
        print('seed',seed,flush=True)
    q=np.random.default_rng(500).integers(-1,2,N)
    for mode,shape,steps in [('1D ring',(1000,),[(1,),(2,),(3,)]),('2D triangular',(25,40),[(1,0),(0,1),(1,1)]),('3D cubic',(10,10,10),[(1,0,0),(0,1,0),(0,0,1)])]:
        rows.append(metrics(lattice(shape,steps),q,mode,0))
    p=Path(__file__).with_name('rtm_emergent_geometry_results.csv');
    with p.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    import collections
    by=collections.defaultdict(list)
    for r in rows:by[r['mode']].append(r)
    for mode,rs in by.items():
        keys=['clustering','components','largest','same_state','gap','ball_2','ball_4','ball_6']+[f'd_{int(t)}' for t in TIMES]
        print(mode, {k:round(float(np.mean([r[k] for r in rs])),3) for k in keys})
if __name__=='__main__':main()
