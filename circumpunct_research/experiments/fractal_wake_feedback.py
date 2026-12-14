"""Dimensionless 2D pilot-wave toy model. Requires NumPy, SciPy.
No central force, imposed orbit or distance. Finite plane-wave approximation to J0.
Run from any directory; results written beside script. Exploratory and validation seeds separated.
"""
import numpy as np
import csv
from pathlib import Path
from scipy.special import jn_zeros
OUT=Path(__file__).resolve().parent

def run(tau,A,seed=76,trials=64,dt=.04,T=160,modes=64,kind='full',return_history=False):
    rng=np.random.default_rng(seed)
    th=np.arange(modes)*2*np.pi/modes
    k=np.stack([np.cos(th),np.sin(th)],axis=1)
    ang=rng.uniform(0,2*np.pi,trials); r=rng.uniform(1,12,trials)
    d=np.stack([np.cos(ang),np.sin(ang)],axis=-1)*r[:,None]/2
    x=np.stack([d,-d],axis=1); v=rng.normal(0,.35,x.shape)
    W=np.exp(-1j*(x@k.T)); decay=np.exp(-dt/tau) if tau else 0
    hist=[]; sample=round(.4/dt)
    for t in range(round(T/dt)):
        phase=np.exp(1j*(x@k.T))
        field=W.sum(axis=1,keepdims=True)
        if kind=='self_only': field=W
        if kind=='other_only': field=field-W
        F=(phase*field).imag@k/modes
        v=(v+dt*A*F)/(1+dt); x=x+dt*v
        W=decay*W+(1-decay)*np.exp(-1j*(x@k.T))
        if (t+1)%sample==0: hist.append(x.copy())
    h=np.array(hist); h=h[len(h)//2:]; d=h[:,:,0]-h[:,:,1]; r=np.linalg.norm(d,axis=-1)
    turns=np.diff(np.unwrap(np.arctan2(d[:,:,1],d[:,:,0]),axis=0)[[0,-1]],axis=0)[0]/(2*np.pi)
    mean=r.mean(0); cv=r.std(0)/(mean+1e-12)
    orbit=(abs(turns)>3)&(cv<.15)&(mean>.1)&(mean<20)
    speed=np.linalg.norm(np.diff(h,axis=0),axis=-1).mean(axis=(0,2))/.4
    rest=(speed<.01)&(cv<.01)
    roots=jn_zeros(1,7)[::2]; nearest=np.min(abs(mean[:,None]-roots),axis=1)
    rows=[dict(seed=seed,tau=tau,A=A,kind=kind,dt=dt,modes=modes,T=T,trial=i,mean_separation=mean[i],separation_cv=cv[i],turns=turns[i],mean_speed=speed[i],orbit=int(orbit[i]),rest=int(rest[i]),near_static_root=int(nearest[i]<.05)) for i in range(trials)]
    print(seed,tau,A,kind,dt,modes,'orbits',orbit.sum(),'rest',rest.sum(),'orb separations',np.round(mean[orbit],4),'median',np.median(mean),flush=True)
    return (rows,np.array(hist)) if return_history else rows

if __name__=='__main__':
    allrows=[]
    for tau,A,kind in [(0,4,'full'),(.5,2,'full'),(1,4,'full'),(2,4,'full'),(1,0,'full'),(1,4,'self_only'),(1,4,'other_only'),(1,8,'full')]:
        allrows+=run(tau,A,seed=762,trials=64,kind=kind)
    for dt,modes in [(.02,128),(.04,128)]:
        allrows+=run(1,4,seed=762,trials=64,dt=dt,modes=modes)
    # longer follow-up on same initial conditions, not an independent sample
    allrows+=run(1,4,seed=762,trials=64,dt=.04,modes=96,T=320)
    with open(OUT/'fractal_wake_feedback_results.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(allrows[0]));w.writeheader();w.writerows(allrows)
