"""Experiment 32: classical SU(2) link model; not a derivation of quantization or GR."""
import numpy as np
import json
from pathlib import Path
from scipy.linalg import expm
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
out=Path(__file__).resolve().parent
rng=np.random.default_rng(32026)
I=np.eye(2,dtype=complex)
pauli=np.array([[[0,1],[1,0]],[[0,-1j],[1j,0]],[[1,0],[0,-1]]],complex)
def su(v):
    v=np.asarray(v); r=np.linalg.norm(v)
    return np.cos(r)*I+1j*np.sinc(r/np.pi)*np.einsum('i,ijk->jk',v,pauli)
def adj(U): return U.conj().T
def norm(X): return np.linalg.norm(X)
N=5; n=N*N
edges=[(i*N+j, ((i+1)%N)*N+j) for i in range(N) for j in range(N)]+[(i*N+j, i*N+(j+1)%N) for i in range(N) for j in range(N)]
def links():
    U={}
    for i,j in edges:
        U[i,j]=su(rng.normal(size=3)*.5); U[j,i]=adj(U[i,j])
    return U
def gauge(U,G): return {(i,j):G[i]@u@adj(G[j]) for (i,j),u in U.items()}
def Hmat(U):
    H=np.zeros((2*n,2*n),complex)
    for i,j in edges:
        H[2*i:2*i+2,2*i:2*i+2]+=I
        H[2*j:2*j+2,2*j:2*j+2]+=I
        H[2*i:2*i+2,2*j:2*j+2]-=U[i,j]
        H[2*j:2*j+2,2*i:2*i+2]-=U[j,i]
    return H
def loops(U):
    ret=[]
    for i in range(N):
        for j in range(N):
            a=i*N+j; b=((i+1)%N)*N+j; c=((i+1)%N)*N+(j+1)%N; d=i*N+(j+1)%N
            ret.append(U[a,b]@U[b,c]@U[c,d]@U[d,a])
    return np.array(ret)
def wilson(P): return 1-np.trace(P,axis1=-2,axis2=-1).real/2
def evolve(H,psi,t):
    e,v=np.linalg.eigh(H); return (v@(np.exp(-1j*e[:,None]*t)*(v.conj().T@psi)[:,None])).T
trials=[]
for trial in range(24):
    U=links(); G=np.array([su(rng.normal(size=3)) for _ in range(n)])
    V=gauge(U,G); H=Hmat(U); H2=Hmat(V)
    block=np.zeros_like(H)
    for i in range(n): block[2*i:2*i+2,2*i:2*i+2]=G[i]
    psi=rng.normal(size=2*n)+1j*rng.normal(size=2*n); psi/=norm(psi)
    t=np.linspace(0,10,101); X=evolve(H,psi,t); Y=evolve(H2,block@psi,t)
    rho=lambda X: (np.abs(X.reshape(-1,n,2))**2).sum(-1)
    currents=np.zeros((len(t),n)); Xn=X.reshape(-1,n,2)
    for i,j in edges:
        J=2*np.imag(np.einsum('ti,ij,tj->t',Xn[:,i].conj(),U[i,j],Xn[:,j]))
        currents[:,i]+=J; currents[:,j]-=J
    drho=2*np.imag(np.sum(Xn.conj()*(X@H.T).reshape(-1,n,2),axis=-1))
    P=loops(U); Q=loops(V)
    flat={ (i,j):I for i,j in U}; flat=loops(gauge(flat,G))
    trials.append(dict(gauge_covariance=float(norm(H2-block@H@adj(block))),spectrum_error=float(np.max(abs(np.linalg.eigvalsh(H)-np.linalg.eigvalsh(H2)))),density_error=float(np.max(abs(rho(X)-rho(Y)))),norm_error=float(np.max(abs(rho(X).sum(1)-1))),continuity_error=float(np.max(abs(drho+currents))),wilson_error=float(np.max(abs(wilson(P)-wilson(Q)))),flat_loop_error=float(np.max(abs(flat-I))),mean_curved_loop_cost=float(wilson(P).mean())))
# Constant noncommuting continuum potentials, anti-Hermitian convention
A=1j*.8*pauli[0]; B=1j*.6*pauli[1]; F=A@B-B@A
# Wilson cost = ||P-I||_F^2/4, continuum coefficient ||F||_F^2/4
coef=norm(F)**2/4
rows=[]
for a in [0.5,0.25,0.125,0.0625,0.03125,0.015625]:
    U=expm(a*A); V=expm(a*B); P=U@V@adj(U)@adj(V)
    # use stable expression instead of cancellation in 1-trace/2
    cost=norm(P-I)**2/4
    rows.append(dict(spacing=a,loop_cost=cost,scaled_cost=cost/a**4,relative_error=abs(cost/a**4-coef)/coef,abelian_loop_cost=norm(U@expm(a*.6j*pauli[0])@adj(U)@expm(-a*.6j*pauli[0])-I)**2/4))
order=np.polyfit(np.log([r['spacing'] for r in rows[-4:]]),np.log([r['relative_error'] for r in rows[-4:]]),1)[0]
# quantum benchmarks: separable and entangled states, NOT generated from classical links
Z=pauli[2]; X=pauli[0]; B0=(Z+X)/np.sqrt(2); B1=(Z-X)/np.sqrt(2)
CHSH=np.kron(Z,B0+B1)+np.kron(X,B0-B1)
singlet=np.array([0,1,-1,0],complex)/np.sqrt(2)
product=np.array([1,0,0,0],complex)
# sample product states, optimize analytically via largest singular value of correlation coefficient matrix
bestprod=0
for _ in range(10000):
    u=rng.normal(size=2)+1j*rng.normal(size=2); u/=norm(u)
    v=rng.normal(size=2)+1j*rng.normal(size=2); v/=norm(v)
    p=np.kron(u,v); bestprod=max(bestprod,abs(np.vdot(p,CHSH@p)))
result=dict(trials=trials,max_errors={k:max(r[k] for r in trials) for k in trials[0] if k!='mean_curved_loop_cost'},mean_curved_loop_cost=float(np.mean([r['mean_curved_loop_cost'] for r in trials])),continuum_coefficient=coef,continuum_rows=rows,error_order=float(order),commutator_norm=float(norm(F)),bell=dict(sampled_product_max=float(bestprod),fixed_settings_exact_product_bound=float(np.sqrt(2)),bell_local_bound=2,explicit_singlet=float(abs(np.vdot(singlet,CHSH@singlet))),local_reduced_state_error=float(norm(singlet.reshape(2,2)@adj(singlet.reshape(2,2))-I/2))),assumptions=['fixed periodic 2D grid','classical complex doublets','imposed SU(2) unitary links','fixed time-independent link background for matter propagation','constant noncommuting gauge potentials','explicit Hilbert tensor product and singlet only in comparison benchmark'])
(out/'circumpunct_algebra_results.json').write_text(json.dumps(result,indent=2))
fig,ax=plt.subplots(figsize=(7,4.3)); a=np.array([r['spacing'] for r in rows]); y=np.array([r['relative_error'] for r in rows]); ax.loglog(a,y,'o-',label='Measured error'); ax.loglog(a,y[-1]*(a/a[-1])**2,'--',label='Second-order reference'); ax.set(xlabel='Link spacing a (dimensionless)',ylabel='Relative Wilson coefficient error',title='Experiment 32 | Continuum curvature limit'); ax.grid(True,which='both',alpha=.25); ax.legend(); fig.tight_layout(); fig.savefig(out/'circumpunct_algebra_test.png',dpi=170); plt.close(fig)
print(json.dumps({k:v for k,v in result.items() if k!='trials'},indent=2))
