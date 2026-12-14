import numpy as np
from scipy.ndimage import maximum_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pathlib import Path
import json
N=40; OUT=Path(__file__).parent

def rhs(a,b,c):
    lap=sum((np.roll(a,1,k)+np.roll(a,-1,k) for k in range(3)))-6*a
    return a+(1+1j*b)*lap-(1+1j*c)*(a.real*a.real+a.imag*a.imag)*a

def defects(a):
    l=[np.angle(np.roll(a,-1,k)*np.conj(a)) for k in range(3)]
    q=[]
    for k in range(3):
        i,j=(k+1)%3,(k+2)%3
        q.append(np.rint((l[i]+np.roll(l[j],-1,i)-np.roll(l[i],-1,j)-l[j])/(2*np.pi)).astype(np.int8))
    return q

def graph(q):
    n=q[0].shape[0]; ar=np.arange(n**3).reshape((n,)*3); a=[];b=[]
    for k,z in enumerate(q):
        mask=z!=0; a.extend(ar[mask]); b.extend(np.roll(ar,1,k)[mask])
    a=np.asarray(a,int); b=np.asarray(b,int); mask=np.zeros(n**3,bool); mask[a]=True;mask[b]=True
    ids=np.flatnonzero(mask); deg=np.bincount(np.r_[a,b],minlength=n**3)
    if not len(a): return mask.reshape((n,)*3),[],0,0
    g=coo_matrix((np.ones(len(a)),(np.searchsorted(ids,a),np.searchsorted(ids,b))),shape=(len(ids),len(ids))).tocsr()
    _,labels=connected_components(g,directed=False); lengths=np.bincount(labels[np.searchsorted(ids,a)])
    return mask.reshape((n,)*3),sorted(lengths.tolist(),reverse=True),int(np.sum(deg>2)),int(np.sum(deg==1))

def counts(points,scales):
    return [int(len(np.unique(points//s,axis=0))) for s in scales]

def fit(cs,scales):
    return float(-np.polyfit(np.log(scales),np.log(cs),1)[0]) if min(cs)>0 else None

def run(seed,b,c,dt=.05,T=40,n=N):
    rng=np.random.default_rng(seed); a=(.15*(rng.normal(size=(n,)*3)+1j*rng.normal(size=(n,)*3))).astype(np.complex64)
    rows=[]; masks=[]; pts=[]; prev=None; age=None; sample=round(1/dt)
    for step in range(round(T/dt)+1):
        if step%sample==0:
            t=round(step*dt); q=defects(a); mask,lengths,junctions,ends=graph(q); total=sum(lengths)
            div=sum(q[k]-np.roll(q[k],-1,k) for k in range(3))
            assert np.max(abs(div))==0
            if prev is None: overlap=None; age=np.zeros_like(mask,dtype=np.int16)
            else:
                overlap=float((mask & maximum_filter(prev,size=3,mode='wrap')).sum()/max(mask.sum(),1))
                age=np.where(mask,maximum_filter(age,size=3,mode='wrap')+1,0)
            if t>=20: pts.append(np.column_stack((np.argwhere(mask),np.full(mask.sum(),t-20))))
            if t in [0,10,20,30,40]:
                rows.append(dict(t=t,segments=total,components=len(lengths),largest=max(lengths,default=0),junctions=junctions,ends=ends,overlap=overlap,amp=float(np.mean(abs(a)**2)),space_counts=counts(np.argwhere(mask),[1,2,4,8]),long_chain_fraction=float((age[mask]>=10).mean()) if mask.any() else None))
                if t in [20,40]: masks.append(mask.copy())
            prev=mask
        if step<round(T/dt):
            mid=a+.5*dt*rhs(a,b,c); a+=dt*rhs(mid,b,c)
    p=np.concatenate(pts); sc=[1,2,4,8]; bc=counts(p,sc); r=rows[-1]
    return dict(seed=seed,b=b,c=c,dt=dt,n=n,rows=rows,space_slope=fit(r['space_counts'],sc),spacetime_counts=bc,spacetime_slope=fit(bc,sc),space_local_slopes=[float(np.log2(r['space_counts'][i]/r['space_counts'][i+1])) for i in range(3)] if min(r['space_counts'])>0 else []),masks,a

if __name__=='__main__':
    import sys
    name,seed=sys.argv[1:3]; seed=int(seed); b,c={'spiral':(0,.7),'unstable':(2,-1.5),'relaxation':(0,0)}[name]; dt=float(sys.argv[3]) if len(sys.argv)>3 else .05
    result,masks,a=run(seed,b,c,dt=dt); result['regime']=name
    suffix=f'{name}_{seed}_{dt}'; (OUT/f'c3d_{suffix}.json').write_text(json.dumps(result,indent=2)); np.savez_compressed(OUT/f'c3d_{suffix}.npz',masks=masks,phase=np.angle(a),amp=abs(a)); print(json.dumps(result),flush=True)
