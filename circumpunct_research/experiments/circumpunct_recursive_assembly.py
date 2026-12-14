import numpy as np, json
from scipy.sparse.csgraph import connected_components
from pathlib import Path
N=48; BOX=15.; DT=.015; STEPS=5000; TEMP=.045

def distances(x):
    d=x[:,None,:]-x[None,:,:]; d-=BOX*np.rint(d/BOX)
    r=np.sqrt(np.sum(d*d,axis=-1)); np.fill_diagonal(r,np.inf)
    return d,r

def measure(x):
    _,r=distances(x); strong=r<1.5; weak=r<3.7
    ns,s=connected_components(strong); nw,w=connected_components(weak)
    sizes=np.bincount(s); ws=np.bincount(w)
    counts=[len(set(s[w==j][sizes[s[w==j]]>=2])) for j in range(nw)]
    multi=np.array(counts)>=2
    return dict(strong_clusters=int(sum(sizes>=2)),strong_members=int(sum(sizes[sizes>=2])),weak_components=int(nw),largest_weak=int(max(ws)),multi_components=int(sum(multi)),members_in_multi=int(sum(ws[multi]))),strong

def run(seed,short,long,dt=DT):
    rng=np.random.default_rng(seed); x=[]
    while len(x)<N:
        p=rng.uniform(0,BOX,2)
        if x:
            d=np.array(x)-p;d-=BOX*np.rint(d/BOX)
            if np.min(np.linalg.norm(d,axis=1))<.86:continue
        x.append(p)
    x=np.array(x); samples=[]; old=None; retained=None
    for t in range(round(STEPS*DT/dt)+1):
        if t in [0,round(15/dt),round(45/dt),round(60/dt),round(75/dt)]:
            m,strong=measure(x); m['time']=round(t*dt,6);samples.append(m)
            if abs(t*dt-45)<dt/2:old=strong.copy();retained=strong.copy()
        d,r=distances(x); rr=np.where(np.isfinite(r),r,10.)
        if retained is not None:retained &= r<1.5
        deriv=80*np.minimum(rr-.95,0)
        for amp,center,width in [(short,1.12,.21),(long,2.95,.55)]:
            z=(rr-center)/width;deriv+=amp*z/width*np.exp(-.5*z*z)
        force=-np.sum((deriv/rr)[...,None]*d,axis=1)
        if t<round(STEPS*DT/dt): x=(x+dt*force+np.sqrt(2*TEMP*dt)*rng.normal(size=x.shape))%BOX
    final,strong=measure(x)
    final['bond_survival_continuous']=float(retained.sum()/old.sum()) if old.sum() else None
    final['bond_survival_endpoint']=float((old&strong).sum()/old.sum()) if old.sum() else None
    return dict(seed=seed,short=short,long=long,dt=dt,samples=samples,final=final,positions=x.tolist())

if __name__=='__main__':
    results=[]
    for short,long in [(1.8,.35),(1.8,0),(0,.35)]:
        for seed in range(6):
            r=run(seed,short,long);results.append(r);print(short,long,seed,r['final'],flush=True)
    for seed in range(2):
        r=run(seed,1.8,.35,DT/2);results.append(r);print('refined',seed,r['final'],flush=True)
    Path(__file__).with_name('circumpunct_recursive_assembly_results.json').write_text(json.dumps(dict(N=N,box=BOX,temperature=TEMP,results=results),indent=2))
