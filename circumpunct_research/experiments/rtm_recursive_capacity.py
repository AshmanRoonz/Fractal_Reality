"""Nested local correction with matched 81-trit tensor-code controls.
All methods receive identical corruption masks; no decoder reads reference data.
Requires rtm_local_repair.py in same directory.
"""
import numpy as np, csv
from pathlib import Path
from rtm_local_repair import encode, geometry, sweep, valid
Q=3
N2,G2=geometry(2); N4,G4=geometry(4)
DATA=np.array([0,1,3,4]); OUT=Path(__file__).resolve().parent

def inner(x,rng):
    sweep(x.reshape(-1,9),Q,N2,G2,rng.permutation(3))

def outer(x,rng):
    for k in rng.permutation(3):
        g=G2[k]; symbols=x[:,:,DATA]
        votes=(-symbols[:,N2[g],:].sum(axis=3))%Q
        agree=(votes[:,:,0,:]==votes[:,:,1,:]).all(axis=-1)
        proposed=encode(votes[:,:,0,:].reshape(-1,2,2),Q,2).reshape(len(x),len(g),9)
        x[:,g,:]=np.where(agree[:,:,None],proposed,x[:,g,:])

def repair(x,method,rng):
    if method=='none': return
    if method=='hybrid':
        for _ in range(4):
            sweep(x.reshape(-1,81),Q,N4,G4,rng.permutation(3))
            outer(x,rng)
        return
    if method.startswith('flat'):
        a=x.reshape(-1,81)
        for _ in range(int(method[4:])):
            if not sweep(a,Q,N4,G4,rng.permutation(3)): break
    else:
        for _ in range(4):
            inner(x,rng)
            if method=='recursive': outer(x,rng)

def trial(scenario,p,b,seed=42,trials=128,cycles=40):
    rng=np.random.default_rng(seed)
    ref=encode(rng.integers(0,Q,(trials,2,2,2,2),dtype=np.int16),Q,4).reshape(trials,9,9)
    methods=['none','inner','flat4','flat8','recursive','hybrid']
    states={m:ref.copy() for m in methods}
    dec_rng={m:np.random.default_rng(seed+100+i) for i,m in enumerate(methods)}
    survival={m:np.ones(trials,bool) for m in methods}; mean={m:[] for m in methods}
    for t in range(cycles):
        noise=(rng.random(ref.shape)<p)*rng.integers(1,Q,ref.shape,dtype=np.int16)
        burst=rng.random(trials)<b; blocks=rng.integers(0,9,trials)
        delta=encode(rng.integers(0,Q,(trials,2,2),dtype=np.int16),Q,2)
        zero=(delta==0).all(axis=1)
        delta[zero]=encode(np.array([[[1,0],[0,0]]],dtype=np.int16),Q,2)[0]
        noise[np.arange(trials),blocks]=(noise[np.arange(trials),blocks]+delta*burst[:,None])%Q
        for m,x in states.items():
            x[:]=(x+noise)%Q; repair(x,m,dec_rng[m]); exact=(x==ref).all(axis=(1,2))
            survival[m]&=exact;mean[m].append(exact.mean())
    rows=[]
    for m,x in states.items():
        exact=(x==ref).all(axis=(1,2)); ok=valid(x.reshape(-1,81),Q,N4)
        rows.append(dict(scenario=scenario,p=p,burst_probability=b,method=m,trials=trials,cycles=cycles,final_exact=exact.mean(),continuous_exact=survival[m].mean(),mean_exact=np.mean(mean[m]),cell_accuracy=(x==ref).mean(),coherent_wrong=(ok&~exact).mean(),invalid=(~ok).mean()))
    return rows

def single_block():
    from itertools import product
    data=np.array(list(product(range(3),repeat=4))[1:],dtype=np.int16).reshape(-1,2,2)
    delta=encode(data,Q,2); x=np.zeros((9*80,9,9),dtype=np.int16)
    x[np.arange(len(x)),np.repeat(np.arange(9),80)]=np.tile(delta,(9,1))
    for m in ('inner','flat4','flat8','recursive','hybrid'):
        a=x.copy();repair(a,m,np.random.default_rng(10));print('single coherent block',m,(a==0).all(axis=(1,2)).sum(),len(a),flush=True)

if __name__=='__main__':
    single_block(); rows=[]
    for i,(name,p,b) in enumerate([('independent 3%',.03,0),('independent 8%',.08,0),('coherent block shocks',0,.25),('mixed',.03,.25)]):
        result=trial(name,p,b,seed=20261211+i);rows.extend(result)
        for r in result: print(name,r['method'],r['final_exact'],r['continuous_exact'],r['coherent_wrong'],flush=True)
    with open(OUT/'rtm_recursive_capacity_results.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
