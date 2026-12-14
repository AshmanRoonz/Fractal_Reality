import numpy as np
import sympy as sp
from itertools import combinations

# Exact linearized vacuum ADM constraint algebra for a nonzero Fourier mode.
I=sp.eye(6); O=sp.zeros(6); J=O.row_join(I).col_join((-I).row_join(O))
for k in [(0,0,1),(1,2,3),(-2,3,5)]:
    x,y,z=k; s=x*x+y*y+z*z
    C=sp.Matrix([[s-x*x,s-y*y,s-z*z,-2*x*y,-2*x*z,-2*y*z]])
    # Canonical momenta for off-diagonal h_ij are 2*p_ij.
    M=sp.Matrix([[x,0,0,sp.Rational(y,2),sp.Rational(z,2),0], [0,y,0,sp.Rational(x,2),0,sp.Rational(z,2)], [0,0,z,0,sp.Rational(x,2),sp.Rational(y,2)]])
    F=C.row_join(sp.zeros(1,6)).col_join(sp.zeros(3,6).row_join(M))
    assert F*J*F.T==sp.zeros(4)
    print('ADM',k,'rank',F.rank(),'reduced phase dimension',12-2*F.rank())

# Scalar fields on Minkowski spacetime with bilinear interactions.
# V = 1/2 sum m_i^2 u_i^2 + sum g_ij u_i u_j.
# For each exact solution sampled in 1+1 dimensions the stress-divergence
# row is linear in independent source weights (one per field and interaction).
# No gravity evolution is simulated: this is a leading-order source test.
rng=np.random.default_rng(20261129)
N=4; times=np.linspace(0,8,81); xs=np.linspace(0,2*np.pi,48,endpoint=False)

def experiment(edges):
    A=np.diag([2.,2.4,3.1,3.6]); G=[]
    for i,j in edges:
        g=.27+.06*(i+j); A[i,j]=A[j,i]=g; G.append(g)
    eig,U=np.linalg.eigh(A); assert eig.min()>0
    T,X=np.meshgrid(times,xs,indexing='ij'); u=np.zeros((*T.shape,N)); ut=u.copy(); ux=u.copy()
    for k in range(4):
        w=np.sqrt(eig+k*k); a=rng.normal(size=N); b=rng.normal(size=N); phase=rng.uniform(0,2*np.pi,N)
        arg=T[...,None]*w+X[...,None]*k+phase
        u+=(a*np.cos(arg)+b*np.sin(arg))@U.T
        der=-a*np.sin(arg)+b*np.cos(arg)
        ut+=(der*w)@U.T; ux+=(der*k)@U.T
    rows=[]
    for du in [-ut,ux]:  # contravariant derivatives with signature (-,+)
        D=np.zeros((*T.shape,N+len(edges)))
        for e,((i,j),g) in enumerate(zip(edges,G)):
            a=g*u[...,j]*du[...,i]; b=g*u[...,i]*du[...,j]
            D[...,i]+=a; D[...,j]+=b; D[...,N+e]-=a+b
        rows.append(D.reshape(-1,N+len(edges)))
    D=np.concatenate(rows); sv=np.linalg.svd(D,compute_uv=False); rank=np.linalg.matrix_rank(D)
    print('edges',edges,'rows',len(D),'rank',rank,'nullity',D.shape[1]-rank,'normalized singular values',sv/sv[0])
    for label,w in [('equal',np.ones(D.shape[1])),('unequal',np.r_[1.1,np.ones(D.shape[1]-1)]),('omit interaction',np.r_[np.ones(N),np.zeros(len(edges))])]:
        print(label,'relative residual',np.linalg.norm(D@w)/(np.linalg.norm(D)*np.linalg.norm(w)))
    if edges==[(0,1),(2,3)]:
        w=np.array([1,1,2,2,1,2]); print('different connected components',np.linalg.norm(D@w)/(np.linalg.norm(D)*np.linalg.norm(w)))
for edges in [list(combinations(range(N),2)),[(0,1),(1,2),(2,3)],[(0,1),(2,3)],[]]:
    if edges: experiment(edges)
    else: print('uncoupled: divergence identically zero for every weight, nullity 4')
