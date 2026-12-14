import numpy as np
import csv
from pathlib import Path
OUT=Path(__file__).resolve().parent

def walks(beta, nonback, trials=128,n=24,steps=2000):
    rng=np.random.default_rng(20261212)
    w=np.zeros((trials,n,n)); a=np.arange(trials); cur=rng.integers(n,size=trials); prev=np.full(trials,-1)
    hist=np.empty((steps+1,trials),dtype=int); hist[0]=cur
    for t in range(steps):
        z=beta*w[a,cur]; z[a,cur]=-np.inf
        if nonback: z[a[prev>=0],prev[prev>=0]]=-np.inf
        p=np.exp(z-np.max(z,axis=1,keepdims=True)); p/=p.sum(1,keepdims=True)
        allowed=np.isfinite(z); p=.98*p+.02*allowed/allowed.sum(1,keepdims=True)
        nxt=(rng.random(trials)[:,None]>np.cumsum(p,axis=1)).sum(1).clip(max=n-1)
        w*=.997; w[a,cur,nxt]+=1; w[a,nxt,cur]+=1
        w[a,cur,nxt]=np.minimum(w[a,cur,nxt],10); w[a,nxt,cur]=np.minimum(w[a,nxt,cur],10)
        prev,cur=cur,nxt; hist[t+1]=cur
    h=hist[-1000:]; back=(h[2:]==h[:-2]).mean()
    end=h[24:]; hits=np.zeros_like(end,dtype=bool)
    for k in range(3,13):
        match=np.ones_like(end,dtype=bool)
        for j in range(k+1): match &= h[24-j:1000-j]==h[24-j-k:1000-j-k]
        for i in range(k):
            for j in range(i+1,k): match &= h[24-i:1000-i]!=h[24-j:1000-j]
        hits |= match
    return [beta,int(nonback),back,hits.mean(),np.mean([len(np.unique(h[:,i])) for i in range(trials)])]

def grav(seed,Q,gravity=True,dt=.02,steps=1000,n=40):
    rng=np.random.default_rng(seed); r=rng.normal(size=(n,3))/np.sqrt(3); r-=r.mean(0); v=rng.normal(size=(n,3)); v-=v.mean(0); m=1/n; eps=.1
    def calc(r):
        diff=r[None,:,:]-r[:,None,:]; d2=(diff**2).sum(2)+eps**2; np.fill_diagonal(d2,np.inf)
        a=m*np.sum(diff*d2[:,:,None]**(-1.5),axis=1); u=-.5*m*m*np.sum(d2**(-.5)); pot=-m*np.sum(d2**(-.5),axis=1)
        return a,u,pot
    a,u,pot=calc(r); v*=np.sqrt(Q*abs(u)/(m*np.sum(v*v))); k=.5*m*np.sum(v*v); e0=k+u if gravity else k
    if not gravity:a*=0
    r0=np.sqrt(np.mean(np.sum(r*r,1))); angles=np.zeros(n); rad=[]; half=[]; bound=[]; drift=0
    for t in range(steps):
        old=r.copy(); v+=.5*dt*a; r+=dt*v; a,u,pot=calc(r)
        if not gravity:a*=0
        v+=.5*dt*a
        if t>=steps//2:
            angles+=np.arctan2(np.linalg.norm(np.cross(old,r),axis=1),np.sum(old*r,axis=1))
        if (t+1)%int(1/dt)==0:
            radii=np.linalg.norm(r,axis=1); rad.append(np.sqrt(np.mean(radii*radii))/r0); half.append(np.median(radii)/r0); bound.append(np.mean(.5*np.sum(v*v,axis=1)+pot<0) if gravity else 0)
            energy=.5*m*np.sum(v*v)+(u if gravity else 0); drift=max(drift,abs(energy-e0)/max(abs(e0),1e-12))
    return [Q,int(gravity),seed,rad[-1],half[-1],np.mean(bound[-5:]),np.mean(angles>2*np.pi),drift]
if __name__=='__main__':
    rows=[walks(b,k) for k in [False,True] for b in [0,0.5,1,2]]
    with open(OUT/'fractal_orbit_walks.csv','w',newline='') as f:
        w=csv.writer(f);w.writerow(['beta','nonbacktracking','backtrack_fraction','repeated_simple_cycle_fraction','mean_distinct_nodes_last1000']);w.writerows(rows)
    print('walks',rows,flush=True)
    rows=[grav(s,q,g) for q,g in [(0.5,True),(1,True),(2.5,True),(1,False)] for s in range(6)]
    fine=[grav(s,1,True,dt=.01,steps=2000) for s in range(3)]
    with open(OUT/'fractal_orbit_gravity.csv','w',newline='') as f:
        w=csv.writer(f);w.writerow(['Q','gravity','seed','final_rms_radius_ratio','final_median_radius_over_initial_rms','late_negative_energy_fraction','late_angular_travel_over_2pi_fraction','max_sampled_relative_energy_error','dt']);w.writerows([r+[.02] for r in rows]+[r+[.01] for r in fine])
    for q,g in [(0.5,1),(1,1),(2.5,1),(1,0)]:
        a=np.array([r[3:] for r in rows if r[:2]==[q,g]]); print(q,g,a.mean(0),flush=True)
    print('fine',np.array([r[3:] for r in fine]).mean(0),flush=True)
