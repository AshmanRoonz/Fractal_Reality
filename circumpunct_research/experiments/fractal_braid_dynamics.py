"""Periodic elastic strands with Lennard-Jones interactions. Geometry assumed.
Run with NumPy and SciPy; outputs CSVs next to this script."""
import numpy as np, csv
from scipy.optimize import minimize, minimize_scalar
from pathlib import Path
OUT=Path(__file__).resolve().parent
I,J=np.triu_indices(3,1)
def ef(x,T,eps=1.):
    T=np.broadcast_to(np.asarray(T),(3,))[None,:,None]
    d=np.roll(x,-1,axis=0)-x
    E=.5*np.sum(T*d*d); F=T*(d-np.roll(d,1,axis=0))
    if eps:
        for i,j in zip(I,J):
            r=x[:,i]-x[:,j]; r2=np.sum(r*r,axis=1); u=r2**-3
            E+=4*eps*np.sum(u*u-u)
            f=(24*eps*(2*u*u-u)/r2)[:,None]*r
            F[:,i]+=f; F[:,j]-=f
    return E,F
def helix(M,q,T):
    s=np.sin(np.pi*q/M)**2
    d=minimize_scalar(lambda d:2*T*d*d*s+12*(d**-12-d**-6),bounds=(.85,2),method='bounded').x
    a=2*np.pi*(q*np.arange(M)[:,None]/M+np.arange(3)[None,:]/3)
    return d/np.sqrt(3)*np.stack([np.cos(a),np.sin(a)],axis=-1)
def topology(x):
    r=x[:,I]-x[:,J]; r1=np.roll(r,-1,axis=0); d=r1-r
    w=np.sum(np.arctan2(r[:,:,0]*r1[:,:,1]-r[:,:,1]*r1[:,:,0],np.sum(r*r1,axis=-1)),axis=0)/(2*np.pi)
    t=np.clip(-np.sum(r*d,axis=-1)/np.maximum(np.sum(d*d,axis=-1),1e-30),0,1)
    return w,np.min(np.linalg.norm(r+t[:,:,None]*d,axis=-1))
def relax(M,q,T,seed):
    rng=np.random.default_rng(seed); x=helix(M,q,T)+rng.normal(0,.035,(M,3,2))
    def fun(y):
        e,f=ef(y.reshape(M,3,2),T); return e,-f.ravel()
    sol=minimize(fun,x.ravel(),jac=True,method='L-BFGS-B',options={'maxiter':1200,'ftol':1e-12,'gtol':1e-7})
    y=sol.x.reshape(M,3,2); w,md=topology(y); e,f=ef(y,T)
    return dict(M=M,turns=q,tension=T,seed=seed,converged=sol.success,energy_per_slice=e/M,max_force=np.max(np.abs(f)),w01=w[0],w02=w[1],w12=w[2],min_segment_gap=md)
def dynamics(M,q,dt,unequal,seed):
    T=np.array([.8,1,1.2]) if unequal else np.ones(3)
    rng=np.random.default_rng(seed); x=helix(M,q,1)+rng.normal(0,.025,(M,3,2)); x-=x.mean(axis=1,keepdims=True)
    a=2*np.pi*np.arange(M)/M; x[:,:,0]+=.4*np.sin(a)[:,None]
    v=rng.normal(0,.08,x.shape); v-=v.mean(axis=1,keepdims=True)
    Q=x.mean(axis=1).copy(); omega=2*np.sin(np.pi/M)
    E,F=ef(x,T); E0=E+.5*np.sum(v*v); err=0.; cmerr=0.; gap=np.inf; werr=0.; maxsep=0.
    for step in range(1,round(40/dt)+1):
        v+=.5*dt*F; x+=dt*v; E,F=ef(x,T); v+=.5*dt*F
        if step%round(.2/dt)==0:
            err=max(err,abs(E+.5*np.sum(v*v)-E0)/abs(E0))
            expected=Q*np.cos(omega*step*dt)
            cmerr=max(cmerr,np.sqrt(np.mean(np.sum((x.mean(axis=1)-expected)**2,axis=1))))
            w,md=topology(x); gap=min(gap,md); werr=max(werr,max(abs(w-q)))
            maxsep=max(maxsep,np.max(np.linalg.norm(x[:,I]-x[:,J],axis=-1)))
    return dict(M=M,turns=q,dt=dt,unequal_tension=unequal,seed=seed,max_relative_energy_error=err,max_cm_rms_error=cmerr,min_sampled_segment_gap=gap,max_sampled_winding_error=werr,max_pair_distance=maxsep)
def save(name,rows):
    with open(OUT/name,'w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=rows[0]);wr.writeheader();wr.writerows(rows)
if __name__=='__main__':
    R=[relax(M,q,T,seed) for M in (32,64) for q in (0,1,2,3) for T in (1,5) for seed in range(3)]
    save('fractal_braid_relaxation.csv',R)
    print('relaxation',len(R),'converged',sum(r['converged'] for r in R),'negative energy',sum(r['energy_per_slice']<0 for r in R),'retained',sum(max(abs(r[k]-r['turns']) for k in ('w01','w02','w12'))<1e-6 for r in R),flush=True)
    D=[dynamics(64,1,dt,u,seed) for dt in (.01,.005) for u in (False,True) for seed in range(3)]
    save('fractal_braid_dynamics.csv',D)
    for r in D: print(r,flush=True)

def capture(M,seed,eps):
    rng=np.random.default_rng(seed)
    a=2*np.pi*np.arange(3)/3
    x=np.broadcast_to(2.0*np.stack([np.cos(a),np.sin(a)],axis=-1),(M,3,2)).copy()
    x+=rng.normal(0,.08,x.shape)
    initial=np.mean(np.linalg.norm(x[:,I]-x[:,J],axis=-1))
    def fun(y):
        e,f=ef(y.reshape(M,3,2),1,eps); return e,-f.ravel()
    sol=minimize(fun,x.ravel(),jac=True,method='L-BFGS-B',options={'maxiter':1500,'ftol':1e-12,'gtol':1e-7})
    y=sol.x.reshape(M,3,2); w,md=topology(y)
    return dict(seed=seed,attraction=eps,initial_mean_gap=initial,final_mean_gap=np.mean(np.linalg.norm(y[:,I]-y[:,J],axis=-1)),energy_per_slice=sol.fun/M,w01=w[0],w02=w[1],w12=w[2],min_segment_gap=md,converged=sol.success)
if __name__=='__main__':
    C=[capture(32,s,e) for e in (0.,1.) for s in range(6)]
    save('fractal_braid_capture.csv',C)
    for r in C: print(r)
