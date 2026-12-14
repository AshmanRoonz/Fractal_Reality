"""Identical scalar gradient law in two filled slabs. No surface energy.
Static scalar susceptibility, not mechanical shear or a particle model.
"""
import json
from pathlib import Path
import numpy as np
from scipy.linalg import solve_banded
from scipy.sparse import diags, kron, eye, csc_matrix
from scipy.sparse.linalg import spsolve

def slab(q,L,N,fixed=False):
    h=L/N
    # trapezoidal quadrature for transverse gradient energy, exact for constant mode
    diag=np.full(N+1,2/h+h*q*q);diag[[0,-1]]=1/h+h*q*q/2
    end=N if fixed else N+1
    d=diag[1:end];off=np.full(len(d)-1,-1/h)
    ab=np.zeros((3,len(d)));ab[1]=d;ab[0,1:]=off;ab[2,:-1]=off
    rhs=np.zeros(len(d));rhs[0]=1/h
    f=np.r_[1,solve_banded((1,1),ab,rhs)]
    if fixed:f=np.r_[f,0]
    return 2*(diag[0]-f[1]/h), f

def exact(q,L,fixed):
    if q==0:return 2/L if fixed else 0.
    return 2*q/np.tanh(q*L) if fixed else 2*q*np.tanh(q*L)

rows=[]
for L in [.25,1,4]:
 for q in [0,.25,.5,1,2,4,8]:
  for fixed in [False,True]:
   v,f=slab(q,L,400,fixed)
   rows.append(dict(L=L,q=q,fixed=fixed,exact=exact(q,L,fixed),numerical=v,mid_amplitude=float(f[200]),outer_amplitude=float(f[-1]),errors=[abs(slab(q,L,n,fixed)[0]-exact(q,L,fixed)) for n in [50,100,200,400]]))
# Full 3D periodic lattice, uniform gradient law with half weights at outer planes.
# No special interface term: two slabs' half-weights sum to ordinary weight.
def full(n,half):
 h=1/n; nz=2*half+1
 x=np.arange(n); A=diags([-np.ones(n-1),2*np.ones(n),-np.ones(n-1)],[-1,0,1],format='lil');A[0,-1]=A[-1,0]=-1;A=A.tocsc()
 T=kron(A,eye(n))+kron(eye(n),A)
 d=np.full(nz,2.);d[[0,-1]]=1.;Z=diags([-np.ones(nz-1),d,-np.ones(nz-1)],[-1,0,1]);w=np.ones(nz);w[[0,-1]]=.5
 H=(h*(kron(Z,eye(n*n))+kron(diags(w),T))).tocsc()
 ids=np.arange(nz*n*n); B=ids[half*n*n:(half+1)*n*n]; I=np.setdiff1d(ids,B)
 b=np.tile(np.cos(2*np.pi*x/n),n); u=np.zeros(len(ids));u[B]=b;u[I]=spsolve(H[I,:][:,I],-H[I,:][:,B]@b)
 v=H@u; measured=float(b@v[B]/(h*h*(b@b)))
 qd=2*np.sin(np.pi/n)/h; predicted=slab(qd,half*h,half)[0]
 # slab solver works for half >=2
 return dict(n=n,half=half,L=half*h,nodes=len(ids),measured=measured,separable=predicted,continuum=exact(2*np.pi,half*h,False),residual=float(np.max(abs(v[I]))))
fullrows=[full(n,n//2) for n in [8,16,32]]
# Exact associativity of scalar Schur elimination, all-at-once vs layer-by-layer
rng=np.random.default_rng(32); n=20; q=1.7;h=.1
D=np.full(n,2/h+h*q*q);D[[0,-1]]=1/h+h*q*q/2
H=np.diag(D)+np.diag(np.full(n-1,-1/h),1)+np.diag(np.full(n-1,-1/h),-1)
def schur(A,keep):
 eliminate=np.setdiff1d(np.arange(len(A)),keep)
 return A[np.ix_(keep,keep)]-A[np.ix_(keep,eliminate)]@np.linalg.solve(A[np.ix_(eliminate,eliminate)],A[np.ix_(eliminate,keep)])
direct=schur(H,[0]);mid=schur(H,[0,5,10,15,19]);recursive=schur(mid,[0]);
res=dict(slab=rows,full_lattice=fullrows,recursive_error=float(abs(direct-recursive).max()))
Path(__file__).with_name('circumpunct_emergent_interface_results.json').write_text(json.dumps(res,indent=2))
for r in rows:
 if r['L']==1:print(r)
print('full',fullrows,'recursive',res['recursive_error'])
