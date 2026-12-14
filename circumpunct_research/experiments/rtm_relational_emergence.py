import numpy as np
from itertools import product

# Residues 0,1,2 stand for balanced trits 0,+1,-1.
def encode(data):
    a=np.asarray(data,dtype=int)%3
    for axis in range(a.ndim):
        a=np.concatenate((a,(-a.sum(axis=axis,keepdims=True))%3),axis=axis)
    return a

def decode_one(a):
    a=a.copy(); d=a.ndim
    if d<2: raise ValueError('Need at least two axes to locate a single fault')
    loc=[None]*d; delta=None
    for axis in range(d):
        s=a.sum(axis=axis)%3
        nz=np.argwhere(s!=0)
        if len(nz)==0:
            if delta is not None: return None
            continue
        if len(nz)!=1: return None
        idx=tuple(nz[0]); v=int(s[idx])
        if delta is not None and v!=delta: return None
        delta=v
        for k,val in zip((k for k in range(d) if k!=axis),idx):
            if loc[k] is not None and loc[k]!=int(val): return None
            loc[k]=int(val)
    if delta is None: return a
    if any(x is None for x in loc): return None
    a[tuple(loc)]=(a[tuple(loc)]-delta)%3
    return a if all(not np.any(a.sum(axis=k)%3) for k in range(d)) else None

# Pure relational information: all configurations at 3 and 9 parts.
for n in (3,9):
    counts=np.zeros((3**(n-1),3),int)
    for prefix in product(range(3),repeat=n-1):
        k=sum(v*3**i for i,v in enumerate(prefix))
        for last in range(3): counts[k,(sum(prefix)+last)%3]+=1
    assert np.all(counts==1)
    print(f'parity n={n}: {3**n} states, any n-1 inputs leave exactly uniform target; all determine target')

rng=np.random.default_rng(20261211)
for d in (2,3,4):
    datas=(np.array(x).reshape((2,)*d) for x in product(range(3),repeat=2**d)) if d==2 else (rng.integers(0,3,(2,)*d) for _ in range(32))
    successes=total=0
    for data in datas:
        a=encode(data)
        assert all(not np.any(a.sum(axis=k)%3) for k in range(d))
        for idx in np.ndindex(a.shape):
            for e in (1,2):
                b=a.copy(); b[idx]=(b[idx]+e)%3
                r=decode_one(b); successes+=r is not None and np.array_equal(a,r); total+=1
    print(f'd={d}: {successes}/{total} corrected, n={3**d}, payload={2**d}')

# Persistent memory, single fault per cycle, same disturbance for both models.
a=encode(rng.integers(0,3,(2,2))); u=a.copy(); v=a.copy()
for t in range(10000):
    idx=tuple(rng.integers(0,3,2)); e=int(rng.integers(1,3))
    for b in (u,v): b[idx]=(b[idx]+e)%3
    v=decode_one(v)
    assert np.array_equal(v,a)
print('10,000 sequential single faults: corrected memory exact at every cycle; uncoupled final wrong cells:',np.count_nonzero(u!=a))
