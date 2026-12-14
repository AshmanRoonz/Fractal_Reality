"""Unsupervised prototype allocation and continuous resonator recall. Requires resonant_associative_memory.py."""
import numpy as np,csv
import resonant_associative_memory as rm
from pathlib import Path
rm.J=3.; N=24; F=6; EX=12; P=Path(__file__).parent

def proto(g):return np.mean(g,axis=0)
def learn(X,threshold=.72):
    groups=[]; ids=[]
    for x in X:
        s=[np.mean(x*proto(g)) for g in groups]
        if not s or max(s)<2*threshold-1:groups.append([x]);ids.append(len(groups)-1)
        else:
            j=int(np.argmax(s));groups[j].append(x);ids.append(j)
    return groups,np.array(ids)
def matrix(g):
    X=np.array(g);w=X.T@X/len(X);np.fill_diagonal(w,0);return w/max(np.abs(w).sum(1).max(),1e-12)
def route(g,t,m):return int(np.argmax([np.mean(proto(x)[m]*t[m]) for x in g]))
def cases(frac):
    data=[];stats=[]
    for seed in range(120,132):
        rng=np.random.default_rng(seed);centers=[]
        while len(centers)<F:
            p=rng.choice([-1,1],N)
            if all(abs(p@q)<=8 for q in centers):centers.append(p)
        X=np.repeat(centers,EX,axis=0);labels=np.repeat(np.arange(F),EX)
        for x in X:x[rng.choice(N,2,False)]*=-1
        perm=rng.permutation(len(X));X=X[perm];labels=labels[perm];groups,ids=learn(X)
        same=labels[:,None]==labels;both=ids[:,None]==ids;tr=np.triu_indices(len(X),1);tp=np.sum((same&both)[tr]);fp=np.sum((~same&both)[tr]);fn=np.sum((same&~both)[tr]);stats.append(dict(seed=seed,modules=len(groups),precision=tp/max(tp+fp,1),recall=tp/max(tp+fn,1)))
        rand=np.array_split(X[rng.permutation(len(X))],len(groups));W=[matrix(g) for g in groups];R=[matrix(g) for g in rand];flat=matrix(X)
        for t in centers:
            m=np.zeros(N,bool);m[rng.choice(N,round(N*frac),False)]=1;j=route(groups,t,m);r=route(rand,t,m)
            c=np.zeros((N,2));c[m,(t[m]>0).astype(int)]=20
            s=next(z.real for z in np.roots([100.,0,1,-1]) if abs(z.imag)<1e-9 and z.real>0)
            a=np.full((N,2),1/(1+1j*10*s),complex)+.001*(rng.normal(size=(N,2))+1j*rng.normal(size=(N,2)))
            data.append((a,c,t,m,W[j],flat,R[r],np.where(proto(groups[j])>=0,1,-1)))
    return list(map(np.array,zip(*data))),stats

def run(frac,dt):
    (A,C,T,M,W,F,R,Pred),stats=cases(frac);rows=[]
    def record(name,p,q):
        rows.append(dict(cue=frac,dt=dt,method=name,trials=len(T),hidden_accuracy=np.mean((p==T)[~M]),exact_hidden=np.mean(np.all((p==T)|M,1)),after_hidden_accuracy=np.mean((q==T)[~M]),after_exact_full=np.mean(np.all(q==T,1))))
    for name,w in [('learned_modules',W),('flat',F),('random_modules',R)]:
        a=rm.simulate(A.copy(),w,C,dt,25);p=np.where(abs(a[:,:,0])>abs(a[:,:,1]),1,-1);a=rm.simulate(a,w,np.zeros_like(C),dt,30);q=np.where(abs(a[:,:,0])>abs(a[:,:,1]),1,-1);record(name,p,q)
    record('prototype_only',Pred,Pred);return rows,stats
if __name__=='__main__':
    rows=[]
    for frac,dt in [(.25,.025),(.5,.025),(.75,.025),(.5,.0125)]:
        r,s=run(frac,dt);rows+=r;print(*r,sep='\n',flush=True)
    for name,recs in [('emergent_memory_wholes.csv',rows),('emergent_memory_clusters.csv',s)]:
        with open(P/name,'w') as f:w=csv.DictWriter(f,fieldnames=list(recs[0]));w.writeheader();w.writerows(recs)
    print(s)
