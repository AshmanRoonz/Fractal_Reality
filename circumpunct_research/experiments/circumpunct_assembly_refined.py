import numpy as np, json
from numba import njit
from scipy.sparse.csgraph import connected_components
from pathlib import Path
N=32; BOX=20.; T=.07; END=150.
@njit
def simulate(seed,short,long,shoulder,dt):
    np.random.seed(seed); x=np.empty((N,2)); i=0
    while i<N:
        p=np.random.rand(2)*BOX; good=True
        for j in range(i):
            d=p-x[j];d-=BOX*np.round(d/BOX)
            if np.sum(d*d)<.9**2:good=False;break
        if good:x[i]=p;i+=1
    saved=np.empty((151,N,2)); saved[0]=x; k=1
    # snapshot every model time unit
    for t in range(1,int(round(END/dt))+1):
        f=np.zeros_like(x)
        for i in range(N):
            for j in range(i):
                dx=x[i,0]-x[j,0];dy=x[i,1]-x[j,1];dx-=BOX*round(dx/BOX);dy-=BOX*round(dy/BOX);r=np.sqrt(dx*dx+dy*dy)
                if r>6 or r<1e-12:continue
                v=80*min(r-.95,0.)
                for amp,c,w in ((short,1.12,.28),(long,3.0,.55),(-shoulder,1.95,.33)):
                    z=(r-c)/w;v+=amp*z/w*np.exp(-.5*z*z)
                a=-v/r;f[i,0]+=a*dx;f[j,0]-=a*dx;f[i,1]+=a*dy;f[j,1]-=a*dy
        x=(x+dt*f+np.sqrt(2*T*dt)*np.random.randn(N,2))%BOX
        if k<=150 and t==int(round(k/dt)):
            saved[k]=x;k+=1
    return saved

def graph(x,cut):
    d=x[:,None,:]-x[None,:,:];d-=BOX*np.rint(d/BOX);a=np.linalg.norm(d,axis=-1)<cut;np.fill_diagonal(a,False);return a

def measure(x):
    a=graph(x,1.5);b=graph(x,3.65);_,s=connected_components(a);_,w=connected_components(b);sizes=np.bincount(s);ws=np.bincount(w)
    counts=[len(set(s[w==i][sizes[s[w==i]]>=2])) for i in range(len(ws))]; multi=np.array(counts)>=2
    # Count smaller groups inside a larger group, excluding isolated nodes.
    return dict(clusters=int(sum(sizes>=2)),bonded=int(sum(sizes[sizes>=2])),largest_strong=int(max(sizes)),largest_weak=int(max(ws)),multi_members=int(sum(ws[multi])),multi_groups=int(sum(multi)))

if __name__=='__main__':
    results=[]
    for short,long,shoulder in [(1.6,.55,.85),(1.6,0.,.85),(1.6,.55,0.)]:
        for seed in range(5):
            x=simulate(seed,short,long,shoulder,.005);m=[measure(p) for p in x];a=graph(x[100],1.5);surv=np.logical_and.reduce([graph(p,1.5) for p in x[100:]]);r=dict(seed=seed,short=short,long=long,shoulder=shoulder,dt=.005,initial=m[0],final=m[-1],late_mean={k:float(np.mean([v[k] for v in m[100:]])) for k in m[0]},sampled_bond_survival=float(surv.sum()/a.sum()) if a.sum() else None,positions=x[[-1,0,100]].tolist());results.append(r);print(short,long,shoulder,seed,r['final'],r['sampled_bond_survival'],flush=True)
    for seed in range(3):
        x=simulate(seed,1.6,.55,.85,.0025);m=[measure(p) for p in x];a=graph(x[100],1.5);surv=np.logical_and.reduce([graph(p,1.5) for p in x[100:]]);r=dict(seed=seed,short=1.6,long=.55,shoulder=.85,dt=.0025,initial=m[0],final=m[-1],late_mean={k:float(np.mean([v[k] for v in m[100:]])) for k in m[0]},sampled_bond_survival=float(surv.sum()/a.sum()) if a.sum() else None,positions=x[[-1,0,100]].tolist());results.append(r);print('refine',seed,r['final'],r['sampled_bond_survival'],flush=True)
    Path(__file__).with_name('circumpunct_assembly_refined_results.json').write_text(json.dumps(dict(N=N,box=BOX,T=T,results=results),indent=2))
