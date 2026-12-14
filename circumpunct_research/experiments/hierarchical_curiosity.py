"""Ternary diagnostic hierarchy. Synthetic fault localization with noisy boundary reports.
Run: python hierarchical_curiosity.py (requires numpy). Writes trial-level CSV.
One oracle report is one binary measurement; maintaining the oracle's summaries is separate.
"""
import numpy as np, csv
from pathlib import Path
from collections import defaultdict
from math import comb

SEED=20261213
TRIALS=256

def hierarchy(flags):
    levels=[np.array(flags,dtype=int,copy=True)]
    while len(levels[-1])>1:
        levels.append(levels[-1].reshape(-1,3).sum(axis=1))
    return levels

def diagnose(levels,kind,p,reps,rng):
    depth=len(levels)-1
    found=[]; tests=0
    def probe(level,index):
        nonlocal tests
        tests+=1
        v=int(levels[level][index]); bit=(v%2 if kind=='parity' else v>0)
        return bool(bit) ^ bool(rng.binomial(reps,p)>reps//2)
    if kind=='flat':
        tests=len(levels[0]); found=np.flatnonzero((levels[0]>0)^ (rng.binomial(reps,p,size=tests)>reps//2)).tolist()
    else:
        def visit(l,i):
            if not probe(l,i): return
            if l==0: found.append(i); return
            for j in range(3): visit(l-1,3*i+j)
        visit(depth,0)
    return found,tests

def correction(old,new,found):
    # Cached additive predictions for every node, initially based on old model.
    cache=hierarchy(old); target=hierarchy(new)
    dirty=set(found); updates=0
    for i in dirty: cache[0][i]^=1
    for level in range(1,len(cache)):
        dirty={i//3 for i in dirty}
        for i in dirty: cache[level][i]=cache[level-1][3*i:3*i+3].sum()
        updates+=len(dirty)
    return updates, sum(int(np.count_nonzero(a!=b)) for a,b in zip(cache,target))

def main():
    rng=np.random.default_rng(SEED); rows=[]
    for n in (27,81,243,729):
        for k in (0,1,2,3,9,27):
            for p,reps in ((0.,1),(.05,7)):
                for trial in range(TRIALS):
                    old=rng.integers(0,2,n); new=old.copy(); changed=rng.choice(n,k,replace=False); new[changed]^=1
                    levels=hierarchy(old!=new); truth=set(changed.tolist())
                    for kind in ('flat','parity','or'):
                        found,tests=diagnose(levels,kind,p,reps,rng)
                        f=set(found); updates,residual=correction(old,new,found)
                        rows.append(dict(n=n,k=k,noise=p,reps=reps,trial=trial,kind=kind,tests=tests,observations=tests*reps,exact=int(f==truth),missed=len(truth-f),false_alarms=len(f-truth),ancestor_updates=updates,residual_cache_errors=residual))
    out=Path(__file__).with_suffix('.csv')
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print('trials',len(rows))
    for k in (0,1,2,3,9,27):
        for p in (0.,.05):
            print('729',k,p,[(kind, round(np.mean([r['tests'] for r in rows if r['n']==729 and r['k']==k and r['noise']==p and r['kind']==kind]),2),sum(r['exact'] for r in rows if r['n']==729 and r['k']==k and r['noise']==p and r['kind']==kind),round(np.mean([r['ancestor_updates'] for r in rows if r['n']==729 and r['k']==k and r['noise']==p and r['kind']==kind]),2)) for kind in ('flat','parity','or')])
    print('noiseless OR exact',sum(r['exact'] for r in rows if r['kind']=='or' and r['noise']==0),sum(r['kind']=='or' and r['noise']==0 for r in rows))
if __name__=='__main__': main()
