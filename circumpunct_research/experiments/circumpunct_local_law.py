import numpy as np
from scipy.ndimage import maximum_filter
from scipy.spatial import cKDTree
N=128; F=.0392; k=.0649; dt=1.; Du=.16; Dv=.08

def lap(a): return sum(np.roll(a,i,axis=j) for i in (-1,1) for j in (0,1))-4*a

def peaks(v):
    return np.argwhere((v==maximum_filter(v,size=9,mode='wrap')) & (v>.15))

def init(seed, kind):
    rng=np.random.default_rng(seed); u=np.ones((N,N)); v=np.zeros_like(u)
    if kind=='weak':
        v=rng.uniform(0,.01,v.shape); u-=v
    else:
        for x,y in rng.integers(15,N-15,size=(3,2)):
            u[x-5:x+6,y-5:y+6]=.5+rng.uniform(-.02,.02,(11,11)); v[x-5:x+6,y-5:y+6]=.25+rng.uniform(-.02,.02,(11,11))
    return u,v

def run(seed,kind,nonlinear=True,steps=6000):
    u,v=init(seed,kind); snaps={0:v.copy()}
    for t in range(1,steps+1):
        r=u*v*v if nonlinear else 0
        u,v=u+dt*(Du*lap(u)-r+F*(1-u)),v+dt*(Dv*lap(v)+r-(F+k)*v)
        if t in (500,1000,2000,4000,5000,6000): snaps[t]=v.copy()
    return snaps

def stats(s):
    a,b=peaks(s[5000]),peaks(s[6000]); d=cKDTree(b,boxsize=N).query(a)[0] if len(b) and len(a) else np.array([])
    return [len(peaks(s[t])) for t in (0,500,1000,2000,4000,5000,6000)], (float(np.mean(d<=3)) if len(d) else None),float(s[6000].max())

if __name__=='__main__':
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    results={}
    for kind,non in [('seeded',True),('seeded',False),('weak',True)]:
        for seed in range(3):
            s=run(seed,kind,non); print(kind,non,seed,stats(s),flush=True); results[kind,non,seed]=s
    s=results['seeded',True,0]; fig,axes=plt.subplots(1,4,figsize=(11,3),layout='constrained')
    for ax,t in zip(axes,[0,1000,4000,6000]):
        ax.imshow(s[t],cmap='viridis',vmin=0,vmax=.4); ax.set_title(f't = {t} | {len(peaks(s[t]))} peaks'); ax.axis('off')
    fig.savefig('/mnt/data/circumpunct_local_law.png',dpi=180)
