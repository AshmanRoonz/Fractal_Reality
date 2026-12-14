"""Coordinate-free graph equilibrium and one-edge repair.
Energy H=c*sum choose(degree,2)-a*triangle_count; fixed edge count.
No explicit surface reward. Exact enumeration for 6 and 7 vertices.
"""
from itertools import combinations
from collections import Counter
from math import exp
from pathlib import Path
import csv
OUT=Path(__file__).parent

def stats(n, es):
    adj=[set() for _ in range(n)]
    for u,v in es: adj[u].add(v);adj[v].add(u)
    deg=[len(s) for s in adj]
    C=sum(d*(d-1)//2 for d in deg)
    T=sum(len(adj[u]&adj[v]) for u,v in es)//3
    # A connected flag 2-manifold with every vertex link a cycle and Euler 2 is a sphere.
    def connected(vertices, neighbors):
        if not vertices: return False
        visited={next(iter(vertices))}; stack=list(visited)
        while stack:
            for v in neighbors(stack.pop()):
                if v not in visited: visited.add(v);stack.append(v)
        return visited==vertices
    sphere=(n-len(es)+T==2 and all(d>=4 for d in deg) and
            connected(set(range(n)),lambda v:adj[v]) and
            all(all(len(adj[u]&adj[v])==2 for u in adj[v]) and
                connected(adj[v],lambda u:adj[u]&adj[v]) for v in range(n)))
    return C,T,sphere

rows=[]
for n,m in [(6,12),(7,15)]:
    all_edges=list(combinations(range(n),2))
    hist=Counter(stats(n,es) for es in combinations(all_edges,m))
    print(n,m,'total',sum(hist.values()),'spheres',sum(v for (c,t,s),v in hist.items() if s))
    for a in [0,1]:
        for c in [0,.5,1,2,3,4,6,10]:
            logweights={k:a*k[1]-c*k[0] for k in hist}; top=max(logweights.values())
            w={k:hist[k]*exp(v-top) for k,v in logweights.items()};z=sum(w.values())
            p=sum(v for k,v in w.items() if k[2])/z
            rows.append([n,m,a,c,p]);print(n,a,c,round(p,7))
with (OUT/'fractal_competition_results.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['vertices','edges','triangle_reward_a','competition_c','sphere_probability']);w.writerows(rows)

# Restore exactly one relationship, with softmax of the energy decrease.
n=6; all_edges=set(combinations(range(n),2));opposites={(0,1),(2,3),(4,5)};shell=all_edges-opposites
missing=(0,2);damaged=shell-{missing};baseC,baseT,_=stats(n,damaged)
choices=[]
for e in sorted(all_edges-damaged):
    C,T,s=stats(n,damaged|{e}); choices.append((e,C-baseC,T-baseT,s))
print('repair choices',choices)
repair=[]
for a in [0,1]:
    for c in [0,.5,1,2,3,4,6,10]:
        scores=[a*t-c*d for e,d,t,s in choices];top=max(scores);w=[exp(v-top) for v in scores];z=sum(w)
        p=sum(v for v,(e,d,t,s) in zip(w,choices) if e==missing)/z
        repair.append([a,c,p]);print('repair',a,c,p)
with (OUT/'fractal_competition_repair_results.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['triangle_reward_a','competition_c','original_edge_restored_probability']);w.writerows(repair)

# A larger connected graph with identical degrees to the icosahedral sphere.
import networkx as nx
ico=nx.icosahedral_graph(); dense=nx.disjoint_union(nx.complete_graph(6),nx.complete_graph(6))
dense.remove_edges_from([(0,1),(6,7)]);dense.add_edges_from([(0,6),(1,7)])
for name,g in [('icosahedral_sphere',ico),('connected_dense_clusters',dense)]:
    assert nx.is_connected(g) and set(dict(g.degree()).values())=={5}
    print(name,stats(12,list(g.edges())))
