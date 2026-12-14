import numpy as np, networkx as nx, random, math, json
from pathlib import Path
from scipy.sparse.csgraph import shortest_path
OUT=Path(__file__).with_name('circumpunct_evolving_geometry_results.json')
TIMES=np.geomspace(.1,20,101)
def bits(x):
    while x:
        b=x&-x; yield b.bit_length()-1; x^=b

def metrics(g):
    n=len(g); a=nx.to_numpy_array(g); l=np.diag(a.sum(1))-a; ev=np.maximum(np.linalg.eigvalsh(l),0)
    w=np.exp(-TIMES[:,None]*ev); ds=2*TIMES*(w@ev)/w.sum(1)
    p=w.mean(1); ok=(ds>=2.7)&(ds<=3.3)&(p<.5)&(p>3*np.sum(ev<1e-8)/n)
    runs=[]; start=None
    for j,b in enumerate(np.r_[ok,False]):
        if b and start is None: start=j
        if not b and start is not None: runs.append((start,j-1)); start=None
    span=max([float(TIMES[j]/TIMES[i]) for i,j in runs]+[0.])
    dist=shortest_path(a,directed=False,unweighted=True)
    balls=np.array([(dist<=r).sum(1).mean() for r in range(1,9)])
    comm=nx.community.louvain_communities(g,seed=17)
    return dict(components=nx.number_connected_components(g),largest=max(map(len,nx.connected_components(g))),clustering=nx.transitivity(g),modularity=nx.community.modularity(g,comm),community_sizes=sorted(map(len,comm)),spectral_dimension=ds.tolist(),return_probability=p.tolist(),three_span=span,three_plateau=bool(span>=2),ball_sizes=balls.tolist(),gap=float(ev[1]))

def evolve(n,seed,mode,beta,sweeps=80):
    rng=random.Random(seed); g=nx.random_regular_graph(6,n,seed=seed); edges=list(g.edges()); adj=[0]*n
    for a,b in edges: adj[a]|=1<<b; adj[b]|=1<<a
    def remove(a,b): adj[a]^=1<<b;adj[b]^=1<<a
    def add(a,b): adj[a]|=1<<b;adj[b]|=1<<a
    def count(a,b):
        if mode=='triangle':return (adj[a]&adj[b]).bit_count()
        if mode=='square':return sum((adj[u]&adj[b]).bit_count() for u in bits(adj[a]))
        return 0
    def graph():
        z=nx.Graph();z.add_nodes_from(range(n));z.add_edges_from(edges);return z
    m=len(edges); accepted=0; delta_sum=0; history=[]; snap=None
    for k in range(sweeps*m):
        i=rng.randrange(m); j=rng.randrange(m)
        a,b=edges[i];c,d=edges[j]
        if rng.randrange(2):c,d=d,c
        if len({a,b,c,d})==4 and not (adj[a]>>d&1 or adj[c]>>b&1):
            remove(a,b); delta=-count(a,b);remove(c,d);delta-=count(c,d)
            delta+=count(a,d);add(a,d);delta+=count(c,b);add(c,b)
            if delta>=0 or rng.random()<math.exp(beta*delta):
                edges[i]=(a,d);edges[j]=(c,b);accepted+=1;delta_sum+=delta
            else:
                remove(a,d);remove(c,b);add(a,b);add(c,d)
        if (k+1) in [m*(sweeps//2),m*(sweeps-20),m*sweeps]:
            z=graph();history.append(dict(sweep=(k+1)//m,clustering=nx.transitivity(z),components=nx.number_connected_components(z)))
            if k+1==m*(sweeps-20):snap=z
    z=graph(); assert all(v==6 for _,v in z.degree())
    def motif(g):
        if mode=='triangle':return sum(nx.triangles(g).values())//3
        if mode=='square':
            a=nx.to_numpy_array(g,dtype=np.int64);c=a@a;np.fill_diagonal(c,0);return int((c*(c-1)).sum()//8)
        return 0
    assert motif(z)-motif(g)==delta_sum,(mode,motif(z)-motif(g),delta_sum)
    comm=nx.community.louvain_communities(snap,seed=17); lab={v:i for i,c in enumerate(comm) for v in c}; surv={}
    for name,within in [('internal',True),('crossing',False)]:
        ee=[(a,b) for a,b in snap.edges if (lab[a]==lab[b])==within];surv[name]=sum(z.has_edge(a,b) for a,b in ee)/len(ee) if ee else None
    return dict(n=n,seed=seed,mode=mode,beta=beta,sweeps=sweeps,acceptance=accepted/(sweeps*m),motifs=motif(z),history=history,edge_survival=surv,**metrics(z))

def reference(n):
    side=round(n**(1/3)); g3=nx.convert_node_labels_to_integers(nx.grid_graph([side]*3,periodic=True)); dims=(12,18) if n==216 else (16,32)
    g2=nx.Graph();g2.add_nodes_from(range(n));r,c=dims
    for i in range(r):
        for j in range(c):
            for di,dj in [(1,0),(0,1),(1,1)]:g2.add_edge(i*c+j,((i+di)%r)*c+(j+dj)%c)
    g1=nx.circulant_graph(n,[1,2,3]);return [dict(n=n,mode=name,**metrics(g)) for name,g in [('1D',g1),('2D',g2),('3D',g3)]]

if __name__=='__main__':
    out={'times':TIMES.tolist(),'reference':[],'runs':[],'criterion':'contiguous factor >=2 in diffusion time with 2.7<=ds<=3.3, P<0.5 and P>3*component_count/N','notes':'Fixed degree 6, no coordinates in evolution; unrestricted global edge-swap proposals; disconnected graphs allowed; no equilibrium claim.'}
    for n in [216,512]:
        out['reference']+=reference(n)
        for mode,beta in [('control',0),('triangle',1),('triangle',3),('square',.4),('square',1.2)]:
            for seed in [19,43,71]:
                r=evolve(n,seed,mode,beta);out['runs'].append(r);OUT.write_text(json.dumps(out,indent=2));print(n,mode,beta,seed,r['components'],round(r['clustering'],3),round(r['modularity'],3),round(r['three_span'],2),flush=True)

    out['long_runs']=[]
    for n in [216]:
        for seed in [19,43,71]:
            r=evolve(n,seed,'square',1.2,sweeps=320);out['long_runs'].append(r);OUT.write_text(json.dumps(out,indent=2));print('long',n,seed,r['components'],r['three_span'],r['motifs']/n,r['edge_survival'],flush=True)
    out['cubic_calibration']=[]
    for side in [6,8,16,32]:
        lam=2-2*np.cos(2*np.pi*np.arange(side)/side); ev=(lam[:,None,None]+lam[None,:,None]+lam[None,None,:]).ravel();w=np.exp(-TIMES[:,None]*ev);p=w.mean(1);ds=2*TIMES*(w@ev)/w.sum(1);ok=(ds>=2.7)&(ds<=3.3)&(p<.5)&(p>3/side**3);start=None;spans=[]
        for j,b in enumerate(np.r_[ok,False]):
            if b and start is None:start=j
            if not b and start is not None:spans.append(float(TIMES[j-1]/TIMES[start]));start=None
        out['cubic_calibration'].append(dict(side=side,span=max(spans+[0]),spectral_dimension=ds.tolist(),return_probability=p.tolist()))
    OUT.write_text(json.dumps(out,indent=2))
