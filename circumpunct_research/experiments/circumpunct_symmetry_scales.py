import numpy as np
from itertools import permutations
from math import factorial, comb
from scipy.linalg import eigvalsh
from scipy.sparse import csr_matrix, eye
from scipy.sparse.linalg import eigsh
import json
from pathlib import Path

def swap(n,m,i,j):
    dim=n**m
    idx=np.arange(dim).reshape((n,)*m).swapaxes(i,j).ravel()
    return csr_matrix((np.ones(dim),(np.arange(dim),idx)),shape=(dim,dim))

def casimir(n,m):
    cf=(n*n-1)/(2*n)
    H=(m*cf-m*(m-1)/(2*n))*eye(n**m,format='csr')
    for i in range(m):
        for j in range(i+1,m): H=H+swap(n,m,i,j)
    return H

def singlet(n):
    v=np.zeros((n,)*n)
    for p in permutations(range(n)):
        v[p]=(-1)**sum(p[i]>p[j] for i in range(n) for j in range(i+1,n))/np.sqrt(factorial(n))
    return v.ravel()

out={}
for n in range(2,6):
    v=singlet(n); H=casimir(n,n)
    e=eigvalsh(H.toarray()) if n<=4 else eigsh(H,k=2,which='SA',return_eigenvectors=False,tol=1e-10,v0=np.random.default_rng(42).normal(size=n**n))
    e=np.sort(e)
    rows=[]
    for k in range(1,n+1):
        a=v.reshape(n**k,-1); rho=a@a.T
        ev=eigvalsh(rho); ev=ev[ev>1e-10]
        C=casimir(n,k)
        expected=k*(n-k)*(n+1)/(2*n)
        rows.append(dict(k=k,rank=len(ev),expected_rank=comb(n,k),entropy_bits=float(-np.sum(ev*np.log2(ev))),casimir=float(np.trace(C@rho)),expected_casimir=expected))
    out[str(n)]={'dimension':n**n,'ground':float(e[0]),'gap':float(e[1]-e[0]),'singlet_residual':float(np.linalg.norm(H@v)), 'blocks':rows}
# SU(3) two singlets coupled by a single cross-link. H0 is sum of local Casimirs.
n=3; m=6; v=np.kron(singlet(3),singlet(3)); c=casimir(3,3); from scipy.sparse import kron
H0=kron(c,eye(27))+kron(eye(27),c); V=(swap(n,m,2,3)-eye(n**m)/n)/2
# V = sum_a T^a_2 T^a_3. Global color conserved, local singlet not necessarily.
rows=[]
for eps in [0,.05,.1,.2,.4,.8]:
    H=(H0+eps*V).tocsr(); e,vec=eigsh(H,k=1,which='SA',v0=np.random.default_rng(24).normal(size=n**m),tol=1e-11); z=vec[:,0]
    rows.append(dict(coupling=eps,energy=float(e[0]),singlet_pair_fidelity=float(abs(v@z)**2),local_casimir_sum=float(z@(H0@z)),global_casimir=float(z@(casimir(3,6)@z))))
out['two_blocks']=dict(first_order=float(v@(V@v)),second_order_coefficient=float(-np.linalg.norm(V@v)**2/6),rows=rows)
path=Path(__file__).with_name('circumpunct_symmetry_scales_results.json'); path.write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
