import numpy as np
import json
from pathlib import Path
from itertools import combinations
rng=np.random.default_rng(37)

def norm(x): return float(np.linalg.norm(x))
def unitary(r):
    q,_=np.linalg.qr(rng.normal(size=(r,r))+1j*rng.normal(size=(r,r)))
    return q

def frame(Z):
    r=Z.shape[1]; e,u=np.linalg.eigh(np.eye(r)+Z.conj().T@Z)
    return np.vstack([np.eye(r),Z])@((u*e**(-.5))@u.conj().T)

def link(a,b):
    u,s,vh=np.linalg.svd(a.conj().T@b)
    return u@vh,s

def loop(frames):
    W=np.eye(frames[0].shape[1],dtype=complex); leakage=0
    for a,b in zip(frames,frames[1:]+frames[:1]):
        U,s=link(a,b); W=W@U; leakage=max(leakage,1-min(s))
    return W,float(leakage)

def path(h,i,j,steps=16):
    pts=[]; e=np.eye(3); corners=[np.zeros(3),h*e[i],h*(e[i]+e[j]),h*e[j]]
    for a,b in zip(corners,corners[1:]+corners[:1]):
        pts.extend(a+(b-a)*t/steps for t in range(steps))
    return pts

def generators(r):
    if r==1: return np.eye(r),1j*np.eye(r),np.zeros((r,r),complex)
    t=np.zeros((r,r),complex); t[0,1]=t[1,0]=.5
    s=np.zeros((r,r),complex)
    if r==2: s[0,0]=.5;s[1,1]=-.5
    else: s[1,2]=s[2,1]=.5
    return np.eye(r),1j*t,1j*s

results={'seed':37,'steps_per_side':16,'loops':{},'curvature_span':{},'checks':{}}
for r in (1,2,3,4):
    A,B,C=generators(r); F=A.conj().T@B-B.conj().T@A; H=A.conj().T@C-C.conj().T@A
    make=lambda p:frame(p[0]*A+p[1]*B+p[2]*C)
    rows=[]
    for h in (.2,.1,.05,.025,.0125):
        vs=[make(p) for p in path(h,0,1)]; ws=[make(p) for p in path(h,0,2)]
        W,loss=loop(vs); X,_=loop(ws)
        gs=[unitary(r) for v in vs]; Wg,_=loop([v@g for v,g in zip(vs,gs)])
        rows.append(dict(h=h,loop_distance=norm(W-np.eye(r)),curvature_error=norm((W-np.eye(r))/h**2-F),commutator=norm(W@X-X@W),commutator_scaled=norm(W@X-X@W)/h**4,gauge_covariance_error=norm(Wg-gs[0].conj().T@W@gs[0]),max_link_singular_deficit=loss,unitarity_error=norm(W.conj().T@W-np.eye(r))))
    results['loops'][str(r)]={'rows':rows,'curvature_norm':norm(F),'curvature_commutator_norm':norm(F@H-H@F)}
    # A and B range over real tangent basis to Gr(r,r+1) at Z=0.
    basis=[np.eye(r,dtype=complex)[i:i+1] * phase for phase in (1,1j) for i in range(r)]
    curvs=[a.conj().T@b-b.conj().T@a for a,b in combinations(basis,2)]
    columns=np.stack([np.r_[v.real.ravel(),v.imag.ravel()] for v in curvs],axis=1)
    results['curvature_span'][str(r)]={'ambient_dimension':r+1,'rank':int(np.linalg.matrix_rank(columns)),'u_r_dimension':r*r}
# Pure frame control, fixed subspace vs all ambient frames.
for D,r in ((3,3),(6,3),(2,1)):
    fixed=np.eye(D,dtype=complex)[:,:r]
    W,_=loop([fixed@unitary(r) for _ in range(20)])
    results['checks'][f'fixed_subspace_{D}_{r}']=norm(W-np.eye(r))
# Mediator minimization and covariance: direct numerical residual of energy formula.
err=0;cov=0;rec=0
for _ in range(100):
    a=frame(rng.normal(size=(3,3))+1j*rng.normal(size=(3,3)))
    b=frame(rng.normal(size=(3,3))+1j*rng.normal(size=(3,3)))
    x=rng.normal(size=3)+1j*rng.normal(size=3); y=rng.normal(size=3)+1j*rng.normal(size=3)
    m=(a@x+b@y)/2
    E=norm(m-a@x)**2+norm(m-b@y)**2
    formula=.5*(norm(x)**2+norm(y)**2-2*np.real(x.conj()@a.conj().T@b@y))
    err=max(err,abs(E-formula)); U,_=link(a,b); R,_=link(b,a); rec=max(rec,norm(U-R.conj().T))
    g,h=unitary(3),unitary(3); Up,_=link(a@g,b@h);cov=max(cov,norm(Up-g.conj().T@U@h))
results['checks'].update(mediator_energy_error=err,link_covariance_error=cov,reciprocity_error=rec)
# singular overlap example
results['checks']['orthogonal_modes_overlap_singular_values']=np.linalg.svd(np.eye(4)[:,:2].T@np.eye(4)[:,2:],compute_uv=False).tolist()
out=Path(__file__).with_name('circumpunct_boundary_gauge_results.json');out.write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))
