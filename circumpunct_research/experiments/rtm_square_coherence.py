"""Coordinate-free graph optimization, heuristic annealing (not equilibrium sampling)."""
import numpy as np, networkx as nx, csv, math, random, sys
from itertools import combinations

def bits(x):
    while x:
        b=x&-x; yield b.bit_length()-1; x-=b

def local(g,v):
    ns=list(bits(g[v])); opp=[0]*len(ns); bad=0
    for i,u in enumerate(ns):
        for j in range(i+1,len(ns)):
            w=ns[j]; m=(g[u]&g[w]).bit_count()
            if m==1: opp[i]+=1;opp[j]+=1
            elif m>2: bad+=2*(m-2)
            if (g[u]>>w)&1: bad+=3
    return bad+sum(abs(x-1) for x in opp)

def connected(g):
    seen=front=1
    while front:
        new=0
        for v in bits(front):new|=g[v]
        front=new&~seen;seen|=front
    return seen.bit_count()==len(g)

def masks(G):
    G=nx.convert_node_labels_to_integers(G)
    return [sum(1<<j for j in G[i]) for i in range(len(G))]

def measure(g):
    n=len(g); A=np.array([[(row>>j)&1 for j in range(n)] for row in g],float);deg=A.sum(1)
    L=np.eye(n)-A/np.sqrt(deg[:,None]*deg[None,:]);ev=np.maximum(np.linalg.eigvalsh(L),0)
    # instantaneous spectral dimension of continuous-time normalized diffusion
    ds=[2*t*np.dot(ev,np.exp(-t*ev))/np.exp(-t*ev).sum() for t in [2,4,8,16]]
    return [deg.mean(),sum(local(g,i) for i in range(n))/n,sum(local(g,i)==0 for i in range(n))/n,*ds]

def run(n,k,mu,seed,steps=25000):
    rng=random.Random(seed); g=masks(nx.random_regular_graph(k,n,seed=seed)); before=measure(g)
    for t in range(steps):
        u=rng.randrange(n)
        if rng.random()<.55:
            v=u
            for _ in range(3):v=rng.choice(list(bits(g[v])))
        else:v=rng.randrange(n)
        if u==v:continue
        exists=(g[u]>>v)&1
        if exists and min(g[u].bit_count(),g[v].bit_count())<=1:continue
        if not exists and max(g[u].bit_count(),g[v].bit_count())>=12:continue
        affected=list(bits(g[u]|g[v]|(1<<u)|(1<<v)))
        old=sum(local(g,w) for w in affected)
        g[u]^=1<<v;g[v]^=1<<u
        new=sum(local(g,w) for w in affected)
        delta=new-old+mu*(1-2*exists)
        temp=1.5*(.08/1.5)**(t/steps)
        accept=delta<=0 or rng.random()<math.exp(-delta/temp)
        if not accept or (exists and not connected(g)):
            g[u]^=1<<v;g[v]^=1<<u
    return before,measure(g)

if __name__=='__main__':
    rows=[]
    for d,shape in [(1,[64]),(2,[8,8]),(3,[4,4,4]),(4,[4,4,4,4])]:
        # period 4 introduces an extra square for opposite neighbors; use >=5 for honest controls
        shape=[8]*d if d<=3 else [5]*d
        G=nx.grid_graph(dim=shape,periodic=True)
        rows.append(['lattice',len(G),2*d,0,0,'reference',*measure(masks(G))])
    for k in [4,6,8]:
        for mu in [-.5,0,.5]:
            for rep in range(3):
                seed=1000+k*100+int((mu+.5)*10)+rep
                b,a=run(64,k,mu,seed)
                rows.extend([['adaptive',64,k,mu,seed,'before',*b],['adaptive',64,k,mu,seed,'after',*a]])
                print(k,mu,rep,np.round(a,3),flush=True)
    with open('/mnt/data/rtm_square_coherence_results.csv','w') as f:
        w=csv.writer(f);w.writerow(['kind','N','initial_degree','edge_cost','seed','phase','mean_degree','defect_per_node','perfect_fraction','ds2','ds4','ds8','ds16']);w.writerows(rows)
