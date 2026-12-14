"""Ungrouped energy-accounted harmonic oscillators with adaptive links.
Requires numpy, scipy, networkx, numba, scikit-learn. All units dimensionless.
"""
import numpy as np, networkx as nx, csv
from numba import njit
from scipy.linalg import eigh
from sklearn.metrics import adjusted_rand_score
from pathlib import Path
@njit
def force(x,e,k):
    f=-x.copy()
    for i,j in e:
        a=k*(x[j]-x[i]); f[i]+=a; f[j]-=a
    return f
@njit
def evolve(x,v,e,k,dt,steps,stride):
    obs=np.empty((steps//stride,len(x))); f=force(x,e,k)
    for t in range(steps):
        v+=dt*.5*f; x+=dt*v; f=force(x,e,k); v+=dt*.5*f
        if (t+1)%stride==0: obs[t//stride]=x
    return obs
@njit
def swaps(x,v,A,z,k,beta,draws):
    n=len(x); accepted=0; blocked=0; err=0.
    for a,rb,rc,rd,u in draws:
        a=int(a); ns=np.where(A[a])[0]; b=ns[int(rb*len(ns))]
        ns=np.where(A[b])[0]; c=ns[int(rc*len(ns))]
        ns=np.where(A[c])[0]; d=ns[int(rd*len(ns))]
        if a==c or a==d or b==d or A[a,c] or A[b,d]:continue
        delta=z[a,b]+z[c,d]-z[a,c]-z[b,d]
        if u>np.exp(min(0.,-beta*delta)):continue
        ids=np.array([a,b,c,d]); X=x[ids]; V=v[ids]; avg=V.mean(); rel=V-avg; K=.5*np.sum(rel**2)
        U=.5*k*((X[0]-X[2])**2+(X[1]-X[3])**2-(X[0]-X[1])**2-(X[2]-X[3])**2)
        if K<=1e-14 or K-U<0:blocked+=1;continue
        nv=avg+rel*np.sqrt((K-U)/K); err=max(err,abs(.5*np.sum(nv**2-V**2)+U));v[ids]=nv
        A[a,b]=A[b,a]=A[c,d]=A[d,c]=False;A[a,c]=A[c,a]=A[b,d]=A[d,b]=True;accepted+=1
    return accepted,blocked,err

def edges(A):return np.argwhere(np.triu(A,1)).astype(np.int64)
def energy(x,v,e,k):return .5*(x@x+v@v+k*np.sum((x[e[:,0]]-x[e[:,1]])**2))
def partition(A,seed):
    G=nx.from_numpy_array(A); cs=nx.community.louvain_communities(G,seed=seed); lab=np.empty(len(A),int)
    for j,c in enumerate(cs):lab[list(c)]=j
    return lab,nx.community.modularity(G,cs)
def Pmat(lab):
    P=np.eye(lab.max()+1)[lab].T;return P/np.sqrt(P.sum(axis=1,keepdims=True))
def assess(A,lab,k):
    # Test actual harmonic aggregate evolution for block-uniform initial displacements,
    # zero initial velocities. Relative Frobenius error, averaged over times.
    n=len(A); L=np.diag(A.sum(axis=1))-A; H=np.eye(n)+k*L; P=Pmat(lab); C=P@H@P.T
    l,U=eigh(H); c,V=eigh(C); UP=P@U; times=np.arange(0.,20.1,.5)
    errs=[]; leak=[]
    for t in times:
        Y=(UP*np.cos(np.sqrt(l)*t))@UP.T; Z=(V*np.cos(np.sqrt(c)*t))@V.T
        errs.append(np.linalg.norm(Y-Z)**2);leak.append(np.linalg.norm(Y)**2)
    err=np.sqrt(sum(errs)/sum(leak)); residual=np.linalg.norm(H@P.T-P.T@C)/np.linalg.norm(k*L@P.T) if np.linalg.norm(k*L@P.T)>1e-12 else 0.
    return err,residual

def metrics(A,lab,k,seed):
    e=edges(A); n=len(A); rng=np.random.default_rng(seed+1041); cut=np.mean(lab[e[:,0]]!=lab[e[:,1]]); err,res=assess(A,lab,k); shuferr,shufres=assess(A,rng.permutation(lab),k)
    return dict(groups=lab.max()+1,cut_fraction=cut,aggregate_error=err,random_partition_error=shuferr,closure_residual=res,random_closure_residual=shufres,components=nx.number_connected_components(nx.from_numpy_array(A)))
def run(seed,rule,n=96,dt=.04,epochs=48,k=.25,beta=8.,memory=0.):
    rng=np.random.default_rng(seed);G=nx.random_regular_graph(4,n,seed=seed);A=nx.to_numpy_array(G,dtype=bool);x=np.zeros(n);v=rng.normal(size=n);v-=v.mean();v/=np.sqrt(np.mean(v*v));e=edges(A);H0=energy(x,v,e,k);maxerr=0.;swerr=0.;accepted=blocked=0
    initlab,initmod=partition(A,seed); im=metrics(A,initlab,k,seed); midlab=None; accum=None
    for ep in range(epochs):
        stride=round(.2/dt);obs=evolve(x,v,e,k,dt,160*stride,stride); z=np.corrcoef(obs.T);z=np.nan_to_num(z)
        if rule=='shuffled':p=rng.permutation(n);z=z[np.ix_(p,p)]
        accum=z.copy() if accum is None else memory*accum+(1-memory)*z; z=accum
        draws=rng.random((200,5));draws[:,0]*=n
        a,b,c=swaps(x,v,A,z,k,0. if rule=='neutral' else beta,draws);accepted+=a;blocked+=b;swerr=max(swerr,c);e=edges(A);maxerr=max(maxerr,abs(energy(x,v,e,k)-H0)/H0)
        if ep+1==epochs//2:midlab,_=partition(A,seed)
    lab,mod=partition(A,seed); m=metrics(A,lab,k,seed)
    return dict(seed=seed,rule=rule,n=n,dt=dt,epochs=epochs,beta=beta,memory=memory,initial_modularity=initmod,final_modularity=mod,initial_groups=im['groups'],initial_cut=im['cut_fraction'],initial_aggregate_error=im['aggregate_error'],initial_random_error=im['random_partition_error'],mid_final_ARI=adjusted_rand_score(midlab,lab),accepted=accepted,blocked=blocked,max_energy_error=maxerr,max_swap_error=swerr,**m)
if __name__=='__main__':
    rows=[]
    for dt,seeds in [(.04,range(8)),(.02,range(3))]:
        for seed in seeds:
            for rule in ['neutral','shuffled','coherence']:
                rows.append(run(seed,rule,dt=dt))
    out=Path(__file__).with_suffix('.csv')
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    import pandas as pd
    print(pd.DataFrame(rows).groupby(['dt','rule']).mean(numeric_only=True).to_string())
