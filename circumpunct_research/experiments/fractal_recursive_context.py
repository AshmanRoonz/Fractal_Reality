"""Two-stage exploratory context-retention experiment, with held-out seeds.
Requires numpy, networkx, scikit-learn. Run with OPENBLAS_NUM_THREADS=1.
No planted communities. Explicit coarse-graining is part of the algorithm.
"""
import numpy as np
import networkx as nx
from sklearn.metrics import adjusted_rand_score
import json
from pathlib import Path

def evolve(n,seed,r=0.,beta=30.,floor=.02,T=250,X0=None):
    rng=np.random.default_rng(seed)
    if X0 is None:
        X=rng.normal(0,.7,(n,n)); X=(X+X.T)/2
    else: X=X0.copy()
    np.fill_diagonal(X,-np.inf)
    labs=[]
    for t in range(T+1):
        W=np.exp(X-np.max(X))+floor; np.fill_diagonal(W,0)
        P=W/W.sum(1)[:,None]; U=(1-r)*P+r*np.eye(n)
        if t in [T//2,T]:
            G=nx.from_numpy_array(W); groups=nx.community.louvain_communities(G,seed=0)
            labels=np.zeros(n,int)
            for i,g in enumerate(groups): labels[list(g)]=i
            labs.append(labels); mod=nx.community.modularity(G,groups)
            if t==T: break
        S=U@U.T; d=np.sqrt(S.diagonal()); S=S/d[:,None]/d[None,:]
        noise=rng.normal(0,.12,(n,n)); noise=(noise+noise.T)/2
        X=.9*X+.1*(beta*S+noise); np.fill_diagonal(X,-np.inf)
    return W,labs[-1],float(mod),float(adjusted_rand_score(*labs))

def membership(l): return np.eye(len(np.unique(l)))[l]
def closure(W,l):
    M=membership(l); A=M.T@W@M; Q=A/A.sum(1)[:,None]; P=W/W.sum(1)[:,None]
    return float(np.max(np.abs(P@M-M@Q).sum(1)/2))
def retention(W,l):
    A=membership(l).T@W@membership(l); return float(np.trace(A)/A.sum())
def density(W,l):
    M=membership(l); A=M.T@W@M; s=M.sum(0); D=A/np.outer(s,s); np.fill_diagonal(D,0)
    return D

def lift(W,l,D,newD):
    # Preserve aggregate cross-group mass, and every within-group weight.
    M=membership(l); s=M.sum(0); oldmass=(D*np.outer(s,s)).sum(); newmass=(newD*np.outer(s,s)).sum()
    factor=np.divide(newD*oldmass/newmass,D,out=np.ones_like(D),where=D>0); np.fill_diagonal(factor,1.)
    return W*factor[l[:,None],l[None,:]]

def run(seed):
    W,l,mod,ari=evolve(192,seed)
    k=len(set(l)); ret=retention(W,l); D=density(W,l)
    out={'seed':seed,'k1':k,'mod1':mod,'ari1':ari,'ret1':ret,'conditions':{}}
    if k<2: return out
    X=np.log(np.maximum(D,1e-30))
    for name,r,beta in [('original',0.,30.),('context',.4*ret,30.),('no_reinforcement',.4*ret,0.)]:
        V,h,m,a=evolve(k,seed+1000,r=r,beta=beta,T=400,X0=X)
        k2=len(set(h)); row={'r':r,'k2':k2,'mod2':m,'ari2':a,'qualified':bool(k2>1 and m>=.2 and a>=.9)}
        if k2>1:
            big=h[l]; Wnew=lift(W,l,D,V)
            rng=np.random.default_rng(seed+5000); err=closure(Wnew,big)
            row.update(ret2_before=retention(W,big),ret2_after=retention(Wnew,big),closure2=err,
                       random_closure2=float(np.mean([closure(Wnew,rng.permutation(big)) for _ in range(20)])),
                       ret1_after=retention(Wnew,l),closure1_after=closure(Wnew,l))
            # Test a third level under the same stage rule, not counted if fewer than 2 inputs.
            D3=density(Wnew,big); r3=.4*retention(Wnew,big) if name!='original' else 0.
            _,h3,m3,a3=evolve(k2,seed+2000,r=r3,beta=beta,T=400,X0=np.log(np.maximum(D3,1e-30)))
            row.update(k3=len(set(h3)),mod3=m3,ari3=a3,qualified3=bool(len(set(h3))>1 and m3>=.2 and a3>=.9))
        out['conditions'][name]=row
    return out

if __name__=='__main__':
    rows=[run(s) for s in range(200,224)]
    Path(__file__).with_name('fractal_recursive_context_results.json').write_text(json.dumps(rows,indent=2))
    print('first',len(rows), 'k range',min(r['k1'] for r in rows),max(r['k1'] for r in rows),'stable',sum(r['ari1']>=.9 for r in rows),'mod',np.mean([r['mod1'] for r in rows]),'ret',np.mean([r['ret1'] for r in rows]))
    for name in ['original','context','no_reinforcement']:
        rs=[r['conditions'][name] for r in rows if name in r['conditions']]; good=[r for r in rs if r['qualified']]; print(name,len(good),len(rs),'mod',np.mean([r['mod2'] for r in rs]),'third',sum(r.get('qualified3',False) for r in good))
        if good:
            for k in ['k2','ari2','ret2_before','ret2_after','closure2','random_closure2','ret1_after','closure1_after']:
                print(k,np.mean([r[k] for r in good]))
    print('example',next(r for r in rows if r['conditions']['context']['qualified']))
