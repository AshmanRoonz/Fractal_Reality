"""Identical unit-strength bonds; prescribed modular graph vs uniform/random controls.
Diffusion on graphs, not a biological simulation. No claim of spontaneous assembly.
"""
import numpy as np, json
from pathlib import Path
from scipy.linalg import eigh, null_space
from itertools import combinations

def modular(level):
    if level==0:return np.zeros((1,1))
    a=modular(level-1); m=len(a); A=np.kron(np.eye(4),a)
    for i,j in combinations(range(4),2):
        # use distinct local ports when available
        p=i*m+(j % m); q=j*m+(i % m)
        A[p,q]=A[q,p]=1
    return A

def lap(A): return np.diag(A.sum(1))-A

def basis(n,m):return np.repeat(np.eye(n//m),m,axis=0)/np.sqrt(m)

def grid(n):
    side=int(np.sqrt(n));A=np.zeros((n,n))
    for x in range(side):
        for y in range(side):
            for xx,yy in [(x+1,y),(x,y+1)]:
                if xx<side and yy<side:
                    morton=lambda a,b:sum(((a>>k)&1)<<(2*k) | ((b>>k)&1)<<(2*k+1) for k in range(side.bit_length()-1))
                    i=morton(x,y);j=morton(xx,yy);A[i,j]=A[j,i]=1
    return A

def randomgraph(n,edges,seed):
    rng=np.random.default_rng(seed);A=np.zeros((n,n));order=rng.permutation(n)
    for i in range(1,n):
        j=rng.integers(i); A[order[i],order[j]]=A[order[j],order[i]]=1
    candidates=np.array([(i,j) for i in range(n) for j in range(i+1,n) if not A[i,j]])
    for i,j in candidates[rng.choice(len(candidates),edges-n+1,replace=False)]:A[i,j]=A[j,i]=1
    return A

def calc(A):
    n=len(A); L=lap(A); ev,V=eigh(L); out=[]
    for m in [4,16,64]:
        B=basis(n,m); c=B.shape[1]; Lc=B.T@L@B; ec,U=eigh(Lc)
        slow=V[:,:c]; overlap=np.linalg.norm(B.T@slow,'fro')**2/c
        # median mode scale below and above the coarse cutoff, and leakage for a normalized contrast
        x=B[:,0]-B[:,1];x/=np.linalg.norm(x);y=B.T@x
        t=1/max(ec[1],1e-14)
        full=B.T@(V@(np.exp(-ev*t)*(V.T@x)))
        pred=U@(np.exp(-ec*t)*(U.T@y))
        # use relative-to-initial-norm error; bounded well at long times
        out.append(dict(block_size=m,blocks=c,overlap=float(overlap),spectral_split=float(ev[c]/ev[c-1]),coarse_gap=float(ec[1]),closure_residual=float(np.linalg.norm(L@B-B@Lc,'fro')/np.linalg.norm(L@B,'fro')),time=float(t),projected_diffusion_error=float(np.linalg.norm(full-pred))))
    return dict(edges=int(A.sum()/2),gap=float(ev[1]),levels=out)

A=modular(4);n=len(A); L=lap(A); tests={'modular':calc(A),'grid':calc(grid(n)),'random_controls':[calc(randomgraph(n,int(A.sum()/2),s)) for s in range(5)]}
# Internal isolated blocks; projected exact two-block rate for one contact
sizes=[]
for lev in range(1,5):
    a=modular(lev);g=eigh(lap(a),eigvals_only=True)[1];sizes.append(dict(size=len(a),edges=int(a.sum()/2),gap=float(g),time=float(1/g)))
# Exact frequency/Laplace-dependent reduction on the block-constant subspace.
B=basis(n,16);Q=null_space(B.T);K=B.T@L@B;C=B.T@L@Q;D=Q.T@L@Q
errs=[]
for z in [.001,.01,.1,1,10]:
    G=B.T@np.linalg.solve(z*np.eye(n)+L,B)
    H=z*np.eye(B.shape[1])+K-C@np.linalg.solve(z*np.eye(len(D))+D,C.T)
    exact=np.linalg.inv(H);naive=np.linalg.inv(z*np.eye(len(K))+K)
    errs.append(dict(z=z,exact_relative_error=float(np.linalg.norm(G-exact)/np.linalg.norm(G)),naive_relative_error=float(np.linalg.norm(G-naive)/np.linalg.norm(G))))
res={'parameters':{'unit_edge_strength':1,'levels':4,'sites':n},'isolated_blocks':sizes,'graphs':tests,'resolvent':errs}
Path(__file__).with_name('circumpunct_scale_relativity_results.json').write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2))
