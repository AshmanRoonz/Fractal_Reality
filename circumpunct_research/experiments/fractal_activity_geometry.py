"""Activity-driven degree-preserving rewiring. No embedded positions in update rule.
Run: OPENBLAS_NUM_THREADS=1 python fractal_activity_geometry.py
"""
import numpy as np, networkx as nx, pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path, connected_components
from scipy.linalg import eigvalsh
from numba import njit
from pathlib import Path
OUT=Path(__file__).resolve().parent
@njit
def contains(a,i,j):
    for k in range(a.shape[1]):
        if a[i,k]==j:return True
    return False
@njit
def replace(a,i,j,k):
    for l in range(a.shape[1]):
        if a[i,l]==j:
            a[i,l]=k; return
@njit
def corr2(u,i,j):
    dot=0.; si=0.; sj=0.
    for k in range(u.shape[1]):
        x=u[i,k]; y=u[j,k]; dot+=x*y; si+=x*x; sj+=y*y
    return dot*dot/(si*sj+1e-20)
@njit
def grad(u,i,j):
    s=0.; q=0.
    for k in range(u.shape[1]):
        x=u[i,k]; y=u[j,k]; s+=(x-y)**2; q+=x*x+y*y
    return s/(q+1e-20)
@njit
def red_change(a,u,i,old,new):
    z=0.
    for k in range(a.shape[1]):
        j=a[i,k]
        if j!=old:z+=corr2(u,new,j)-corr2(u,old,j)
    return z/(a.shape[1]-1)
@njit
def evolve(a,seed,alpha,beta,epochs=200,proposals=24,channels=24):
    np.random.seed(seed); n,deg=a.shape
    accepted=0; valid=0; maxerr=0.
    for ep in range(epochs):
        # Each channel is a conserved nonnegative excitation about a uniform background.
        u=np.random.random((n,channels))-.5
        for k in range(channels):
            m=np.mean(u[:,k]);u[:,k]-=m
        for t in range(3):
            v=.5*u
            for i in range(n):
                for j in a[i]:
                    for k in range(channels):v[i,k]+=.5/deg*u[j,k]
            u=v
        for k in range(channels): maxerr=max(maxerr,abs(np.sum(u[:,k])))
        for _ in range(proposals):
            i=np.random.randint(n); j=a[i,np.random.randint(deg)]; k=a[j,np.random.randint(deg)]; l=a[k,np.random.randint(deg)]
            if i==k or i==l or j==l or contains(a,i,k) or contains(a,j,l):continue
            valid+=1
            # Remove i-j and k-l, add i-k and j-l, retain middle edge j-k.
            dg=(grad(u,i,k)+grad(u,j,l)-grad(u,i,j)-grad(u,k,l))/2
            dr=(red_change(a,u,i,j,k)+red_change(a,u,j,i,l)+red_change(a,u,k,l,i)+red_change(a,u,l,k,j))/4
            score=alpha*dg-beta*dr
            if score>=0 or np.random.random()<np.exp(8*score):
                replace(a,i,j,k);replace(a,j,i,l);replace(a,k,l,i);replace(a,l,k,j);accepted+=1
    return a,accepted,valid,maxerr

def metrics(a):
    n,d=a.shape; A=csr_matrix((np.ones(n*d),(np.repeat(np.arange(n),d),a.ravel())),shape=(n,n))
    assert (A-A.T).nnz==0 and np.all(A.diagonal()==0) and np.all(np.asarray(A.sum(1)).ravel()==d)
    comp=connected_components(A,directed=False,return_labels=False)
    dist=shortest_path(A,directed=False,unweighted=True)
    finite=np.isfinite(dist)&(dist>0)
    B=(A@A).toarray(); tri=np.sum(B*A.toarray())/6
    sq=np.sum(np.triu(B*(B-1)/2,1))/2
    eig=eigvalsh(np.eye(n)-A.toarray()/d)
    # Average variance retention for mean-zero isotropic initial excitation after 3 lazy diffusion steps.
    retention=np.mean((1-eig[1:]/2)**6)
    return dict(components=comp,mean_distance=dist[finite].mean(),ball3_fraction=np.mean((dist<=3).sum(1)-1)/(n-1),triangles_per_node=tri/n,squares_per_node=sq/n,gap=eig[1],variance_retention=retention)

def initial(side,start,seed):
    n=side**3
    if start=='random':g=nx.random_regular_graph(6,n,seed=seed)
    else:g=nx.convert_node_labels_to_integers(nx.grid_graph(dim=[side]*3,periodic=True))
    return np.array([sorted(g.neighbors(i)) for i in range(n)],dtype=np.int64)

def main():
    rows=[]
    rules={'neutral':(0,0),'transport':(1,0),'transport_novelty':(1,1),'novelty':(0,1),'coherence':(-1,0)}
    for side in [6,8]:
        for start in ['random','cubic']:
            for rep in range(4):
                seed=10000+side*100+rep; a=initial(side,start,seed)
                rows.append(dict(n=len(a),start=start,rep=rep,rule='initial',accepted=0,valid=0,proposals=0,mass_error=0,**metrics(a)))
                for rule,(alpha,beta) in rules.items():
                    b,acc,val,err=evolve(a.copy(),seed+123,alpha,beta)
                    rows.append(dict(n=len(a),start=start,rep=rep,rule=rule,accepted=acc,valid=val,proposals=4800,mass_error=err,**metrics(b)))
            print(side,start,flush=True)
    df=pd.DataFrame(rows);df.to_csv(OUT/'fractal_activity_geometry.csv',index=False)
    print(df[df.n==512].groupby(['start','rule'])[['accepted','components','mean_distance','ball3_fraction','triangles_per_node','squares_per_node','gap','variance_retention']].mean().round(4).to_string());print('max mass error',df.mass_error.max())
if __name__=='__main__':main()
