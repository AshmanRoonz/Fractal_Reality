"""Finite balls of a rootless oriented binary hierarchy; radius is graph distance.
All vertices have one parent and two children in the infinite graph. Equal
edge weights make radial reduction exact for radial forcing/boundary data.
"""
import csv
from pathlib import Path
import numpy as np
from scipy.linalg import solve_banded
from scipy.sparse import diags, coo_matrix
from scipy.sparse.linalg import spsolve

def radial(R,k,boundary=0,source='none'):
    # unknowns at distance 0,...,R-1; shell R is pinned
    A=np.zeros((3,R)); A[1]=3+k; A[0,1:]=-2; A[0,1]=-3; A[2,:-1]=-1
    f=np.zeros(R)
    if source=='local': f[0]=1
    if source=='uniform': f[:]=1
    f[-1]+=2*boundary
    return solve_banded((1,1),A,f)

def full_check(R,k,seed=42):
    # Explicit 3-regular tree ball, represented by an arbitrary focal vertex.
    # The parent orientation is immaterial for symmetric edge exchange.
    n=1; shell=[0]; edges=[]
    for r in range(R):
        new=[]
        for u in shell:
            for _ in range(3 if r==0 else 2):
                edges.append((u,n));new.append(n);n+=1
        shell=new
    m=shell[0]; i=[]; j=[]
    for u,v in edges:
        if v<m: i.extend([u,v]);j.extend([v,u])
    A=diags(np.full(m,3+k))-coo_matrix((np.ones(len(i)),(i,j)),shape=(m,m)).tocsr()
    rng=np.random.default_rng(seed); forcing=rng.uniform(-1,1,m)
    x=spsolve(A,forcing)
    f=np.zeros(m);f[0]=1
    radial_error=abs(spsolve(A,f)[0]-radial(R,k,source='local')[0])
    return n,float(abs(x).max()),float(radial_error)

def main():
    out=Path(__file__).with_name('fractal_bidirectional_recursion_results.csv')
    with out.open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['radius','nodes_in_ball','correction','boundary_response','local_bias_response','uniform_bias_response'])
        for R in (2,4,8,12,20,40):
            for k in (0,.1,.5,1):
                vals=[radial(R,k,1)[0],radial(R,k,source='local')[0],radial(R,k,source='uniform')[0]]
                w.writerow([R,3*2**R-2,k,*vals]);print(R,k,*[round(v,6) for v in vals])
    for k in (0,.1,.5,1): print('explicit R=10',k,full_check(10,k))
if __name__=='__main__': main()
