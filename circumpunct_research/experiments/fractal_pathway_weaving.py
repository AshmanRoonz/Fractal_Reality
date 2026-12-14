"""Coordinate-free adaptive routes; reproducible finite experiment."""
import numpy as np
import networkx as nx
from numba import njit

@njit
def shortest(cost,s):
    n=len(cost); dist=np.full(n,np.inf); dist[s]=0.; pred=np.full(n,-1); visited=np.zeros(n,np.bool_)
    for _ in range(n):
        u=-1; best=np.inf
        for j in range(n):
            if not visited[j] and dist[j]<best: u=j; best=dist[j]
        if u<0: break
        visited[u]=True
        for j in range(n):
            if not visited[j] and best+cost[u,j]<dist[j]: dist[j]=best+cost[u,j]; pred[j]=u
    return pred
import csv
from pathlib import Path
N=32; STEPS=2500; TRIALS=16; DECAY=.002; REWARD=.08; THRESH=.15

def run(mode,q,seed):
    rng=np.random.default_rng(seed)
    w=np.zeros((N,N)); snapshots=[]
    for t in range(STEPS):
        s,z=(0,1) if mode=='fixed' else rng.choice(N,2,replace=False)
        w*=1-DECAY
        cost=1+5*(1-w)**4; np.fill_diagonal(cost,0)
        if rng.random()<q:
            mid=int(rng.choice(np.delete(np.arange(N),[min(s,z),max(s,z)])))
            goals=[mid,z]
        else: goals=[z]
        for goal in goals:
            if s==goal: continue
            pred=shortest(cost,int(s))
            u=int(goal)
            while u!=s:
                v=int(pred[u]); w[u,v]+=REWARD*(1-w[u,v]); w[v,u]=w[u,v]; u=v
            s=goal
        if t in (1999,2499): snapshots.append(w.copy())
    results=[]
    for threshold in [.10,.15,.25]:
        a=snapshots[-1]>=threshold; G=nx.from_numpy_array(a); c=nx.number_connected_components(G); e=G.number_of_edges()
        largest=max(map(len,nx.connected_components(G))); prev=snapshots[-2]>=threshold; iu=np.triu_indices(N,1)
        union=np.count_nonzero((a|prev)[iu]); persist=np.count_nonzero((a&prev)[iu])/max(1,union)
        edges={tuple(sorted(edge)):i for i,edge in enumerate(G.edges())}; basis={}; triangles=0
        for u in G:
            for v in G[u]:
                if v<=u: continue
                for z in set(G[u])&set(G[v]):
                    if z<=v: continue
                    triangles+=1; vec=(1<<edges[u,v])^(1<<edges[u,z])^(1<<edges[v,z])
                    while vec:
                        k=vec.bit_length()-1
                        if k in basis: vec^=basis[k]
                        else: basis[k]=vec; break
        results.append([e,largest,e-N+c,e-N+c-len(basis),triangles,persist,nx.average_clustering(G)])
    return results

if __name__=='__main__':
    names=['edges','largest_component','cycle_rank','clique_beta1','triangles','edge_jaccard','clustering']
    rows=[]
    for mode in ['fixed','distributed']:
        for q in [0,.1,.3]:
            vals=np.array([run(mode,q,20261212+i) for i in range(TRIALS)])
            for j,threshold in enumerate([.10,.15,.25]):
                a=vals[:,j,:]; row={'mode':mode,'exploration':q,'threshold':threshold,**dict(zip(names,a.mean(axis=0))),**{k+'_sd':v for k,v in zip(names,a.std(axis=0,ddof=1))}};rows.append(row)
                if threshold==.15: print(row,flush=True)
    with open(Path(__file__).with_name('fractal_pathway_weaving_results.csv'),'w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
