import numpy as np, networkx as nx, json
from scipy.linalg import solve, eigvalsh
from sklearn.metrics import adjusted_rand_score
from pathlib import Path
OUT=Path(__file__).with_name('circumpunct_resonant_selection_results.json')
FREQ=np.linspace(.65,1.85,7); DAMP=.25; DEG=6; BETA=12.; SWEEPS=80

def response(A,w,k):
    L=np.diag(A.sum(1))-A
    return np.array([solve(np.diag(w*w-f*f+1j*DAMP*f)+k*L,np.ones(len(w))) for f in FREQ]).T

def cost(H):
    D=np.mean(abs(H[:,None,:]-H[None,:,:])**2,axis=2); scale=D.mean()
    return D/scale if scale>1e-20 else np.zeros_like(D)

def metrics(A,w,k,seed):
    G=nx.from_numpy_array(A); levels=[]
    for groups in nx.community.louvain_partitions(G,seed=seed,resolution=1):
        lab=np.empty(len(A),int)
        for j,g in enumerate(groups):lab[list(g)]=j
        cross=float(np.sum(A*(lab[:,None]!=lab[None,:]))/A.sum()); cond=[]
        for g in groups:
            g=list(g); vol=A[g].sum(); cut=vol-A[np.ix_(g,g)].sum(); denom=min(vol,A.sum()-vol)
            if denom>0:cond.append(float(cut/denom))
        levels.append(dict(labels=lab.tolist(),groups=len(groups),sizes=sorted(map(len,groups)),cross=cross,median_conductance=float(np.median(cond)) if cond else None,modularity=nx.community.modularity(G,groups)))
    nested=False; counts=[]
    for f,c in zip(levels,levels[1:]):
        f0,c0=np.array(f['labels']),np.array(c['labels']); nc=sum(len(set(f0[c0==j]))>=2 for j in set(c0));counts.append(int(nc))
        if f['groups']>c['groups']>=2 and nc>=2 and f['median_conductance']<=.25 and c['median_conductance']<=.25:nested=True
    d=cost(response(A,w,k)); norm=cost(response(A,w,0)); eig=eigvalsh(np.diag(A.sum(1))-A)
    return dict(components=nx.number_connected_components(G),edge_mismatch=float((A*d).sum()/A.sum()),bare_mismatch=float((A*norm).sum()/A.sum()),levels=levels,nested=nested,nested_parent_counts=counts,lambda2=float(eig[1]),small_eigenvalues=eig[:15].tolist())

def run(n,seed,rule,k):
    rng=np.random.default_rng(seed); w=rng.uniform(.8,1.6,n)
    if rule=='identical':w[:]=1.2
    G=nx.random_regular_graph(DEG,n,seed=seed); A=nx.to_numpy_array(G,dtype=float); edges=[tuple(e) for e in G.edges()]; m=len(edges)
    initial=metrics(A,w,k,seed); accept=0; attempts=0; D0=cost(response(A,w,0))
    for sweep in range(SWEEPS):
        if rule=='random':D=np.zeros_like(A)
        elif rule=='static':D=D0
        else:
            D=cost(response(A,w,k))
            if rule=='shuffled':
                p=rng.permutation(n);D=D[np.ix_(p,p)]
        for i,j,flip,rand in zip(rng.integers(m,size=2*n),rng.integers(m,size=2*n),rng.random(2*n),rng.random(2*n)):
            a,b=edges[i];c,d=edges[j]
            if flip<.5:c,d=d,c
            attempts+=1
            if len({a,b,c,d})<4 or A[a,d] or A[c,b]:continue
            delta=D[a,d]+D[c,b]-D[a,b]-D[c,d]
            if delta<=0 or rand<np.exp(-BETA*delta):
                A[a,b]=A[b,a]=A[c,d]=A[d,c]=0;A[a,d]=A[d,a]=A[c,b]=A[b,c]=1;edges[i]=(a,d);edges[j]=(c,b);accept+=1
        if sweep==59:old=A.copy();mid=metrics(A,w,k,seed)
    final=metrics(A,w,k,seed);lab=np.array(mid['levels'][0]['labels']);finlab=np.array(final['levels'][0]['labels']);inside=lab[:,None]==lab[None,:]
    final['retention_inside']=float((old*A*inside).sum()/(old*inside).sum());final['retention_outside']=float((old*A*~inside).sum()/(old*~inside).sum()) if (old*~inside).sum() else None
    final['partition_ari']=float(adjusted_rand_score(lab,finlab));final['acceptance']=accept/attempts
    return dict(n=n,seed=seed,rule=rule,k=k,initial=initial,mid=mid,final=final,adjacency=A.astype(int).tolist(),natural_frequencies=w.tolist())

if __name__=='__main__':
    runs=json.loads(OUT.read_text())['runs'] if OUT.exists() else []
    for n in (64,128):
        for rule,k in [('random',.12),('shuffled',.12),('static',.12),('dynamic',.12),('dynamic',.6),('random',.6),('static',.6),('identical',.12)]:
            for seed in (101,202,303):
                if any((r['n'],r['seed'],r['rule'],r['k'])==(n,seed,rule,k) for r in runs):continue
                r=run(n,seed,rule,k);runs.append(r);f=r['final'];print(n,rule,k,seed, 'mismatch',round(f['edge_mismatch'],3),'components',f['components'],'levels',[(x['groups'],round(x['median_conductance'] or 0,3)) for x in f['levels']], 'ret',round(f['retention_inside'] or 0,3),round(f['retention_outside'] or 0,3),'ARI',round(f['partition_ari'],3),flush=True)
                OUT.write_text(json.dumps(dict(parameters=dict(frequencies=FREQ.tolist(),damping=DAMP,degree=DEG,beta=BETA,sweeps=SWEEPS,proposals_per_sweep='2N',nested_rule='two consecutive Louvain levels, >=2 parents with >=2 children, median conductance <=.25 at both levels'),runs=runs)))
