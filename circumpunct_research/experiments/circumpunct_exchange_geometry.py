import itertools as it
import json
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix, eye
from scipy.sparse.linalg import eigsh

# H above the antisymmetric ground energy = 1/2 sum w (I + swap).
# J=1 throughout. All-distinct sector is the regular S_n representation.
def edges(n, kind):
    if kind=='complete': return [(i,j) for i in range(n) for j in range(i+1,n)]
    if kind=='path': return [(i,i+1) for i in range(n-1)]
    if kind=='cycle': return sorted(set(tuple(sorted((i,(i+1)%n))) for i in range(n)))
    if kind=='star': return [(0,i) for i in range(1,n)]
    raise ValueError(kind)

def operator(states, e, weights):
    n=len(states[0]); index={s:i for i,s in enumerate(states)}; d=len(states)
    rows=[]; cols=[]; vals=[]
    for (a,b),w in zip(e,weights):
        for i,s in enumerate(states):
            t=list(s); t[a],t[b]=t[b],t[a]
            rows.append(index[tuple(t)]); cols.append(i); vals.append(w/2)
    return coo_matrix((vals,(rows,cols)),shape=(d,d)).tocsr()+eye(d,format='csr')*(sum(weights)/2)

def lap_gap(n,e,w):
    L=np.zeros((n,n))
    for (i,j),v in zip(e,w):
        L[i,i]+=v; L[j,j]+=v; L[i,j]-=v; L[j,i]-=v
    return float(np.linalg.eigvalsh(L)[1]/2)

def spectrum(H):
    d=H.shape[0]
    if d<=800: s=np.linalg.eigvalsh(H.toarray())[:2]
    else: s=np.sort(eigsh(H,k=min(12,d-1),which='SA',tol=1e-12,v0=np.random.default_rng(123).normal(size=d),return_eigenvectors=False))
    return [float(x) for x in s[:2]]

def signs(states):
    return np.array([(-1)**sum(s[i]>s[j] for i in range(len(s)) for j in range(i+1,len(s))) for s in states],float)/np.sqrt(len(states))

rows=[]
for n in range(2,8):
    states=list(it.permutations(range(n))); psi=signs(states)
    for kind in ['complete','path','cycle','star']:
        e=edges(n,kind); w=[1.]*len(e); H=operator(states,e,w)
        s=spectrum(H); pred=lap_gap(n,e,w)
        rows.append(dict(n=n,graph=kind,dimension=len(states),edges=len(e),ground=s[0],gap=s[1]-s[0],prediction=pred,singlet_residual=float(np.linalg.norm(H@psi)),equal_mean_degree_gap=pred*n/(2*len(e))))

# Full tensor-space diagonalizations, including repeated colors, not just distinct colors.
full=[]
for n in range(2,6):
    states=list(it.product(range(n),repeat=n))
    for kind in ['complete','path','cycle','star']:
        e=edges(n,kind); w=[1.]*len(e); s=spectrum(operator(states,e,w))
        full.append(dict(n=n,graph=kind,dimension=len(states),ground=s[0],gap=s[1]-s[0],prediction=lap_gap(n,e,w)))

# Fixed number of sites, varying internal dimension: controls N versus connectivity.
control=[]
for d in range(3,8):
    states=list(it.product(range(d),repeat=3)); e=edges(3,'complete')
    s=np.linalg.eigvalsh(operator(states,e,[1.]*len(e)).toarray()); gap=float(s[s>1e-8][0])
    control.append(dict(su=d,sites=3,dimension=len(states),ground_degeneracy=int(sum(abs(s)<1e-8)),gap=gap))

# Hold n=6 fixed, weaken the single link connecting two triangles.
e=[(0,1),(0,2),(1,2),(3,4),(3,5),(4,5),(2,3)]; states=list(it.permutations(range(6)))
bridge=[]
for b in [1.,.5,.1,.01,.001]:
    w=[1.]*6+[b]; s=spectrum(operator(states,e,w))
    bridge.append(dict(weight=b,gap=s[1]-s[0],prediction=lap_gap(6,e,w)))

result=dict(J=1,distinct_sector=rows,full_tensor=full,fixed_sites=control,weak_bridge=bridge,max_gap_error=max(abs(r['gap']-r['prediction']) for r in rows+full+bridge),max_singlet_residual=max(r['singlet_residual'] for r in rows))
Path(__file__).with_name('circumpunct_exchange_geometry_results.json').write_text(json.dumps(result,indent=2))
print('n complete path cycle star')
for n in range(2,8): print(n,*[round(r['gap'],9) for r in rows if r['n']==n])
print('max gap error',result['max_gap_error'],'max singlet residual',result['max_singlet_residual'])
print('fixed sites',control); print('weak bridge',bridge)
