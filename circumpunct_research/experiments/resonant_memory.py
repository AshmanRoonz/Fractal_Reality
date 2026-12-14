"""Cross-inhibiting pumped resonators; dimensionless RK4, no digital feedback.
Intensity cross-detuning, instantaneous link, no self-phase modulation.
"""
import numpy as np
import csv
from pathlib import Path
P=Path(__file__).parent

def integrate(a,k,p,d,dt,t,control=(0,0),trace=None):
    def rhs(z):
        return p-(1+1j*(d+k*(abs(z[:,::-1])**2+control)))*z
    for i in range(round(t/dt)):
        b=rhs(a);c=rhs(a+dt*b/2);e=rhs(a+dt*c/2);f=rhs(a+dt*e)
        a=a+dt*(b+2*c+2*e+f)/6
        if trace is not None and (i+1)%round(.5/dt)==0: trace.append(abs(a[0])**2)
    return a

def jacobian(a,k):
    def f(z):
        w=z[:2]+1j*z[2:];v=1-(1+1j*k*abs(w[::-1])**2)*w
        return np.r_[v.real,v.imag]
    z=np.r_[a.real,a.imag]; E=np.eye(4)*1e-6
    return np.column_stack([(f(z+v)-f(z-v))/(2e-6) for v in E])

rows=[]; samples=[]
for K in [0,1.5,2,2.1,3,5,10]:
    roots=np.roots([K*K,0,1,-1]) if K else [1]
    s=float(next(z.real for z in roots if abs(np.imag(z))<1e-9 and z.real>0))
    a=np.array([1/(1+1j*K*s)]*2)
    vals=[('symmetric',s,s,max(np.linalg.eigvals(jacobian(a,K)).real))]
    if K>2:
        x=(1+np.sqrt(1-4/K**2))/2;y=1-x
        a=1/(1+1j*K*np.array([y,x]))
        vals.append(('asymmetric',x,y,max(np.linalg.eigvals(jacobian(a,K)).real)))
    for branch,x,y,lam in vals:
        rows.append(dict(test='equilibrium',K=K,branch=branch,high=x,low=y,max_real_eigenvalue=lam))

def trial(K,dt,n=128):
    rng=np.random.default_rng(1213)
    k=K*rng.uniform(.9,1,(n,2));p=rng.uniform(.98,1.02,(n,2));d=rng.uniform(-.05,.05,(n,2))
    a=rng.uniform(0,1,(n,2))*np.exp(1j*rng.uniform(-np.pi,np.pi,(n,2)))
    a=integrate(a,k,p,d,dt,30)
    initial=np.sum((abs(a).max(axis=1)**2>.8)&(abs(a).min(axis=1)**2<.1))
    trace=[abs(a[0])**2]; success=0; hi=[];lo=[]; write_ok=[]
    for j in range(8):
        target=j%2; control=np.zeros((n,2));control[:,1-target]=1.2
        a=integrate(a,k,p,d,dt,8,control,trace)
        a=integrate(a,k,p,d,dt,24,trace=trace)
        z=abs(a)**2; good=(z[:,target]>.8)&(z[:,1-target]<.1)
        success+=good.sum();write_ok.append(int(good.sum()));hi.append(z[:,target].min());lo.append(z[:,1-target].max())
    a=integrate(a,k,p,d,dt,100,trace=trace)
    z=abs(a)**2;ret=((z[:,1]>.8)&(z[:,0]<.1)).sum()
    off=integrate(a,k,np.zeros_like(p),d,dt,12)
    return dict(test='dynamic',K=K,dt=dt,trials=n,initial_binary=int(initial),writes=int(success),attempts=8*n,min_high=min(hi),max_low=max(lo),retained=int(ret),pump_off_max=float((abs(off)**2).max()),per_cycle=str(write_ok)),np.array(trace)
for K,dt,n in [(10,.02,128),(10,.01,128),(0,.02,32),(1.5,.02,32),(3,.02,32)]:
    r,tr=trial(K,dt,n);rows.append(r);print(r,flush=True)
    if K==10 and dt==.01:
        for i,(x,y) in enumerate(tr):samples.append(dict(t=i*.5,A=x,B=y))
keys=list(dict.fromkeys(k for r in rows for k in r))
for name,data,fields in [('resonant_memory_results.csv',rows,keys),('resonant_memory_trace.csv',samples,list(samples[0]))]:
    with open(P/name,'w') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(data)
