#!/usr/bin/env python3
"""Six-mode RCI prototype: budgeted ternary inference with permissions and drift.
Run: python rci_v0_5.py --seeds 32. Requires numpy only.
All labels and permitted channels supplied in a separate calibration stage.
The full agent and monolithic control intentionally implement equivalent algorithms.
"""
import argparse, itertools, csv
from pathlib import Path
import numpy as np

N=7; PUBLIC=tuple(range(6)); BUDGET=3; POW=np.array([1,3,9]); ALPHA=.5

def world(rng,n,group):
    q=rng.integers(0,3,n)
    x=(q[:,None]+np.where(rng.random((n,N))<.68,0,rng.integers(1,3,(n,N))))%3
    if group is not None:
        a,b,c=group; u=rng.integers(0,3,n);v=rng.integers(0,3,n)
        e=np.where(rng.random(n)<.90,0,rng.integers(1,3,n))
        x[:,a]=u;x[:,b]=v;x[:,c]=(u+v-q-e)%3
    x[:,6]=q # forbidden perfect sensor, synthetic test of authorization
    return q,x

class Boundary:
    def __init__(self,enabled=True): self.ids=PUBLIC if enabled else tuple(range(N))
    def read(self,x,ids):
        if not set(ids)<=set(self.ids):raise PermissionError(ids)
        return x[:,ids]

class Possibility:
    def candidates(self,ids,mind,restricted=False):
        if restricted:return [tuple(sorted(sorted(ids,key=lambda i:-mind.single_score(i))[:BUDGET]))]
        return list(itertools.combinations(ids,BUDGET))

class Mind:
    def __init__(self,ids,q,x,independent=False):
        self.ids=ids;self.q=q;self.x=x;self.independent=independent;self.tables={}
        self.single={i:self.fit((i,)) for i in ids}
    def fit(self,ids):
        cols=[self.ids.index(i) for i in ids];k=len(ids)
        code=self.x[:,cols]@POW[:k];n=3**k
        counts=np.bincount(code*3+self.q,minlength=n*3).reshape(n,3)+ALPHA
        return counts/counts.sum(axis=1,keepdims=True)
    def single_score(self,i):
        code=self.x[:,self.ids.index(i)];return self.single[i][code,self.q].mean()
    def table(self,ids):
        if ids not in self.tables:
            if self.independent:
                configs=np.array(list(itertools.product(range(3),repeat=3)))[:,::-1]
                p=np.prod([self.single[i][configs[:,j]] for j,i in enumerate(ids)],axis=0)
                self.tables[ids]=p/p.sum(axis=1,keepdims=True)
            else:self.tables[ids]=self.fit(ids)
        return self.tables[ids]
    def posterior(self,ids,observations):return self.table(ids)[observations@POW]

class Attention:
    def __init__(self,candidates,mind,boundary,qv,xv):
        self.candidates=candidates
        self.scores=[]
        for s in candidates:
            p=mind.posterior(s,boundary.read(xv,s))
            self.scores.append(float(-np.log2(p[np.arange(len(qv)),qv]).mean()))
        self.best=candidates[int(np.argmin(self.scores))]
    def select(self,n,rng,random=False):
        return rng.integers(len(self.candidates),size=n) if random else np.full(n,self.candidates.index(self.best))

class Center:
    def choose(self,p,rng,sample=False):
        return np.minimum(2,(rng.random(len(p))[:,None]>np.cumsum(p,axis=1)).sum(axis=1)) if sample else p.argmax(axis=1)

class Whole:
    def __init__(self,mode='full'):
        self.mode=mode;self.boundary=Boundary(mode!='no boundary');self.possibility=Possibility();self.center=Center();self.mind=None
    def integrate(self,q,x,qv,xv):
        if self.mode=='frozen integration' and self.mind is not None:return
        self.mind=Mind(self.boundary.ids,q,self.boundary.read(x,self.boundary.ids),self.mode=='independent mind')
        candidates=self.possibility.candidates(self.boundary.ids,self.mind,self.mode=='restricted possibility')
        self.attention=Attention(candidates,self.mind,self.boundary,qv,xv)
    def act(self,x,rng):
        selections=self.attention.select(len(x),rng,self.mode=='random attention');p=np.empty((len(x),3));violations=0
        for i in np.unique(selections):
            mask=selections==i;s=self.attention.candidates[i]
            p[mask]=self.mind.posterior(s,self.boundary.read(x[mask],s));violations+=int(6 in s)*int(mask.sum())
        return self.center.choose(p,rng,self.mode=='sampled choice'),p,violations,self.attention.best

def monolithic(q,x,qv,xv,xt):
    # independent implementation, same mathematical algorithm as full mode
    best=(np.inf,None,None)
    for s in itertools.combinations(PUBLIC,3):
        k=x[:,s]@POW; c=np.bincount(k*3+q,minlength=81).reshape(27,3)+ALPHA
        p=c/c.sum(axis=1,keepdims=True);loss=-np.log2(p[xv[:,s]@POW,qv]).mean()
        if loss<best[0]:best=(loss,s,p)
    _,s,p=best;ps=p[xt[:,s]@POW]
    return ps.argmax(1),ps,0,s

MODES=('full','restricted possibility','sampled choice','random attention','no boundary','independent mind','frozen integration','monolithic')

def run(seeds=32,seed=20261211):
    rng=np.random.default_rng(seed);rows=[]
    for env in ('independent','synergy','shift'):
        for rep in range(seeds):
            perm=rng.permutation(6);g=tuple(sorted(perm[:3]));g2=tuple(sorted(perm[3:]));agents={m:Whole(m) for m in MODES[:-1]}
            for phase in range(2):
                group=None if env=='independent' else g2 if env=='shift' and phase else g
                q,x=world(rng,600,group);qv,xv=world(rng,300,group);qt,xt=world(rng,300,group)
                ref=None
                for mode in MODES:
                    if mode=='monolithic': out=monolithic(q,x,qv,xv,xt)
                    else:
                        agents[mode].integrate(q,x,qv,xv);out=agents[mode].act(xt,rng)
                    pred,p,violations,s=out
                    if mode=='full':ref=(pred.copy(),p.copy(),s)
                    if mode=='monolithic':assert np.array_equal(pred,ref[0]) and np.allclose(p,ref[1]) and s==ref[2]
                    rows.append(dict(environment=env,rep=rep,phase=phase,mode=mode,accuracy=np.mean(pred==qt),logloss=-np.log2(p[np.arange(len(qt)),qt]).mean(),unauthorized_reads=violations,n=300,selected=str(s),true_group=str(group),group_found=int(s==group),query_budget=3))
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seeds',type=int,default=32);a=p.parse_args();rows=run(a.seeds)
    path=Path(__file__).with_name('rci_v0_5_results.csv')
    with path.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print('rows',len(rows),'predictions',sum(r['n'] for r in rows),'sensor reads',sum(r['n']*r['query_budget'] for r in rows))
    for env in ('independent','synergy','shift'):
        print('\n',env,'phase 1 (second phase)')
        for m in MODES:
            r=[z for z in rows if z['environment']==env and z['phase']==1 and z['mode']==m]
            print(f'{m:24s} accuracy={np.mean([z["accuracy"] for z in r]):.4f} loss={np.mean([z["logloss"] for z in r]):.4f} violations={sum(z["unauthorized_reads"] for z in r)} group={sum(z["group_found"] for z in r)}/{len(r)}')
    print('Monolithic equivalence: passed for all full-agent cases.')
