"""Exact binary directed-network experiment. Python 3.10+, no dependencies."""
import csv, random
from pathlib import Path

def step(x,n,closed=True):
    return ((x<<1)&((1<<n)-1)) | ((x>>(n-1)) if closed else 0)

def adjoint(c,n,closed=True):
    return (c>>1) | (((c&1)<<(n-1)) if closed else 0)

def rank(rows):
    piv={}
    for r in rows:
        while r:
            p=r.bit_length()-1
            if p in piv: r ^= piv[p]
            else: piv[p]=r; break
    return len(piv)

def masks(n,m):
    return [sum(1<<i for i in range(j,n,m)) for j in range(m)]

def observe(x,cs):
    return sum(((x&c).bit_count()%2)<<j for j,c in enumerate(cs))

def observability(n,cs,closed):
    rows=[]
    for _ in range(n):
        rows.extend(cs)
        cs=[adjoint(c,n,closed) for c in cs]
    return rank(rows)

def experiment():
    rng=random.Random(20261213); results=[]; checks=0
    for k in range(1,7):
        n=3**k
        for j in range(k+1):
            m=3**j; cs=masks(n,m)
            # All basis vectors and both inputs prove the linear closure identity.
            for x in [0]+[1<<i for i in range(n)]:
                for u in (0,1):
                    assert observe(step(x,n)^u,cs)==(step(observe(x,cs),m)^u)
                    checks+=1
            r=observability(n,cs,True); assert r==m
            results.append([n,'ring_group_parity',m,r])
        for kind,cs,closed in [('ring_single_port',[1],True),('open_chain_parity',[(1<<n)-1],False)]:
            r=observability(n,cs,closed); assert r==n
            results.append([n,kind,len(cs),r])
        # Full system is controllable from bit zero: its successive impulses visit each bit.
        for closed in (True,False):
            x=1; cols=[]
            for _ in range(n): cols.append(x); x=step(x,n,closed)
            assert rank(cols)==n
    p=Path(__file__).with_name('recursive_io_paths.csv')
    with p.open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['internal_bits','interface','output_bits','minimal_state_bits']);w.writerows(results)
    # Same input and same initial aggregate, yet distinct individual output histories.
    n=9; a=1; b=2
    print('closure checks',checks,'configurations',len(results))
    print('ring parity histories', [observe(1,masks(n,1))]*n)
    print('single-port histories',end=' ')
    for x in (a,b):
        h=[]
        for _ in range(n): h.append(x&1);x=step(x,n)
        print(h,end=' ')
    print('\nLargest ring:',[r for r in results if r[0]==729])
if __name__=='__main__': experiment()
