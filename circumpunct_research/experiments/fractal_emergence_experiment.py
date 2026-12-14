import numpy as np
import networkx as nx
from sklearn.metrics import adjusted_rand_score
from scipy.special import softmax
import json

def run(seed,beta,floor,n=64,T=500):
    rng=np.random.default_rng(seed)
    X=rng.normal(0,.7,(n,n)); X=(X+X.T)/2; np.fill_diagonal(X,-np.inf)
    for t in range(T+1):
        W=np.exp(X-np.max(X))+floor; np.fill_diagonal(W,0)
        P=W/W.sum(1)[:,None]
        S=P@P.T; d=np.sqrt(S.diagonal()); S=S/d[:,None]/d[None,:]
        if t in (0,T//2,T):
            G=nx.from_numpy_array(W); groups=nx.community.louvain_communities(G,seed=0)
            lab=np.zeros(n,int)
            for i,g in enumerate(groups): lab[list(g)]=i
            mod=nx.community.modularity(G,groups)
            if t==0: initmod=mod
            if t==T//2: l0=lab.copy()
            if t==T: break
        noise=rng.normal(0,.12,(n,n)); noise=(noise+noise.T)/2
        X=.9*X+.1*(beta*S+noise); np.fill_diagonal(X,-np.inf)
    def measures(labels):
        M=np.eye(len(np.unique(labels)))[labels]; A=M.T@W@M
        Q=A/A.sum(1)[:,None]
        error=np.max(np.abs(P@M-M@Q).sum(1)/2)
        return A, np.trace(A)/A.sum(), error
    A,retain,err=measures(lab)
    result=dict(k=len(groups),mod=mod,initmod=initmod,retention=retain,ari=adjusted_rand_score(l0,lab),closure=err)
    if len(groups)>1:
        # Preserve group sizes, randomize which nodes belong to which group.
        result['random_closure']=float(np.mean([measures(rng.permutation(lab))[2] for _ in range(20)]))
        result['random_retention']=float(np.mean([measures(rng.permutation(lab))[1] for _ in range(20)]))
        off=A.copy(); np.fill_diagonal(off,0)
        H=nx.from_numpy_array(off); h=nx.community.louvain_communities(H,seed=0)
        result.update(k2=len(h),mod2=nx.community.modularity(H,h),sizes=np.bincount(lab).tolist())
        # Relative inter-group interaction strength after removing size effect.
        sizes=np.bincount(lab); density=off/(sizes[:,None]*sizes[None,:]); v=density[np.triu_indices(len(sizes),1)]
        result['cross_density_cv']=float(v.std()/v.mean())
    return result

if __name__=='__main__':
    results={}
    for label,b,f in [('control',0,.02),('strong_no_floor',30,0),('strong_floor_02',30,.02),('strong_floor_05',30,.05)]:
        rows=[run(s,b,f) for s in range(100,124)]; results[label]=rows
        valid=[r for r in rows if r['k']>1 and r['mod']>.2]
        print(label,'valid',len(valid),'of',len(rows),'mean initial mod',np.mean([r['initmod'] for r in rows]))
        if valid:
            for key in ['k','mod','retention','ari','closure','random_closure','random_retention','k2','mod2','cross_density_cv']:
                print(key, np.mean([r[key] for r in valid]), 'range',min(r[key] for r in valid),max(r[key] for r in valid))
            print('stable ARI>=.9',sum(r['ari']>=.9 for r in valid),'second',sum(r['k2']>1 and r['mod2']>.1 for r in valid))
    with open('fractal_emergence_results.json','w') as f: json.dump(results,f,indent=2)
