"""Recursive curiosity: exact finite-horizon inference with learned source models.
Run with Python 3 + NumPy. Reuses the generative family in rtm_hierarchical_attention.py.
Training uses labeled, full-group calibration events; test policies receive six queries.
"""
import numpy as np, csv
from functools import lru_cache
from pathlib import Path
from rtm_hierarchical_attention import ENV, confusion, acc_for, flat_alloc
B=6
ZERO=(0,)*9

def H(p):
    p=np.asarray(p); return -np.sum(p*np.log2(np.maximum(p,1e-300)),axis=-1)

class Model:
    def __init__(self,p,rho):
        self.p=np.asarray(p); self.rho=np.asarray(rho)
        self.C=np.array([confusion(x) for x in p])
        self.P=(1-self.rho[:,None,None,None])*self.C[:,:,None,:]+self.rho[:,None,None,None]*np.eye(3)[None,None,:,:]
        @lru_cache(None)
        def group(g,c):
            return np.sum(self.C[g]*np.prod(self.P[g]**np.array(c)[None,None,:],axis=-1),axis=-1)
        self.group=group
        @lru_cache(None)
        def post(s):
            L=np.prod([group(g,s[3*g:3*g+3]) for g in range(3)],axis=0)
            return L/L.sum()
        self.post=post
        @lru_cache(None)
        def branches(s,g):
            base=group(g,s[3*g:3*g+3]); probs=[]; ns=[]
            for x in range(3):
                t=list(s); t[3*g+x]+=1; t=tuple(t); ns.append(t)
                probs.append(np.dot(post(s),group(g,t[3*g:3*g+3])/base))
            return tuple(ns),np.array(probs)
        self.branches=branches
        @lru_cache(None)
        def scores(s):
            return np.array([H(post(s))-sum(w*H(post(t)) for t,w in zip(*branches(s,g))) for g in range(3)])
        self.scores=scores
        @lru_cache(None)
        def optimum(s):
            if sum(s)==B: return float(post(s).max()),-1
            v=[sum(w*optimum(t)[0] for t,w in zip(*branches(s,g))) for g in range(3)]
            return max(v),int(np.argmax(v))
        self.optimum=optimum

def evaluate(truth,belief,policy):
    @lru_cache(None)
    def walk(s):
        if sum(s)==B:
            p=truth.post(s); b=belief.post(s); ties=np.isclose(b,b.max(),rtol=0,atol=1e-12)
            return np.array([p[ties].mean(), H(p), -np.dot(p,np.log2(np.maximum(b,1e-300))),0,0,0])
        a=policy(s); ts,ws=truth.branches(s,a)
        out=sum(w*walk(t) for t,w in zip(ts,ws)); out[3+a]+=1; return out
    return walk(ZERO)

def fit(p,rho,n,rng):
    q=rng.integers(3,size=n); ph=[]; rh=[]
    for a,b in zip(p,rho):
        C=confusion(a); shared=(rng.random(n)[:,None]>np.cumsum(C[q],axis=1)).sum(1)
        v=(rng.random((n,9,1))>np.cumsum(C[q],axis=1)[:,None,:]).sum(2)
        v=np.where(rng.random((n,9))<b,shared[:,None],v)
        acc=(np.sum(v==q[:,None])+1)/(9*n+3)
        acc=np.clip(acc,.34,.99)
        count=np.stack([(v==k).sum(1) for k in range(3)],axis=1)
        agree=np.mean((count*(count-1)).sum(1)/72)
        base=acc**2+(1-acc)**2/2
        r=np.sqrt(np.clip((agree-base)/(1-base),0,.99**2))
        ph.append(acc);rh.append(r)
    return Model(ph,rh)

def main():
    rng=np.random.default_rng(20261211); rows=[]
    def record(env,policy,v,seed=-1,n=0):
        rows.append(dict(environment=env,policy=policy,seed=seed,calibration_events=n,accuracy=v[0],posterior_entropy_bits=v[1],log_loss_bits=v[2],queries_1=v[3],queries_2=v[4],queries_3=v[5]))
    for env,(p,rho) in ENV.items():
        # keep all modeled probabilities positive
        truth=Model(p,rho)
        best=max(((a,b,B-a-b) for a in range(B+1) for b in range(B-a+1)), key=lambda n:acc_for(n,p,rho)[0])
        def fixed(s): return next(g for g in range(3) if sum(s[3*g:3*g+3])<best[g])
        record(env,'Best fixed (oracle)',evaluate(truth,truth,fixed))
        record(env,'Greedy curiosity (oracle)',evaluate(truth,truth,lambda s:int(np.argmax(truth.scores(s)))))
        record(env,'Optimal adaptive (oracle)',evaluate(truth,truth,lambda s:truth.optimum(s)[1]))
        record(env,'Reliability only (oracle)',evaluate(truth,truth,lambda s:int(np.argmax(p))))
        for n in (32,256):
            for seed in range(12):
                model=fit(p,rho,n,rng)
                record(env,'Learned curiosity',evaluate(truth,model,lambda s:int(np.argmax(model.scores(s)))),seed,n)
                record(env,'Learned reliability only',evaluate(truth,model,lambda s:int(np.argmax(model.p))),seed,n)
        # Print summary
        print(env, flush=True)
        for pol in dict.fromkeys(r['policy'] for r in rows if r['environment']==env):
            rr=[r for r in rows if r['environment']==env and r['policy']==pol and r['calibration_events'] in (0,256)]
            print(pol,*(round(np.mean([r[k] for r in rr]),4) for k in ['accuracy','posterior_entropy_bits','log_loss_bits','queries_1','queries_2','queries_3']),flush=True)
    out=Path(__file__).with_name('rtm_recursive_curiosity_results.csv')
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__': main()
