import numpy as np
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score

N=48; dt=.05; T=240

def simulate(seed, condition='bands', K=1.5, adaptive=True):
    rng=np.random.default_rng(seed)
    fine=np.repeat(np.arange(6),8); broad=fine//3
    if condition=='bands':
        w=np.repeat(np.array([-1.5,-1.12,-.74,.74,1.12,1.5]),8)+rng.normal(0,.035,N)
    elif condition=='uniform':
        w=np.linspace(-1.54,1.54,N)+rng.normal(0,.012,N)
    elif condition=='identical': w=rng.normal(0,.035,N)
    p=rng.permutation(N); w=w[p]; fine=fine[p]; broad=broad[p]
    th=rng.uniform(-np.pi,np.pi,N); A=np.full((N,N),.35); np.fill_diagonal(A,0)
    C=np.zeros((N,N),complex); Cshort=[]; phases=[]
    for t in range(round(T/dt)):
        delta=th[None,:]-th[:,None]
        if adaptive:
            A+=dt/4*(.05+.95*np.maximum(0,np.cos(delta))**2-A)
            np.fill_diagonal(A,0)
        th+=dt*(w+K*np.sum(A*np.sin(delta),axis=1)/N)
        if t>=round(160/dt) and t%4==0:
            C+=np.exp(1j*delta); phases.append(th.copy())
    C=np.abs(C/len(phases)); np.fill_diagonal(C,1)
    L=linkage(squareform(np.maximum(0,1-C),checks=False),method='average')
    # evaluate unsupervised cutoff groups, not force cluster number
    groups=[fcluster(L,t=1-thr,criterion='distance') for thr in [.95,.8,.6,.4,.2]]
    return w,fine,broad,C,A,groups,np.array(phases)

def report(r):
    w,f,b,C,A,groups,ph=r
    s=np.triu(np.ones_like(C,bool),1)
    masks=[(f[:,None]==f)&s, (b[:,None]==b)&(f[:,None]!=f)&s,(b[:,None]!=b)&s]
    print('coh', [round(C[m].mean(),3) for m in masks], 'clusters',[(len(np.unique(g)),round(adjusted_rand_score(f,g),2),round(adjusted_rand_score(b,g),2)) for g in groups])
if __name__=='__main__':
    for k in [.5,1.5,3,5,8,12]:
        print('K',k);report(simulate(1,K=k))
