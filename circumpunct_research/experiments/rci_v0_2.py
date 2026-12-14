#!/usr/bin/env python3
"""RCI v0.2: learned mereological boundaries in a ternary inference agent.
Dependencies: numpy, scipy. Run python rci_v0_2.py --seeds 12.
Group discovery uses exact partition search over subsets of up to three sensors.
Supervised calibration exposes all sensors and the root state to every model.
All prediction policies can query only three sensors; no external AI/API.
"""
import argparse, csv, itertools, math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
import numpy as np
from scipy.special import gammaln
N=9
T=(-1,0,1)  # internal residues 0,1,2
SUBSETS=[s for k in (1,2,3) for s in itertools.combinations(range(N),k)]
BITS={s:sum(1<<i for i in s) for s in SUBSETS}
CONFIG={k:np.array(list(itertools.product(range(3),repeat=k))) for k in (1,2,3)}
POW={k:3**np.arange(k-1,-1,-1) for k in (1,2,3)}
FIXED=((0,1,2),(3,4,5),(6,7,8))
SHIFT=((0,3,6),(1,4,7),(2,5,8))
SINGLE=tuple((i,) for i in range(N))

def entropy(p,axis=-1):
    return -np.sum(p*np.log2(np.maximum(p,1e-300)),axis=axis)

def generate(rng,n,groups,independent=False):
    q=rng.integers(0,3,n); x=np.zeros((n,N),int)
    # Group A is individually highly accurate but redundant; B independent
    # given a weaker shared signal; C intermediate. Groups shift membership.
    params=[(.82,.98),(.99,.74),(.94,.68)]
    if independent: groups=SINGLE; params=[(1.,.76)]*N
    def transmit(a,p): return (a+np.where(rng.random(n)<p,0,rng.integers(1,3,n)))%3
    for g,(p,r) in zip(groups,params):
        hidden=transmit(q,p)
        for i in g: x[:,i]=transmit(hidden,r)
    return q,x

def learn_tables(q,x,alpha=1.):
    # Symmetric ternary channel: distributions of offsets conditional on root
    # are assumed invariant under global cyclic relabeling.
    offsets=(x-q[:,None])%3; tables={}; scores={}
    for s in SUBSETS:
        k=len(s); counts=np.bincount(offsets[:,s]@POW[k],minlength=3**k)
        a=alpha/(3**k) # total Dirichlet concentration fixed at alpha
        tables[s]=(counts+a)/(len(q)+alpha)
        scores[s]=float(gammaln(alpha)-gammaln(len(q)+alpha)+np.sum(gammaln(counts+a)-gammaln(a)))
    return tables,scores

def discover(scores):
    # Uniform prior on admissible partitions; exact maximum evidence.
    @lru_cache(None)
    def best(mask):
        if not mask: return 0.,()
        first=(mask&-mask).bit_length()-1
        choices=[]
        for s in SUBSETS:
            b=BITS[s]
            if s[0]!=first or b&mask!=b: continue
            v,p=best(mask^b); choices.append((v+scores[s],(s,)+p))
        return max(choices,key=lambda z:z[0])
    return best((1<<N)-1)[1]

@dataclass
class Whole:
    identity: tuple
    children: list=field(default_factory=list)
    table: np.ndarray|None=None
    belief: np.ndarray=field(default_factory=lambda: np.ones(3)/3)
    attention: np.ndarray=field(default_factory=lambda: np.empty(0))
    @property
    def possibility(self): return T
    def message(self,obs):
        # root combines likelihood messages; group marginalizes its private
        # configuration. A leaf contributes through its group's local factor.
        if self.table is None:
            return np.prod([c.message(obs) for c in self.children],axis=0)
        k=len(self.identity); conf=CONFIG[k]; out=np.empty(3)
        for q in range(3):
            good=np.ones(len(conf),bool)
            for j,i in enumerate(self.identity):
                if i in obs: good &= conf[:,j]==(obs[i]-q)%3
            out[q]=self.table[good].sum()
        return out
    def direct(self,i):
        # hard attention, one unit of resource travels to the selected leaf.
        if not self.children: return
        # Singleton factor contains an explicit leaf, and root/group share class.
        self.attention=np.array([float(i in c.identity) for c in self.children])
        assert self.attention.sum()==1
        self.children[int(np.argmax(self.attention))].direct(i)

def make_root(partition,tables):
    return Whole(tuple(range(N)),[Whole(s,[Whole((i,)) for i in s],tables[s]) for s in partition])

class Agent:
    def __init__(self,partition,tables,budget=3):
        self.root=make_root(partition,tables); self.budget=budget
        self.partition=partition
        self.group={i:s for s in partition for i in s}
        self.factors={c.identity:c for c in self.root.children}
        self.msg_cache={}; self.policy_cache={}
    def message(self,s,obs):
        key=(s,tuple((i,obs[i]) for i in s if i in obs))
        if key not in self.msg_cache: self.msg_cache[key]=self.factors[s].message(obs)
        return self.msg_cache[key]
    def plan(self,history):
        if history in self.policy_cache: return self.policy_cache[history]
        obs=dict(history); msgs={s:self.message(s,obs) for s in self.partition}
        p=np.prod(list(msgs.values()),axis=0); p/=p.sum()
        self.root.belief=p
        if len(obs)==self.budget: answer=(p,None)
        else:
            scores=np.full(N,-np.inf)
            for i in range(N):
                if i in obs: continue
                s=self.group[i]; base=msgs[s]
                joint=np.stack([p*self.message(s,{**obs,i:r})/base for r in range(3)],axis=1)
                scores[i]=entropy(p)-np.sum(joint.sum(0)*entropy(joint/np.maximum(joint.sum(0),1e-300),axis=0))
            i=int(np.flatnonzero(scores>=scores.max()-1e-10)[0]); answer=(p,i)
        self.policy_cache[history]=answer; return answer
    def act(self,x):
        history=()
        while True:
            p,i=self.plan(history)
            self.root.belief=p
            if i is None: return p,history
            self.root.direct(i)
            history=tuple(sorted(history+((i,int(x[i])),)))

def run(seeds=12,seed=20261211,cal=300,test=150):
    rng=np.random.default_rng(seed); rows=[]; topology=[]
    for env in ('independent','stable','shift'):
        for rep in range(seeds):
            # random sensor IDs eliminate hard-coded true group assignment
            perm=rng.permutation(N)
            rename=lambda part:tuple(sorted(tuple(sorted(int(perm[i]) for i in s)) for s in part))
            initial=rename(FIXED); changed=rename(SHIFT)
            q,x=generate(rng,cal,initial,env=='independent')
            frozen_tables,frozen_scores=learn_tables(q,x)
            frozen_part=discover(frozen_scores)
            for phase in range(4):
                truth=SINGLE if env=='independent' else changed if env=='shift' and phase>=1 else initial
                if phase:
                    # New full labeled calibration batch between evaluation phases.
                    q,x=generate(rng,cal,truth,env=='independent')
                tables,scores=learn_tables(q,x); part=discover(scores)
                qt,xt=generate(rng,test,truth,env=='independent')
                models={'flat independent':(SINGLE,tables),'fixed groups':(FIXED,tables),'frozen learned groups':(frozen_part,tables),'adaptive groups':(part,tables),'oracle groups':(truth,tables)}
                for name,(groups,tab) in models.items():
                    agent=Agent(groups,tab); correct=0; loss=0.; queries=np.zeros(N,int)
                    for y,z in zip(qt,xt):
                        p,h=agent.act(z); correct+=int(np.argmax(p)==y); loss-=math.log2(p[y]);
                        for i,_ in h: queries[i]+=1
                    rows.append(dict(environment=env,rep=rep,phase=phase,model=name,accuracy=correct/test,logloss=loss/test,groups=len(groups),exact_partition=int(set(groups)==set(truth)),partition=str(groups)))
                topology.append((env,rep,phase,part,truth))
    out=Path(__file__).with_name('rci_v0_2_results.csv')
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for env in ('independent','stable','shift'):
        for phase in ([0,1,2,3] if env=='shift' else ['all']):
            print(env,phase)
            for name in models:
                a=[r for r in rows if r['environment']==env and r['model']==name and (phase=='all' or r['phase']==phase)]
                print(f' {name:23} acc={np.mean([r["accuracy"] for r in a]):.4f} loss={np.mean([r["logloss"] for r in a]):.4f} exact={np.mean([r["exact_partition"] for r in a]):.3f} groups={np.mean([r["groups"] for r in a]):.2f}')
    print('Example shift:',[(ph,p,t) for e,r,ph,p,t in topology if e=='shift' and r==0])
    print('Evaluations:',len(rows)*test,'observations:',len(rows)*test*3)
    return rows

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--seeds',type=int,default=12);ap.add_argument('--seed',type=int,default=20261211);ap.add_argument('--cal',type=int,default=300);ap.add_argument('--test',type=int,default=150);a=ap.parse_args();run(a.seeds,a.seed,a.cal,a.test)
