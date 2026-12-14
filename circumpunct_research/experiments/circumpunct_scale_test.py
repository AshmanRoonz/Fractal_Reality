"""Grid coarse-graining check; not a test of physical scale invariance by itself."""
from circumpunct_reality_test import *

def evolve(u,v,steps,h=1):
    for _ in range(steps):
        r=u*v*v
        du=DU*lap(u)/h**2+F*(1-u)-r
        dv=DV*lap(v)/h**2+r-A*v
        u+=DT*du;v+=DT*dv
    return u,v

def avg(x,s): return x.reshape(N//s,s,N//s,s).mean(axis=(1,3))
results=[]
for seed in (1,2,3):
    rng=np.random.default_rng(seed)
    u=U0+.002*rng.standard_normal((N,N));v=V0+.002*rng.standard_normal((N,N))
    u,v=evolve(u,v,2400)
    uf,vf=evolve(u.copy(),v.copy(),400)
    for s in (2,4,8):
        uc,vc=evolve(avg(u,s),avg(v,s),400,s)
        ref=avg(vf,s)
        err=np.sqrt(np.mean((vc-ref)**2))/ref.std()
        corr=np.corrcoef(vc.ravel(),ref.ravel())[0,1]
        row=dict(seed=seed,block=s,normalized_rmse=float(err),correlation=float(corr))
        results.append(row);print(row)
(OUT/'circumpunct_scale_results.json').write_text(json.dumps(results,indent=2))
