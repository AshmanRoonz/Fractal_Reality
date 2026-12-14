"""Fixed-support recursive integration and local weight transfers.
Requires numpy, scipy, networkx, pandas, scikit-learn.
"""
import numpy as np, pandas as pd, networkx as nx
from scipy.optimize import linprog
from sklearn.metrics import adjusted_rand_score
from pathlib import Path
from itertools import combinations
OUT=Path(__file__).resolve().parent
CAP=16.; FLOOR=.01

def initial(seed,kind):
    rng=np.random.default_rng(seed); n=64; edges={}
    def add(a,b,w): edges[tuple(sorted((a,b)))]=w
    for level,w in enumerate([8.,3.,1.]):
        h=2**level
        for a in range(0,n,2*h):
            for i,j in zip(range(a,a+h),(np.arange(a+h,a+2*h) if kind=='aligned' else rng.permutation(np.arange(a+h,a+2*h)))): add(i,j,w)
    for a in range(0,n,8):
        for i,j in zip(range(a,a+8),(np.arange((a+8)%n,(a+8)%n+8) if kind=='aligned' else rng.permutation(np.arange((a+8)%n,(a+8)%n+8)))): add(i,j,.25)
    assert len(edges)==160
    if kind.startswith('damage'):
        for _ in range(int(kind[6:])):
            for trial in range(1000):
                weak=[e for e,w in edges.items() if w==.25]
                e,f=[weak[i] for i in rng.choice(len(weak),2,replace=False)]; a,b=e;c,d=f
                if rng.random()<.5:c,d=d,c
                g,h=tuple(sorted((a,d))),tuple(sorted((c,b)))
                if len({a,b,c,d})<4 or g in edges or h in edges:continue
                del edges[e];del edges[f];edges[g]=edges[h]=.25;break
            else:raise RuntimeError('swap failed')
    weights=np.array(list(edges.values()))
    if kind=='random':
        g=nx.random_regular_graph(5,n,seed=seed);rng.shuffle(weights);edges=dict(zip([tuple(sorted(e)) for e in g.edges()],weights))
    if kind=='shuffled':rng.shuffle(weights);edges=dict(zip(edges,weights))
    perm=rng.permutation(n); pairs=np.array([(perm[a],perm[b]) for a,b in edges]);w=np.array(list(edges.values()))*rng.uniform(.85,1.15,len(edges))
    # Random/shuffled controls can concentrate strong links. Rescale each entire network
    # if necessary so the same hard capacity is satisfied at initialization.
    strengths=np.bincount(pairs.ravel(),weights=np.repeat(w,2),minlength=n)
    w*=min(1.,CAP/strengths.max())
    assert w.min()>=FLOOR
    return pairs,w,np.argsort(perm)

def discover(pairs,w,n=64,threshold=.55):
    groups=[[i] for i in range(n)];levels=[]
    while True:
        labels=np.empty(n,int)
        for i,g in enumerate(groups):labels[g]=i
        a,b=labels[pairs].T;S=np.zeros((len(groups),len(groups)))
        np.add.at(S,(a,b),w);np.add.at(S,(b,a),w);np.fill_diagonal(S,0)
        best=S.argmax(1);tot=S.sum(1);ratio=np.divide(S[np.arange(len(groups)),best],tot,out=np.zeros(len(groups)),where=tot>0)
        used=set();new=[]
        for i in range(len(groups)):
            if i in used:continue
            j=best[i]
            if i!=j and best[j]==i and ratio[i]>threshold and ratio[j]>threshold:
                new.append(groups[i]+groups[j]);used.update((i,j))
            else:new.append(groups[i]);used.add(i)
        if len(new)==len(groups):break
        groups=new;labels=np.empty(n,int)
        for i,g in enumerate(groups):labels[g]=i
        levels.append(labels.copy())
    return levels

def matrices(pairs,levels,n=64):
    blocks=[]
    for lab in levels:
        g=int(lab.max()+1);S=np.zeros((n,g,len(pairs)))
        for e,(a,b) in enumerate(pairs):
            if lab[a]!=lab[b]:S[a,lab[b],e]=1;S[b,lab[a],e]=1
        for k in range(g):
            ids=np.flatnonzero(lab==k);S[ids]-=S[ids].mean(axis=0,keepdims=True)
        blocks.append(S.reshape(n*g,-1))
    A=np.concatenate(blocks) if blocks else np.zeros((0,len(pairs)))
    A=A[np.any(A!=0,axis=1)]
    top=levels[-1] if levels else np.arange(n)
    keys=[tuple(sorted((top[a],top[b]))) for a,b in pairs];uniq={k:i for i,k in enumerate(sorted(set(keys)))}
    T=np.zeros((len(uniq),len(pairs)));T[[uniq[k] for k in keys],np.arange(len(pairs))]=1
    I=np.zeros((n,len(pairs)))
    for e,(a,b) in enumerate(pairs):I[[a,b],e]=1
    return A,T,I,keys

def adapt(pairs,w,A,T,I,keys,seed,coordinated=False):
    rng=np.random.default_rng(seed);v=w.copy();strength=I@v;R=A@v
    adjacency=(I@I.T)>0
    moves=[]
    for e,f in combinations(range(len(pairs)),2):
        if keys[e]!=keys[f]:continue
        if coordinated:
            if not adjacency[np.ix_(pairs[e],pairs[f])].any():continue
        elif not np.intersect1d(pairs[e],pairs[f]).size:continue
        d=A[:,e]-A[:,f];norm=d@d
        if norm>1e-12:
            pos=np.flatnonzero(I[:,e]-I[:,f]>0);neg=np.flatnonzero(I[:,e]-I[:,f]<0)
            moves.append((e,f,d,norm,pos,neg))
    for sweep in range(20):
        for idx in rng.permutation(len(moves)):
            e,f,d,norm,p,m=moves[idx]
            delta=np.clip(-(d@R)/norm,max(FLOOR-v[e],np.max(strength[m]-CAP)),min(v[f]-FLOOR,np.min(CAP-strength[p])))
            v[e]+=delta;v[f]-=delta;R+=delta*d;strength[p]+=delta;strength[m]-=delta
    return v,len(moves)

def exact(w,A,T,I):
    m=len(w);eye=np.eye(m);zero=lambda a:np.zeros_like(a)
    res=linprog(np.r_[np.zeros(m),np.ones(m)],A_ub=np.vstack([np.c_[I,zero(I)],np.c_[eye,-eye],np.c_[-eye,-eye]]),b_ub=np.r_[np.full(len(I),CAP),w,-w],A_eq=np.vstack([np.c_[A,zero(A)],np.c_[T,zero(T)]]),b_eq=np.r_[np.zeros(len(A)),T@w],bounds=[(FLOOR,None)]*m+[(0,None)]*m,method='highs')
    return res.x[:m] if res.success else None,res.status

def metrics(pairs,w,levels,x,v):
    n=len(x);W=np.zeros((n,n));a,b=pairs.T;W[a,b]=W[b,a]=w;H=np.eye(n)+np.diag(W.sum(1))-W
    t=np.linspace(0,20,201)
    def traj(H,x,v):
        lam,U=np.linalg.eigh(H);f=np.sqrt(lam);return U@((U.T@x)[:,None]*np.cos(f[:,None]*t)+(U.T@v/f)[:,None]*np.sin(f[:,None]*t))
    X=traj(H,x,v);errors=[]
    for lab in levels:
        P=np.eye(lab.max()+1)[lab].T;P=P/np.sqrt(P.sum(1))[:,None];C=P@H@P.T;Q=P@X;Y=traj(C,P@x,P@v)
        errors.append(np.linalg.norm(Q-Y)/np.linalg.norm(Q))
    return errors

def run(kinds=None, filename='fractal_finite_capacity.csv'):
    rows=[]
    for kind in (kinds or ['intact','damage4','damage16','shuffled','random','aligned']):
        for seed in range(4):
            pairs,w,truth=initial(seed,kind);levels=discover(pairs,w);bare=discover(pairs,w,threshold=.5);A,T,I,keys=matrices(pairs,levels);rng=np.random.default_rng(seed+300);x,v=rng.normal(size=(2,64));local,moves=adapt(pairs,w,A,T,I,keys,seed+400);joint,jmoves=adapt(pairs,w,A,T,I,keys,seed+400,True);opt,status=exact(w,A,T,I)
            for method,z in [('initial',w),('local',local),('coordinated',joint),('exact',opt)]:
                if z is None:continue
                err=metrics(pairs,z,levels,x,v);ar=[adjusted_rand_score(truth//(2**(j+1)),lab) for j,lab in enumerate(levels[:3])]
                rows.append(dict(kind=kind,seed=seed,method=method,levels=len(levels),bare_levels=len(bare),groups=';'.join(str(len(set(l))) for l in levels),ari1=ar[0] if ar else np.nan,ari2=ar[1] if len(ar)>1 else np.nan,ari3=ar[2] if len(ar)>2 else np.nan,exact_status=status,moves=moves,defect=float(np.linalg.norm(A@z)),trajectory1=err[0] if err else np.nan,trajectory2=err[1] if len(err)>1 else np.nan,trajectory3=err[2] if len(err)>2 else np.nan,relative_transfer=np.abs(z-w).sum()/2/w.sum(),max_strength=(I@z).max(),min_weight=z.min(),block_error=np.max(np.abs(T@(z-w))),edges=len(z)))
    df=pd.DataFrame(rows);df.to_csv(OUT/filename,index=False)
    print(df.groupby(['kind','method'])[['levels','ari1','ari2','ari3','defect','trajectory1','trajectory2','trajectory3','relative_transfer','max_strength']].mean().to_string());print(df[df.method=='initial'].groupby(['kind','exact_status']).size());print('budget error',df.block_error.max(), 'strength max',df.max_strength.max())
if __name__=='__main__':run()
