import numpy as np
from scipy.spatial.distance import cdist
from scipy.sparse.csgraph import connected_components
from scipy.sparse import csr_matrix
from itertools import combinations
import json

N=96; DT=.04; STEPS=2000
# Dimensionless, open 3D model. Single smooth interaction length; no group labels.
def simulate(seed, coupling=1., steps=STEPS):
    rng=np.random.default_rng(seed)
    x=rng.uniform(-3,3,(N,3)); th=rng.uniform(-np.pi,np.pi,N); w=rng.normal(0,.12,N)
    snapshots={0:(x.copy(),th.copy())}
    for t in range(1,steps+1):
        dx=x[None,:,:]-x[:,None,:]; r2=np.einsum('ijk,ijk->ij',dx,dx); r=np.sqrt(r2+1e-8)
        np.fill_diagonal(r,1.); np.fill_diagonal(r2,0.)
        k=np.exp(-r2/(2*1.4**2)); np.fill_diagonal(k,0)
        d=th[None,:]-th[:,None]; co=np.cos(d)
        # Phase-dependent attraction, short-distance repulsion. Smooth, local kernel.
        f=k*((.4+coupling*.65*co)-.12/(r2+.025)**1.5)
        vel=np.einsum('ij,ijk->ik',f,dx)/np.maximum(1,k.sum(1))[:,None]
        rate=w+coupling*1.5*(k*np.sin(d)).sum(1)/np.maximum(1,k.sum(1))
        x+=DT*vel; th+=DT*rate
        if t%100==0: snapshots[t]=(x.copy(),th.copy())
    return snapshots

def groups(x,cut):
    d=cdist(x,x); nc,lab=connected_components(csr_matrix(d<cut),directed=False)
    return [np.flatnonzero(lab==j) for j in range(nc) if np.sum(lab==j)>=4]
def coherence(th):return abs(np.mean(np.exp(1j*th)))
def stability(gs,old):
    if not gs:return 0.
    return sum(len(g)*max([len(np.intersect1d(g,h))/len(np.union1d(g,h)) for h in old] or [0]) for g in gs)/sum(map(len,gs))
def measure(sn):
    x,th=sn[2000]; oldx,_=sn[1500]
    out={'global_R':float(coherence(th)),'cuts':{}}
    for cut in [.45,.65,.9,1.3,1.8]:
        gs=groups(x,cut); old=groups(oldx,cut)
        out['cuts'][str(cut)]={'sizes':sorted(map(len,gs),reverse=True),'R':round(sum(len(g)*coherence(th[g]) for g in gs)/sum(map(len,gs)),4) if gs else None,'J':round(stability(gs,old),4)}
    return out
if __name__=='__main__':
    results={}
    for c in [1.,0.]:
        for s in range(3):
            sn=simulate(s,c); m=measure(sn); results[f'{c}_{s}']=m; print(c,s,m,flush=True)
            np.savez_compressed(f'/mnt/data/field_run_{c}_{s}.npz',**{f'x{t}':v[0] for t,v in sn.items()},**{f'th{t}':v[1] for t,v in sn.items()})
    with open('/mnt/data/field_results.json','w') as f:json.dump(results,f,indent=2)
