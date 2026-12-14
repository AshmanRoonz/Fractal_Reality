import numpy as np
from recursive_field_experiment import groups,coherence,stability
from scipy.spatial.distance import cdist
import json
N=96; DT=.04; STEPS=3000
# One length parameter; sign of phase coupling reverses with distance.
def simulate(seed, a=.15, b=.9, q=1., sigma=1.4):
    rng=np.random.default_rng(seed);x=rng.uniform(-3,3,(N,3));th=rng.uniform(-np.pi,np.pi,N);w=rng.normal(0,.12,N)
    sn={0:(x.copy(),th.copy())}
    for t in range(1,STEPS+1):
        dx=x[None,:,:]-x[:,None,:];r2=np.einsum('ijk,ijk->ij',dx,dx);k=np.exp(-r2/(2*sigma**2));np.fill_diagonal(k,0)
        d=th[None,:]-th[:,None];norm=np.maximum(1,k.sum(1))
        f=k*(a+b*np.cos(d)-.12/(r2+.025)**1.5)
        vel=np.einsum('ij,ijk->ik',f,dx)/norm[:,None]
        rate=w+1.5*(k*(1-q*r2/sigma**2)*np.sin(d)).sum(1)/norm
        x+=DT*vel;th+=DT*rate
        if t%100==0:sn[t]=(x.copy(),th.copy())
    return sn

def measure(sn):
    x,th=sn[3000];oldx,_=sn[2500];out={'global_R':float(coherence(th)),'extent':float(np.max(cdist(x,x))),'cuts':{}}
    for cut in [.45,.65,.9,1.3,1.8,2.5,3.5]:
        gs=groups(x,cut);old=groups(oldx,cut)
        out['cuts'][str(cut)]={'sizes':sorted(map(len,gs),reverse=True),'R':round(sum(len(g)*coherence(th[g]) for g in gs)/sum(map(len,gs)),4) if gs else None,'J':round(stability(gs,old),4)}
    return out
if __name__=='__main__':
    res={}
    for a,q in [(0.15,.4),(.15,1.),(.4,1.),(.4,1.5),(.7,1.)]:
        sn=simulate(0,a=a,q=q);m=measure(sn);res[str((a,q,0))]=m;print(a,q,m,flush=True)
        np.savez_compressed(f'/mnt/data/variant_{a}_{q}_0.npz',**{f'x{t}':v[0] for t,v in sn.items()},**{f'th{t}':v[1] for t,v in sn.items()})
    with open('/mnt/data/field_variant_results.json','w') as f:json.dump(res,f,indent=2)
