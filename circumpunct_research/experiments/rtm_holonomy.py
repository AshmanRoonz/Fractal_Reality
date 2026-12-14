"""RTM holonomy experiments: Z3 flux blocking and SU2 commutators.
Open 27x27 plaquette lattice; seeded independent samples. No physical spacetime dynamics.
"""
import numpy as np
import csv
from pathlib import Path
P=Path(__file__).parent
rng=np.random.default_rng(20261211)
N=27; M=1200
rows=[]
def emit(model,scale,quantity,measured,expected=''):
    rows.append(dict(model=model,scale=scale,quantity=quantity,measured=float(measured),expected=expected))
def link_check(f):
    # horizontal h[y,x], vertical v[y,x]; counterclockwise sum h+v(right)-h(top)-v(left)
    h=np.zeros((N+1,N),dtype=int); v=np.zeros((N,N+1),dtype=int)
    v[:,1:]=np.cumsum(f,axis=1)%3
    g=rng.integers(0,3,(N+1,N+1))
    h=(h+g[:,:-1]-g[:,1:])%3; v=(v+g[:-1,:]-g[1:,:])%3
    assert np.array_equal((h[:-1]+v[:,1:]-h[1:]-v[:,:-1])%3,f%3)
    for k in (1,3,9,27):
        for y in range(0,N,k):
            for x in range(0,N,k):
                loop=(h[y,x:x+k].sum()+v[y:y+k,x+k].sum()-h[y+k,x:x+k].sum()-v[y:y+k,x].sum())%3
                assert loop==f[y:y+k,x:x+k].sum()%3
    return True

def block(f,k,offset=0):
    n=(N-offset)//k*k
    return f[:,offset:offset+n,offset:offset+n].reshape(M,n//k,k,n//k,k).sum(axis=(2,4))%3

def stats(f,model,p=None):
    for k in (1,3,9,27):
        b=block(f,k); nz=(b!=0).mean(); w=np.cos(2*np.pi*b/3).mean()
        pred='' if p is None else (2/3)*(1-(1-1.5*p)**(k*k))
        emit(model,k,'nonzero_flux_fraction',nz,pred)
        emit(model,k,'real_Wilson_mean',w,'' if p is None else (1-1.5*p)**(k*k))
    for k in (3,9):
        b=block(f,k,1); emit(model,k,'offset1_nonzero_fraction',(b!=0).mean())
    assert link_check(f[0]); print(model, 'gauge + boundary checks passed')

for p in (.02,.1,.3,2/3):
    f=rng.choice([-1,0,1],size=(M,N,N),p=[p/2,1-p,p/2]); stats(f,f'iid_p={p:.6f}',p)
# Neutral pairs intentionally placed within elementary 3x3 blocks. Expected micro p=.1.
f=np.zeros((M,N,N),dtype=np.int8)
for m in range(M):
    for y in range(0,N,3):
        for x in range(0,N,3):
            if rng.random()<.45:
                a,b=rng.choice(9,2,replace=False); f[m,y+a//3,x+a%3]=1; f[m,y+b//3,x+b%3]=-1
stats(f,'neutral_pairs_p~0.1')
# SU(2), unitary link matrices and exact commutator formula.
I=np.eye(2,dtype=complex); sx=np.array([[0,1],[1,0]],complex); sy=np.array([[0,-1j],[1j,0]],complex); sz=np.diag([1,-1])
def rot(t,s):return np.cos(t)*I+1j*np.sin(t)*s
def dagger(a):return a.conj().T
for a in (.02,.1,.3):
    for k in (1,3,9,27):
        t=a*k; A=rot(t,sx); B=rot(t,sy); H=A@B@dagger(A)@dagger(B)
        w=np.trace(H).real/2; expected=1-2*np.sin(t)**4
        assert abs(w-expected)<1e-12
        phi=np.arccos(np.clip(w,-1,1))
        emit(f'SU2_a={a}',k,'Wilson_trace_normalized',w,expected)
        emit(f'SU2_a={a}',k,'holonomy_angle_per_area',phi/t**2)
        # Local changes of reference frame at all four sites
        G=[rot(rng.uniform(-np.pi,np.pi),s) for s in (sx,sy,sz,sx)]
        U=[A,B,dagger(A),dagger(B)]
        Hp=I.copy()
        for j in range(4): Hp=Hp@(G[j]@U[j]@dagger(G[(j+1)%4]))
        assert np.max(np.abs(Hp-G[0]@H@dagger(G[0])))<1e-12
        assert abs(np.trace(Hp)-np.trace(H))<1e-12
print('12 SU2 analytic and gauge-covariance checks passed')
with (P/'rtm_holonomy_results.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
for r in rows:
    if r['quantity'] in ('nonzero_flux_fraction','offset1_nonzero_fraction','holonomy_angle_per_area'): print(r)
