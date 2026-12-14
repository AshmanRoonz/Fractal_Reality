"""Exact series-parallel reliability and bounded-port conductance tests."""
import csv, math
import numpy as np
from scipy.optimize import brentq
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from pathlib import Path
OUT=Path(__file__).parent

def reliability(r,p,s,n):
    for _ in range(n):
        if r>=1: return 1.
        r=-math.expm1(p*math.log1p(-r**s))
    return r

def graph(p,s,n):
    edges=np.array([[0,1]],dtype=int); nv=2
    for _ in range(n):
        e=len(edges); inner=np.arange(nv,nv+e*p*(s-1)).reshape(e,p,s-1)
        nodes=np.concatenate([np.broadcast_to(edges[:,0,None,None],(e,p,1)),inner,np.broadcast_to(edges[:,1,None,None],(e,p,1))],axis=2)
        edges=np.stack([nodes[:,:,:-1],nodes[:,:,1:]],axis=-1).reshape(-1,2); nv+=e*p*(s-1)
    return edges,nv

def conductance(edges,nv,c):
    a,b=edges.T
    L=coo_matrix((np.r_[c,c,-c,-c],(np.r_[a,b,a,b],np.r_[a,b,b,a])),shape=(nv,nv)).tocsr()
    f=np.zeros(nv-1); f[0]=1 # ground terminal 1; source 0
    mask=np.r_[0,np.arange(2,nv)]
    v=spsolve(L[mask,:][:,mask],f)
    return 1/v[0]
rows=[]
for m,depths in [(8,range(1,5)),(64,range(1,3))]:
    for p in [2**i for i in range(int(math.log2(m)))]:
        s=m//p; pc=1. if p==1 else brentq(lambda r: reliability(r,p,s,1)-r,1e-8,1-1e-8,xtol=1e-14)
        for n in depths:
            edges,nv=graph(p,s,n); deg=np.bincount(edges.ravel(),minlength=nv); a,b=edges.T
            w=1/np.maximum(deg[a],deg[b]); G=conductance(edges,nv,np.ones(len(edges))); Gb=conductance(edges,nv,w)
            rows.append(dict(m=m,p=p,s=s,n=n,N=len(edges),vertices=nv,dimension=math.log(m)/math.log(s),terminal_degree=int(deg[0]),maximum_degree=int(deg.max()),critical_survival=pc,R_05=reliability(.5,p,s,n),R_08=reliability(.8,p,s,n),commute_unit=2*len(edges)/G,conductance_unit=G,conductance_bounded=Gb,port_budget_max=float(np.bincount(edges.ravel(),weights=np.repeat(w,2),minlength=nv).max()),rate_ratio=Gb/G))
with (OUT/'fractal_capacity_selection.csv').open('w',newline='') as f:
    wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
for r in rows:
    if (r['m'],r['n']) in [(8,4),(64,2)]:
        print({k:round(v,7) if isinstance(v,float) else v for k,v in r.items() if k in ['m','p','s','dimension','terminal_degree','critical_survival','R_08','conductance_unit','conductance_bounded','port_budget_max','commute_unit']})
assert max(abs(r['conductance_unit']/(r['p']/r['s'])**r['n']-1) for r in rows)<1e-7
assert max(r['port_budget_max'] for r in rows)<=1+1e-10
# Discrete optimization: minimize unit-bond commute subject to a maximum degree.
selection=[]
for n in range(1,5):
    for cap in [16,64,256,1024]:
        candidates=[]
        for p in [1,2,4,8,16,32]:
            s=64//p; degree=max(p**n,2*p**(n-1));
            if degree<=cap: candidates.append((2*s**(2*n),p,s,degree))
        t,p,s,degree=min(candidates)
        selection.append(dict(depth=n,cap=cap,p=p,s=s,max_degree=degree,dimension=math.log(64)/math.log(s),commute=t))
with (OUT/'fractal_capacity_optima.csv').open('w',newline='') as f:
    wr=csv.DictWriter(f,fieldnames=list(selection[0]));wr.writeheader();wr.writerows(selection)
print([(r['depth'],r['cap'],r['dimension']) for r in selection])
