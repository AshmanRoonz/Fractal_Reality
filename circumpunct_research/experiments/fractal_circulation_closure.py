"""Coordinate-free oriented triangle activity; finite topology is supplied, not evolved."""
from itertools import combinations, product
from pathlib import Path
import csv
import numpy as np
from scipy.sparse import csr_matrix
from scipy.linalg import eigh

OUT=Path(__file__).resolve().parent
# Octahedral graph: choose one vertex from each opposite pair.
base=[tuple(t) for t in product((0,1),(2,3),(4,5))]
def refine(faces):
    mid={}; nxt=max(max(f) for f in faces)+1
    def m(a,b):
        key=tuple(sorted((a,b)))
        if key not in mid: mid[key]=nxt+len(mid)
        return mid[key]
    result=[]
    for a,b,c in faces:
        x,y,z=m(a,b),m(b,c),m(c,a)
        result.extend([(a,x,z),(x,b,y),(z,y,c),(x,y,z)])
    return sorted(tuple(sorted(f)) for f in result)
def incidence(faces,tets=()):
    faces=sorted(set(faces)|{f for t in tets for f in combinations(t,3)})
    edges=sorted({e for f in faces for e in combinations(f,2)})
    ei={e:i for i,e in enumerate(edges)}; fi={f:i for i,f in enumerate(faces)}
    B=np.zeros((len(edges),len(faces))); C=np.zeros((len(faces),len(tets)))
    for j,f in enumerate(faces):
        for k in range(3): B[ei[f[:k]+f[k+1:]],j]=(-1)**k
    for j,t in enumerate(tets):
        for k in range(4): C[fi[t[:k]+t[k+1:]],j]=(-1)**k
    assert np.max(np.abs(B@C),initial=0)==0
    return B,C

def run():
    rng=np.random.default_rng(7142); rows=[]; mu=.10; dt=.04; steps=10000; trials=32
    f=base
    for level in range(3):
        for kind in ('closed','punctured','filled') if level==0 else ('closed','punctured'):
            tets=[tuple(sorted((*t,6))) for t in f] if kind=='filled' else []
            B,C=incidence(f[1:] if kind=='punctured' else f,tets)
            L=B.T@B+C@C.T; ev,U=eigh(L); gap=max(0,ev[0]); zeros=int(sum(ev<1e-9)); H=csr_matrix(L)
            a=rng.normal(0,.05,(len(L),trials))
            for _ in range(steps):
                a+=dt*(mu*a-a**3-H@a)
            rms=np.sqrt(np.mean(a*a,axis=0)); edge=np.linalg.norm(B@a,axis=0); norm=np.linalg.norm(a,axis=0)
            relative=np.divide(edge,norm,out=np.zeros_like(edge),where=norm>1e-9)
            rows.append(dict(level=level,kind=kind,faces=len(L),betti2=zeros,min_eigenvalue=gap,mu=mu,mean_final_rms=np.mean(rms),active_trials=int(sum(rms>.01)),trials=trials,mean_relative_edge_leakage_active=np.mean(relative[rms>.01]) if np.any(rms>.01) else float('nan'),max_eigenvalue=ev[-1]))
        f=refine(f)
    with (OUT/'fractal_circulation_closure_results.csv').open('w',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for r in rows: print(r)
if __name__=='__main__':run()
