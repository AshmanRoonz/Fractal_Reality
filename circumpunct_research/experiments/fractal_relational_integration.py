"""Exact finite open Ising chains, recursive boundary kernels, and loop closure.
All parameters dimensionless; no simulation of consciousness.
"""
import numpy as np
import csv
from pathlib import Path
from itertools import product

OUT=Path(__file__).parent

def kernel(k):
    s=np.array([1.,-1.]); return np.exp(k*np.outer(s,s))/(2*np.cosh(k))

def chain_response(n,k):
    r=np.arange(1,n); t=np.tanh(k)
    return 1+2*np.sum((1-r/n)*t**r)

def brute(n,k):
    s=np.array(list(product([-1,1],repeat=n)),dtype=float)
    w=np.exp(k*np.sum(s[:,:-1]*s[:,1:],axis=1)); w/=w.sum()
    return np.sum(w*s.sum(axis=1)**2)/n

rows=[]
for n in [4,8,16,64,256,1024]:
    for k in [-.8,0,.8]:
        chi=chain_response(n,k)
        if n<=16: assert abs(chi-brute(n,k))<1e-11
        rows.append(dict(test='response',size=n,K=k,value=chi,comparison=np.exp(2*k)))
for k in [.8,1.5,-.8]:
    p=kernel(k)
    for d in range(11):
        m=2**d; t=np.tanh(k)**m
        actual=p[0,0]-p[0,1]
        assert abs(actual-t)<1e-12
        rows.append(dict(test='block_correlation',size=m,K=k,value=t,comparison=actual))
        p=p@p
# cycle of four bonds: same abs strengths, varying loop sign
for signs in [[1,1,1,1],[1,1,1,-1]]:
    k=.8; ks=k*np.array(signs); s=np.array(list(product([-1,1],repeat=4)))
    w=np.exp(np.sum(ks*s*np.roll(s,-1,axis=1),axis=1))
    z=w.sum(); z_norm=z/np.prod(2*np.cosh(ks))
    assert abs(z_norm-(1+np.prod(np.tanh(ks))))<1e-12
    sat=np.sum(s*np.roll(s,-1,axis=1)*signs,axis=1)
    rows.append(dict(test='loop_partition',size=4,K=k,value=z_norm,comparison=int(np.max(sat))))
with open(OUT/'fractal_relational_integration_results.csv','w',newline='') as f:
    wr=csv.DictWriter(f,fieldnames=rows[0].keys()); wr.writeheader(); wr.writerows(rows)
for row in rows:
    if (row['test']=='response' and row['size'] in [8,64,1024]) or (row['test']=='block_correlation' and row['size']<=16 and row['K']>0) or row['test']=='loop_partition': print(row)
