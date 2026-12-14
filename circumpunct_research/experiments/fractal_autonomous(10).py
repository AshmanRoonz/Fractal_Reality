import numpy as np
import networkx as nx
from sklearn.metrics import adjusted_rand_score
from pathlib import Path
import json

def sym(x): return (x+x.T)*.5
def cosine(x):
    x=x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-30)
    return x@x.T

def weights(x, floor=.02):
    w=np.exp(x-np.max(x))+floor
    np.fill_diagonal(w,0)
    return w

def norm(w): return w/np.maximum(w.sum(1,keepdims=True),1e-30)
def labels(w, resolution=1.):
    g=nx.from_numpy_array(w)
    cs=nx.community.louvain_communities(g,resolution=resolution,seed=0)
    lab=np.empty(len(w),int)
    for i,c in enumerate(cs):lab[list(c)]=i
    return lab,float(nx.community.modularity(g,cs,resolution=resolution))

def mem(l): return np.eye(len(np.unique(l)))[l]
def analyze(w,f):
    m=mem(f); A=m.T@w@m; s=m.sum(0); density=A/np.outer(s,s); np.fill_diagonal(density,0)
    h,mod=labels(density)
    big=h[f]; k=len(set(f)); k2=len(set(h))
    indep,imod=labels(w,.5)
    inside=(h[:,None]==h[None,:]) & ~np.eye(k,dtype=bool)
    outside=(h[:,None]!=h[None,:])
    ratio=float(density[inside].mean()/max(density[outside].mean(),1e-30)) if inside.any() and outside.any() else 0.
    return dict(k=k,k2=k2,mod2=mod,ratio=ratio,independent_ari=float(adjusted_rand_score(big,indep)),independent_k=len(set(indep)),sizes=np.bincount(f).tolist(),coarse_sizes=np.bincount(h).tolist()),big

def run(seed,n=128,T=400,beta=30,context=30,r=.35,smooth=.7,feedback=.1,mode='coupled',floor=.02,context_floor=.005):
    rng=np.random.default_rng(seed)
    X=sym(rng.normal(0,.7,(n,n))); Y=sym(rng.normal(0,.7,(n,n)))
    np.fill_diagonal(X,-np.inf); np.fill_diagonal(Y,-np.inf)
    hist=[]
    for t in range(T+1):
        W=weights(X,floor); P=norm(W); L=cosine(P)
        gate=np.maximum(.005,(1-np.clip(L,0,1))**2)
        V=weights(Y,context_floor)*gate; Q=norm(V)
        Qs=(1-smooth)*Q+smooth*P@Q@P.T
        U=(1-r)*norm(Qs)+r*P
        S=cosine(U)
        if mode=='single': S=L; feedback=0; context=0
        if mode=='shuffle':
            idx=rng.permutation(n); S=S[idx[:,None],idx[None,:]]
        if t in (T//2,T):
            f,mod1=labels(W)
            C=.7*W/W.sum()+.3*V/V.sum() if mode!='single' else W/W.sum()
            if len(set(f))>1:
                a,big=analyze(C,f); a.update(mod1=mod1,ret1=float(np.trace(mem(f).T@C@mem(f))/C.sum()))
            else: a=dict(k=1,k2=1,mod1=mod1,mod2=0,ratio=0,independent_ari=0); big=f
            hist.append((a,f,big,C))
            if t==T: break
        noise1=sym(rng.normal(0,.12,(n,n)));noise2=sym(rng.normal(0,.12,(n,n)))
        X=.9*X+.1*(beta*((1-feedback)*L+feedback*S)+noise1)
        Y=.97*Y+.03*(context*S+noise2)
        np.fill_diagonal(X,-np.inf); np.fill_diagonal(Y,-np.inf)
    a,f,big,C=hist[-1]; a.update(seed=seed,ari1=float(adjusted_rand_score(hist[0][1],f)),ari2=float(adjusted_rand_score(hist[0][2],big)))
    return a, (f,big,C)

# Exploratory pilot (seeds 0..2) motivated the chosen parameters.
# Evaluation uses separate seeds and no parameter adjustment.
def qualified(a):
    return bool(a['k']>a['k2']>1 and a['mod1']>=.2 and a['mod2']>=.1 and a['ratio']>=2 and a['ari1']>=.8 and a['ari2']>=.8)

def closure(w,l):
    m=mem(l); a=m.T@w@m; p=norm(w); q=norm(a)
    return float(np.abs(p@m-m@q).sum(1).max()/2)

def evaluate():
    results={}
    for name,kw in [('coupled',{}),('single',{'mode':'single'}),('no_context_learning',{'context':0}),('shuffled_context',{'mode':'shuffle'})]:
        rows=[]
        for seed in range(100,116):
            params=dict(context=50,r=.15,feedback=.05); params.update(kw)
            a,(f,big,C)=run(seed,**params); a['qualified']=qualified(a)
            if a['qualified']:
                rng=np.random.default_rng(seed+9000)
                a['closure']=closure(C,big); a['random_closure']=float(np.mean([closure(C,rng.permutation(big)) for _ in range(20)]))
                a['fine_labels']=f.tolist(); a['coarse_labels']=big.tolist()
                a['coarse_retention']=float(np.trace(mem(big).T@C@mem(big))/C.sum())
            rows.append(a)
        results[name]=rows
        print(name,'qualified',sum(a['qualified'] for a in rows),'fine stable',sum(a['k']>1 and a['mod1']>=.2 and a['ari1']>=.8 for a in rows),'broad detected',sum(a['k2']>1 for a in rows),flush=True)
        print([(a['seed'],a['k'],a['k2'],round(a['mod2'],2),round(a['ratio'],2),round(a['ari1'],2),round(a['ari2'],2),round(a['independent_ari'],2)) for a in rows],flush=True)
        Path(__file__).with_name('fractal_autonomous_results.json').write_text(json.dumps(results,indent=2))
    return results

if __name__=='__main__': evaluate()
