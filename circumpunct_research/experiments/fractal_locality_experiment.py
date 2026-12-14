import numpy as np, networkx as nx, math, csv
from scipy.sparse.csgraph import shortest_path
from scipy.linalg import eigvalsh
from pathlib import Path
from collections import defaultdict
rng=np.random.default_rng(20261212)
def rewire(n,k,beta,steps):
    G=nx.random_regular_graph(k,n,seed=int(rng.integers(2**32)))
    adj=[set(G[i]) for i in range(n)]; edges=list(G.edges()); m=len(edges); accepted=0
    for i,j in rng.integers(m,size=(steps,2)):
        if i==j: continue
        a,b=edges[i]; c,d=edges[j]
        if len({a,b,c,d})<4: continue
        if rng.random()<.5: c,d=d,c
        if c in adj[a] or d in adj[b]: continue
        old=len(adj[a]&adj[b])+len(adj[c]&adj[d])
        adj[a].remove(b);adj[b].remove(a);adj[c].remove(d);adj[d].remove(c)
        new=len(adj[a]&adj[c])+len(adj[b]&adj[d]); delta=new-old
        if delta>=0 or rng.random()<math.exp(beta*delta):
            adj[a].add(c);adj[c].add(a);adj[b].add(d);adj[d].add(b);edges[i]=(a,c);edges[j]=(b,d);accepted+=1
        else:
            adj[a].add(b);adj[b].add(a);adj[c].add(d);adj[d].add(c)
    G=nx.Graph();G.add_nodes_from(range(n));G.add_edges_from(edges)
    return G, accepted/steps

def measure(G):
    n=len(G); k=next(iter(dict(G.degree()).values())); A=nx.to_scipy_sparse_array(G,format='csr',dtype=float); D=shortest_path(A,directed=False,unweighted=True)
    v=[float(np.mean(np.sum(D<=r,axis=1))) for r in (1,2,3,4)]
    eig=eigvalsh(np.eye(n)-A.toarray()/k,check_finite=False); p=[float(np.exp(-t*eig).mean()) for t in (2,4,8,16)]
    ds=[-2*np.log(p[i+1]/p[i])/np.log(2) for i in range(3)]
    return [nx.average_clustering(G),max(map(len,nx.connected_components(G)))/n,nx.number_connected_components(G),*v,*ds]
rows=[]
for n,L in [(216,6),(512,8)]:
    G=nx.convert_node_labels_to_integers(nx.grid_graph(dim=[L]*3,periodic=True));rows.append(['torus',n,6,0,0,0,*measure(G)])
    for k in ([6] if n==216 else [4,6,8]):
        for beta in [0,2,6]:
            for rep in range(4):
                G,acc=rewire(n,k,beta,100*n);rows.append(['adaptive',n,k,beta,rep,acc,*measure(G)])
header=['model','N','k','beta','rep','acceptance','clustering','largest_fraction','components','V1','V2','V3','V4','ds2_4','ds4_8','ds8_16']
with open(Path(__file__).with_name('fractal_locality_results.csv'),'w') as f:
    w=csv.writer(f);w.writerow(header);w.writerows(rows)
groups=defaultdict(list)
for row in rows:groups[tuple(row[:4])].append(row[5:])
for key,val in groups.items():print(key, np.round(np.mean(val,axis=0),3), 'sd ds',np.round(np.std(val,axis=0)[-3:],3))
