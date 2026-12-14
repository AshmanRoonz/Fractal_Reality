import numpy as np, itertools, csv
from collections import Counter
from pathlib import Path
OUT=Path(__file__).parent
rng=np.random.default_rng(20261211)
n=6
edges=list(itertools.combinations(range(n),2))
A=np.zeros((1<<len(edges),n,n))
mask=np.arange(len(A),dtype=np.int64)
for k,(i,j) in enumerate(edges):
    A[:,i,j]=A[:,j,i]=(mask>>k)&1
L=np.eye(n)[None,:,:]*A.sum(2)[:,:,None]-A
vals=np.linalg.eigvalsh(L)
connected=vals[:,1]>1e-7
matches=[]; counts=Counter()
for i in np.flatnonzero(connected):
    groups=np.split(vals[i],np.flatnonzero(np.diff(vals[i])>1e-7)+1)
    mult=tuple(sorted(map(len,groups)))
    counts[mult]+=1
    if mult==(1,2,3): matches.append(i)
print('connected',connected.sum(),'matches',len(matches))
print('all pattern counts',counts)
# classify matches by exact graph isomorphism using permutations
classes=[]
for i in matches:
    a=A[i]; deg=tuple(sorted(a.sum(1)))
    found=False
    for c in classes:
        if deg==c['deg'] and any(np.array_equal(a,c['a'][np.ix_(p,p)]) for p in itertools.permutations(range(n))):
            c['count']+=1;found=True;break
    if not found: classes.append(dict(a=a,deg=deg,count=1,spectrum=np.round(vals[i],8)))
for c in classes: print('class',c['count'],c['deg'],c['spectrum'], 'edges',[(i,j) for i,j in edges if c['a'][i,j]])
# octahedron: three pairs with no edges inside a pair
adj=np.ones((6,6))-np.eye(6)
for i in (0,2,4): adj[i,i+1]=adj[i+1,i]=0
lap=np.diag(adj.sum(1))-adj
v,U=np.linalg.eigh(lap)
print('octahedral spectrum',v)
# exact symmetry checks for random U(1), U(3), U(2) rotations
blocks=[np.flatnonzero(abs(v-e)<1e-8) for e in [0,4,6]]
def unitary(m):
    z=rng.normal(size=(m,m))+1j*rng.normal(size=(m,m)); q,r=np.linalg.qr(z); return q
errors=[]
for _ in range(100):
    b=np.zeros((6,6),complex)
    for idx in blocks: b[np.ix_(idx,idx)]=unitary(len(idx))
    g=U@b@U.T
    x=rng.normal(size=6)+1j*rng.normal(size=6)
    errors.append([np.linalg.norm(g@lap-lap@g),abs(np.vdot(g@x,lap@g@x)-np.vdot(x,lap@x))])
print('max symmetry errors',np.max(errors,axis=0))
# random independent edge perturbation (uniform relative variation), fixed graph, 1000 repeats
rows=[]
for eps in [0,.001,.01,.05,.1,.2]:
    arr=[]
    for _ in range(1000):
        w=np.zeros_like(adj)
        for i,j in edges:
            if adj[i,j]: w[i,j]=w[j,i]=1+rng.uniform(-eps,eps)
        l=np.diag(w.sum(1))-w
        e=np.linalg.eigvalsh(l)
        arr.append([np.ptp(e[1:4]),np.ptp(e[4:6]),e[4]-e[3],len(np.split(e,np.flatnonzero(np.diff(e)>1e-7)+1))])
    arr=np.array(arr)
    rows.append([eps,*arr.mean(0),np.mean(arr[:,3]==3)])
    print('perturbation',rows[-1])
with open(OUT/'rtm_exchange_symmetries_results.csv','w',newline='') as f:
    w=csv.writer(f);w.writerow(['relative_edge_variation','mean_triplet_split','mean_doublet_split','mean_between_block_gap','mean_distinct_eigenvalues','fraction_exact_three_blocks']);w.writerows(rows)
with open(OUT/'rtm_exchange_symmetries_graphs.csv','w',newline='') as f:
    w=csv.writer(f);w.writerow(['multiplicities_sorted','labelled_connected_graph_count']);w.writerows((str(k),v) for k,v in sorted(counts.items()))
