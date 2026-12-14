"""Local repair of q-ary tensor parity codes. No original data visible to decoder."""
import numpy as np, csv
from itertools import product
from pathlib import Path
OUT=Path(__file__).resolve().parent

def encode(data,q,d):
    for ax in range(1,d+1):
        data=np.concatenate((data,(-data.sum(axis=ax,keepdims=True))%q),axis=ax)
    return data.reshape(len(data),-1).astype(np.int16)

def geometry(d):
    coords=np.array(list(product(range(3),repeat=d))); idx=np.arange(3**d).reshape((3,)*d)
    nbr=np.empty((len(coords),d,2),int)
    for i,c in enumerate(coords):
        for ax in range(d):
            points=np.repeat(c[None,:],2,axis=0); points[:,ax]=(c[ax]+np.array([1,2]))%3
            nbr[i,ax]=idx[tuple(points.T)]
    return nbr,[np.flatnonzero(coords.sum(axis=1)%3==c) for c in range(3)]

def sweep(x,q,nbr,groups,order):
    changes=0
    for k in order:
        g=groups[k]
        votes=(-x[:,nbr[g]].sum(axis=-1))%q
        scores=(votes[...,None]==np.arange(q)).sum(axis=2)
        best=scores.argmax(axis=-1); current=x[:,g]
        cur_score=np.take_along_axis(scores,current[...,None],axis=-1)[...,0]; top=scores.max(axis=-1)
        update=(top>cur_score)&((scores==top[...,None]).sum(axis=-1)==1)
        x[:,g]=np.where(update,best,current); changes+=update.sum()
    return changes

def valid(x,q,nbr):
    return ((x[:,nbr].sum(axis=-1)+x[:,:,None])%q==0).all(axis=(1,2))

def run(q,d,p,seed,trials=128,cycles=60,sweeps=4):
    rng=np.random.default_rng(seed); nbr,groups=geometry(d)
    ref=encode(rng.integers(0,q,(trials,)+(2,)*d,dtype=np.int16),q,d)
    x=ref.copy(); control=ref.copy(); survive=np.ones(trials,bool); repair_total=0
    exact_history=[]; wrong_history=[]
    for t in range(cycles):
        noise=(rng.random(x.shape)<p)*rng.integers(1,q,x.shape,dtype=np.int16)
        x=(x+noise)%q; control=(control+noise)%q
        for _ in range(sweeps):
            changes=sweep(x,q,nbr,groups,rng.permutation(3)); repair_total+=changes
            if not changes: break
        exact=(x==ref).all(axis=1); survive &= exact
        exact_history.append(exact.mean()); wrong_history.append((valid(x,q,nbr)&~exact).mean())
    return dict(q=q,d=d,p=p,trials=trials,cycles=cycles,sweeps=sweeps,final_exact=exact_history[-1],continuous_exact=survive.mean(),mean_exact=np.mean(exact_history),final_valid_wrong=wrong_history[-1],final_invalid=1-exact_history[-1]-wrong_history[-1],final_cell_accuracy=(x==ref).mean(),control_cell_accuracy=(control==ref).mean(),control_final_exact=(control==ref).all(axis=1).mean(),repair_updates=repair_total)

if __name__=='__main__':
    rng=np.random.default_rng(1211)
    for q in (2,3,5):
        for d in (1,2,3,4):
            n=3**d; nbr,g=geometry(d)
            ref=encode(rng.integers(0,q,(32,)+(2,)*d,dtype=np.int16),q,d)
            a=np.repeat(ref,n*(q-1),axis=0); x=a.copy()
            sites=np.tile(np.repeat(np.arange(n),q-1),32); delta=np.tile(np.arange(1,q),32*n)
            x[np.arange(len(x)),sites]=(x[np.arange(len(x)),sites]+delta)%q
            for _ in range(4): sweep(x,q,nbr,g,rng.permutation(3))
            print('single',q,d,int((x==a).all(axis=1).sum()),len(a),flush=True)
    rows=[]
    for q in (3,2,5):
        for d in (2,3,4):
            for p in (.01,.03,.08,.15):
                row=run(q,d,p,20261211+100*d+round(p*100)); rows.append(row)
                print(q,d,p,'exact',row['final_exact'],'continuous',row['continuous_exact'],'wrong valid',row['final_valid_wrong'],'cell',row['final_cell_accuracy'],flush=True)
    with open(OUT/'rtm_local_repair_results.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
