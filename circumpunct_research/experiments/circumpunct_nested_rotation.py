"""Nested internal rotation: two coupled planar Jacobi modes.
All units dimensionless. Run with Python, NumPy, SciPy.
No spatial dimension is inferred; these are internal field coordinates.
"""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp

def cross(a,b):
    return a[...,0]*b[...,1]-a[...,1]*b[...,0]

def run(kappa, lam=.5, duration=40, tol=1e-10):
    # H= (|p|²+|s|²+|u|²+|v|²)/2 + lam |u|²|v|²/2 + kappa |u-v|²/2
    w=np.sqrt(1+lam)
    initial=np.array([1.,0.,1.,0.,0.,w,0.,-w])
    def rhs(t,z):
        u,v,p,s=z.reshape(4,2)
        return np.r_[p,s,-(1+lam*(v@v))*u-kappa*(u-v),-(1+lam*(u@u))*v+kappa*(u-v)]
    t=np.linspace(0,duration,4001)
    sol=solve_ivp(rhs,(0,duration),initial,t_eval=t,method='DOP853',rtol=tol,atol=tol*.01)
    assert sol.success
    u,v,p,s=sol.y.T.reshape(-1,4,2).transpose(1,0,2)
    u2=(u*u).sum(1); v2=(v*v).sum(1)
    H=.5*(u2+v2+(p*p).sum(1)+(s*s).sum(1))+lam/2*u2*v2+kappa/2*((u-v)**2).sum(1)
    la=cross(u,p); lb=cross(v,s); A=abs(la)+abs(lb); V=u2+v2
    torque=kappa*cross(u,v)
    # Local derivative from ODE, not finite differences
    forces=np.stack([rhs(0,z) for z in sol.y.T]).reshape(-1,4,2)
    residual=np.max(abs(cross(u,forces[:,2])-torque))
    crossings=np.flatnonzero(la[:-1]*la[1:]<0)
    # Exact Cauchy bound at each instant, irrespective of conservation of A
    bound=A*A/(2*H)
    result=dict(kappa=kappa,lam=lam,initial_energy=float(H[0]),initial_activity=float(A[0]),min_activity_fraction=float(A.min()/A[0]),max_activity_fraction=float(A.max()/A[0]),min_variance=float(V.min()),max_net_angular_momentum_error=float(np.max(abs(la+lb))),max_relative_energy_error=float(np.max(abs(H/H[0]-1))),max_torque_identity_error=float(residual),min_bound_margin=float(np.min(V-bound)),first_sign_crossing_sample=float(t[crossings[0]]) if crossings.size else None, max_radial_error=float(max(np.max(abs(u2-1)),np.max(abs(v2-1)))))
    if kappa==0:
        exact=np.c_[np.cos(w*t),np.sin(w*t),np.cos(w*t),-np.sin(w*t)]
        result['max_exact_position_error']=float(np.max(abs(sol.y[:4].T-exact)))
    return result,dict(t=t[::40].tolist(),activity_fraction=(A/A[0])[::40].tolist(),L_A=la[::40].tolist(),L_B=lb[::40].tolist(),variance=V[::40].tolist())

def hierarchy_test():
    rng=np.random.default_rng(2026)
    max_err=0.; max_V_err=0.; min_margin=float('inf')
    for _ in range(500):
        x=rng.normal(size=(16,2)); p=rng.normal(size=(16,2))
        x-=x.mean(0);p-=p.mean(0)
        J=cross(x,p).sum(); V=(x*x).sum(); K=.5*(p*p).sum()
        # Decompose into 4 groups of 4, plus group centroid motion
        xx=x.reshape(4,4,2); pp=p.reshape(4,4,2)
        X=xx.mean(1); P=pp.mean(1)
        dx=xx-X[:,None]; dp=pp-P[:,None]
        local=cross(dx,dp).sum(1)
        orbital=4*cross(X,P).sum()
        max_err=max(max_err,abs(J-local.sum()-orbital))
        max_V_err=max(max_V_err,abs(V-(dx*dx).sum()-4*(X*X).sum()))
        min_margin=min(min_margin,V-(abs(local).sum()+abs(orbital))**2/(2*K))
    return dict(random_cases=500,max_decomposition_error=max_err,max_variance_decomposition_error=max_V_err,min_bound_margin=min_margin)

if __name__=='__main__':
    result={'runs':[],'series':{},'hierarchy':hierarchy_test()}
    for k in [0,.01,.05,.2,1.]:
        r,s=run(k); result['runs'].append(r);result['series'][str(k)]=s
    r,_=run(.2,tol=1e-12); result['refinement']=r
    path=Path(__file__).with_name('circumpunct_nested_rotation_results.json')
    path.write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!='series'},indent=2))
