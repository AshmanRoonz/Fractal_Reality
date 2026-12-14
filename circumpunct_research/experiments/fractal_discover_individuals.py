import numpy as np, networkx as nx, pandas as pd
from sklearn.metrics import adjusted_rand_score
from pathlib import Path
OUT=Path(__file__).resolve().parent

def initial(kind,seed):
    rng=np.random.default_rng(seed); n=64
    if kind=='random':
        return nx.to_numpy_array(nx.random_regular_graph(4,n,seed=seed)), None,None
    if kind=='ring':
        return nx.to_numpy_array(nx.cycle_graph(n)),None,None
    W=np.zeros((n,n))
    def edge(i,j,w): W[i,j]+=w; W[j,i]+=w
    for a in range(16):
        for i in range(4*a,4*a+4):
            for j in range(i+1,4*a+4): edge(i,j,rng.uniform(.8,1.2))
    for a in range(16):
        for b in range(a+1,16):
            if a//4==b//4:
                for _ in range(3): edge(4*a+rng.integers(4),4*b+rng.integers(4),.15)
    for a in range(4):
        b=(a+1)%4
        for _ in range(4): edge(16*a+rng.integers(16),16*b+rng.integers(16),.05)
    perm=rng.permutation(n)
    return W[np.ix_(perm,perm)],perm//4,perm//16

def projection(groups,n):
    P=np.zeros((len(groups),n)); lab=np.empty(n,int)
    for i,g in enumerate(groups): P[i,g]=1/np.sqrt(len(g)); lab[g]=i
    return P,lab

def metrics(W,groups,x,v):
    P,lab=projection(groups,len(W)); H=np.eye(len(W))+np.diag(W.sum(1))-W
    C=P@H@P.T
    err=np.linalg.norm(P@H-C@P)/max(np.linalg.norm(P@(H-np.eye(len(W)))),1e-15)
    def trajectory(A,x,v):
        e,U=np.linalg.eigh(A); f=np.sqrt(e); t=np.linspace(0,20,201)
        return U@((U.T@x)[:,None]*np.cos(f[:,None]*t)+(U.T@v/f)[:,None]*np.sin(f[:,None]*t))
    q=P@trajectory(H,x,v); pred=trajectory(C,P@x,P@v)
    return err,np.linalg.norm(q-pred)/np.linalg.norm(q),lab

def sparse_interface(W,groups):
    V=W.copy()
    for i,g in enumerate(groups):
        for h in groups[i+1:]:
            total=W[np.ix_(g,h)].sum()
            if total<=1e-12: continue
            # Intersect equal-length intervals to create uniform row/column marginals.
            a,b=len(g),len(h)
            left=np.maximum(np.arange(a)[:,None]/a,np.arange(b)[None,:]/b)
            right=np.minimum((np.arange(a)[:,None]+1)/a,(np.arange(b)[None,:]+1)/b)
            M=total*np.maximum(0,right-left)
            V[np.ix_(g,h)]=M; V[np.ix_(h,g)]=M.T
    return V

def run(kind,seed,rule):
    W0,truth1,truth2=initial(kind,seed); W=W0.copy(); n=len(W); rng=np.random.default_rng(seed+10000)
    x,v=rng.normal(size=(2,n)); groups=[[i] for i in range(n)]; cost=0; rows=[]
    for stage,cap,target in [(1,4,16),(2,16,4)]:
        while len(groups)>target:
            P,_=projection(groups,n); S=np.array([len(g) for g in groups]); A=(P@W@P.T)*np.sqrt(S[:,None]*S[None,:]); np.fill_diagonal(A,0)
            cand=[]
            for i,j in zip(*np.where(np.triu(A>1e-12,1))):
                if S[i]+S[j]>cap: continue
                keep=np.ones(len(S),bool);keep[[i,j]]=False
                delta=(S[i]/(S[i]+S[j]))*(A[i,keep]+A[j,keep])-A[i,keep]
                move=np.abs(delta).sum(); total=A[i,keep].sum()+A[j,keep].sum()+A[i,j]
                cand.append((move/max(total,1e-15),rng.random(),i,j,move))
            if not cand: break
            if rule=='random': chosen=min(cand,key=lambda c:c[1])
            else: chosen=min(cand)
            score,_,i,j,move=chosen
            if rule=='threshold' and score>.20: break
            g,h=groups[i],groups[j]; merged=g+h
            for k,c in enumerate(groups):
                if k in (i,j): continue
                w=(A[i,k]+A[j,k])/(len(merged)*len(c))
                W[np.ix_(merged,c)]=w;W[np.ix_(c,merged)]=w
            cost+=move
            groups=[c for k,c in enumerate(groups) if k not in (i,j)]+[merged]
        e,t,lab=metrics(W,groups,x,v);e0,t0,_=metrics(W0,groups,x,v)
        if stage==1: fine=[g.copy() for g in groups]
        sparse=sparse_interface(W,fine)
        se,st,_=metrics(sparse,groups,x,v); sfe,sft,_=metrics(sparse,fine,x,v)
        truth=truth1 if stage==1 else truth2
        rows.append(dict(kind=kind,seed=seed,rule=rule,stage=stage,groups=len(groups),max_size=max(map(len,groups)),closure=e,trajectory=t,original_closure=e0,original_trajectory=t0,ari=adjusted_rand_score(truth,lab) if truth is not None else np.nan, moved_fraction=cost/(W0.sum()/2),final_drift=np.abs(W-W0).sum()/2/W0.sum(),edges=int(np.count_nonzero(np.triu(W>1e-12,1))),initial_edges=int(np.count_nonzero(np.triu(W0>1e-12,1))),max_strength=W.sum(1).max(),initial_max_strength=W0.sum(1).max(),weight_error=abs(W.sum()-W0.sum()),sparse_edges=int(np.count_nonzero(np.triu(sparse>1e-12,1))),sparse_closure=se,sparse_trajectory=st,sparse_fine_closure=sfe,sparse_fine_trajectory=sft,sparse_weight_error=abs(sparse.sum()-W0.sum())))
    return rows

if __name__=='__main__':
    rows=[]
    for kind in ['random','ring','nested']:
        for seed in range(12):
            for rule in ['greedy','random','threshold']: rows.extend(run(kind,seed,rule))
    df=pd.DataFrame(rows);df.to_csv(OUT/'fractal_discover_individuals.csv',index=False)
    print(df.groupby(['kind','rule','stage'])[['groups','closure','trajectory','original_trajectory','ari','moved_fraction','edges','initial_edges','max_strength','initial_max_strength']].mean().to_string())
    print('max closure',df.closure.max(),'max traj',df.trajectory.max(),'max weight error',df.weight_error.max())
