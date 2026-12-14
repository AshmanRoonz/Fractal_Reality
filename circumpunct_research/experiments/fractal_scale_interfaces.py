"""Coordinate-free series/parallel recursion; exact laws checked by sparse solves.
N is bond count (total stationary random-walk mass is 2N), not vertex count.
"""
import csv
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve
OUT=Path(__file__).parent

def build(p,s,n):
    edges=[(0,1)]; vertices=2
    for _ in range(n):
        new=[]
        for a,b in edges:
            for _ in range(p):
                path=[a]+list(range(vertices,vertices+s-1))+[b]
                vertices+=s-1
                new.extend(zip(path[:-1],path[1:]))
        edges=new
    return vertices,np.array(edges,dtype=int)

def measure(p,s,n):
    v,edges=build(p,s,n); m=len(edges); a,b=edges.T
    A=coo_matrix((np.ones(2*m),(np.r_[a,b],np.r_[b,a])),shape=(v,v)).tocsr()
    deg=np.asarray(A.sum(axis=1)).ravel(); L=diags(deg)-A
    # Fix terminal 1 to zero, inject unit current at terminal 0.
    keep=np.arange(v)!=1; rhs=np.zeros(v);rhs[0]=1
    r=spsolve(L[keep][:,keep],rhs[keep])[0]
    # Solve the hitting-time equations independently in each direction.
    hit=[]
    for source,target in [(0,1),(1,0)]:
        mask=np.arange(v)!=target
        h=spsolve(L[mask][:,mask],deg[mask]);hit.append(h[np.flatnonzero(np.arange(v)[mask]==source)[0]])
    commute=sum(hit); exact_r=(s/p)**n; exact_t=2*s**(2*n)
    return [p,s,n,v,m,p**n,s**n,r,exact_r,commute,exact_t,abs(r/exact_r-1),abs(commute/exact_t-1),np.log(s*s)/np.log(p*s),np.log(p*s)/np.log(s)]

if __name__=='__main__':
    rows=[measure(p,s,n) for p,s in [(1,8),(2,4),(4,2)] for n in range(1,5)]
    header=['parallel_p','series_s','depth','vertices','bonds_N','terminal_cut','terminal_distance','resistance_numeric','resistance_exact','commute_numeric','commute_exact','resistance_relative_error','commute_relative_error','rate_exponent_alpha','mass_distance_exponent']
    with open(OUT/'fractal_scale_interfaces.csv','w',newline='') as f:
        w=csv.writer(f);w.writerow(header);w.writerows(rows)
    for r in rows: print(r)
