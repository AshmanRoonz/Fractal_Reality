import numpy as np
import networkx as nx
from scipy.sparse.csgraph import shortest_path
from scipy.linalg import eigvalsh
from math import exp
import json
from pathlib import Path

def anneal(n,k,seed,steps):
    rng=np.random.default_rng(seed)
    g=nx.random_regular_graph(k,n,seed=seed)
    assert nx.is_connected(g)
    adj=[set(g[i]) for i in range(n)]; edges=list(g.edges()); accepted=0
    for step in range(steps):
        i,j=rng.integers(len(edges),size=2)
        a,b=edges[i]; c,d=edges[j]
        if rng.random()<.5:c,d=d,c
        if len({a,b,c,d})<4 or c in adj[a] or d in adj[b]:continue
        lost=len(adj[a]&adj[b])+len(adj[c]&adj[d])
        adj[a].remove(b);adj[b].remove(a);adj[c].remove(d);adj[d].remove(c)
        gain=len(adj[a]&adj[c])+len(adj[b]&adj[d])
        delta=gain-lost; beta=0.2+3.8*step/(steps-1)
        if delta>=0 or rng.random()<exp(beta*delta):
            adj[a].add(c);adj[c].add(a);adj[b].add(d);adj[d].add(b)
            seen={a}; stack=[a]
            while stack:
                for v in adj[stack.pop()]-seen:
                    seen.add(v);stack.append(v)
            if len(seen)==n:
                edges[i]=(a,c);edges[j]=(b,d);accepted+=1;continue
            adj[a].remove(c);adj[c].remove(a);adj[b].remove(d);adj[d].remove(b)
        adj[a].add(b);adj[b].add(a);adj[c].add(d);adj[d].add(c)
    final=nx.Graph();final.add_nodes_from(range(n));final.add_edges_from(edges)
    assert nx.is_connected(final) and set(dict(final.degree()).values())=={k}
    return g,final,accepted

def metrics(g):
    n=len(g); a=nx.to_numpy_array(g); dist=shortest_path(a,directed=False,unweighted=True)
    balls=[float(np.mean(np.sum(dist<=r,axis=1))) for r in range(1,6)]
    lam=np.maximum(eigvalsh(np.diag(a.sum(axis=1))-a),0)
    ts=np.array([.25,.5,1,2,4,8]); w=np.exp(-ts[:,None]*lam[None,:]); ds=2*ts*(w@lam)/w.sum(axis=1)
    return dict(clustering=nx.average_clustering(g),diameter=int(dist.max()),mean_dist=float(dist.sum()/(n*(n-1))),balls=balls,growth_2_4=float(np.log(balls[3]/balls[1])/np.log(2)),gap=float(lam[1]),ds=ds.tolist(),triangles=sum(nx.triangles(g).values())//3)

def main():
    out={}
    for n in [216,512]:
        for k in [4,6,8]:
            runs=[]
            for seed in [11,22,33]:
                g,h,a=anneal(n,k,seed,steps=10000 if n==216 else 16000)
                runs.append(dict(initial=metrics(g),final=metrics(h),accepted=a))
            out[f'{n}-{k}']=runs
            print(n,k,[(round(r['initial']['clustering'],3),round(r['final']['clustering'],3),r['initial']['diameter'],r['final']['diameter'],round(r['final']['growth_2_4'],2)) for r in runs],flush=True)
    for shape in [(12,18),(6,6,6),(16,32),(8,8,8)]:
        out[f'torus-{shape}']=metrics(nx.grid_graph(dim=shape,periodic=True))
    Path(__file__).with_name('circumpunct_emergent_graph_results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
