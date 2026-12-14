#!/usr/bin/env python3
"""RCI v0.1: a recursive ternary Bayesian agent; Python 3 + NumPy.
Every node implements the same interface, belief field, attention and choice.
Calibration and optional feedback provide true local states (supervised).
No external services or language model. Run: python rci_v0_1.py --trials 600
"""
import argparse, csv, math
from dataclasses import dataclass, field
from pathlib import Path
import numpy as np

T = (-1, 0, 1)  # represented internally as indices 0,1,2

def channel(p):
    m = np.full((3, 3), (1-p)/2)
    np.fill_diagonal(m, p)
    return m

def normalize(x, axis=None):
    den = x.sum(axis=axis, keepdims=True)
    return np.divide(x, den, out=np.full_like(x, 1/3), where=den>0)

def entropy(p):
    p = np.asarray(p)
    return -np.sum(p*np.log2(np.maximum(p,1e-300)))

def information(joint):
    return max(0., float(entropy(joint.sum(1))+entropy(joint.sum(0))-entropy(joint)))

@dataclass
class Whole:
    # Inclusion: domain T and the recursive subtree.
    # Indivisibility: stable identity and one local decision point.
    identity: int
    children: list = field(default_factory=list)
    # Boundary: a local observation, a learned interface, and messages.
    counts: np.ndarray = field(default_factory=lambda: np.ones((3,3)))
    observed: int | None = None
    likelihood: np.ndarray = field(default_factory=lambda: np.ones(3))
    # Coherence: integrated local belief and contextual relationship to root.
    belief: np.ndarray = field(default_factory=lambda: np.ones(3)/3)
    root_joint: np.ndarray = field(default_factory=lambda: np.eye(3)/3)
    # Continuity: attention distributed over child relationships.
    attention: np.ndarray = field(default_factory=lambda: np.empty(0))
    score: float = -np.inf
    log_mass: float = -np.inf
    chosen: int | None = None

    @property
    def interface(self):
        return normalize(self.counts, axis=1)

    def clear(self):
        self.observed = None
        self.chosen = None
        for c in self.children: c.clear()

    def learn(self, labels, parent=None, decay=1.):
        if parent is not None:
            self.counts *= decay
            self.counts[parent, labels[self.identity]] += 1
        for c in self.children: c.learn(labels, labels[self.identity], decay)

    def converge(self):
        self.likelihood = np.ones(3) if self.observed is None else np.eye(3)[self.observed].copy()
        for c in self.children:
            self.likelihood *= c.interface @ c.converge()
        return self.likelihood

    def contextualize(self, root_belief, conditional):
        # Top-down influence travels through the same learned interface.
        self.root_joint = root_belief[:,None]*conditional
        self.belief = self.root_joint.sum(0)
        for c in self.children:
            trans = normalize(c.interface*c.likelihood[None,:], axis=1)
            c.contextualize(root_belief, conditional @ trans)

    def propose(self, beta, mode, reliability):
        # All wholes implement the same recursive proposal/attention rule.
        if not self.children:
            self.score = -np.inf if self.observed is not None else (
                information(self.root_joint) if mode in ('curiosity','softmax') else
                reliability[self.identity] if mode=='reliability' else 0.)
            self.log_mass = beta*self.score if np.isfinite(self.score) else -np.inf
            return self.score
        scores = np.array([c.propose(beta,mode,reliability) for c in self.children])
        masses = np.array([c.log_mass for c in self.children])
        self.score = float(scores.max())
        if np.isfinite(masses).any():
            maximum = masses.max()
            w = np.exp(masses-maximum)
            self.attention = w/w.sum()
            self.log_mass = float(maximum+np.log(w.sum()))
        else:
            self.attention = np.zeros(len(self.children))
            self.log_mass = -np.inf
        return self.score

    def choose(self, rng, stochastic=False):
        if not np.isfinite(self.score): raise RuntimeError('No available observation')
        if not self.children: return self
        if stochastic:
            i = int(rng.choice(len(self.children),p=self.attention))
        else:
            scores = np.array([c.score for c in self.children])
            # stable tie break, avoiding spurious roundoff differences
            i = int(np.flatnonzero(scores >= scores.max()-1e-12)[0])
        self.chosen = self.children[i].identity
        return self.children[i].choose(rng, stochastic)

    def leaves(self):
        return [self] if not self.children else [n for c in self.children for n in c.leaves()]

    def nodes(self):
        return [self]+[n for c in self.children for n in c.nodes()]

    def reliability(self, path=None):
        path = np.eye(3) if path is None else path
        if not self.children: return {self.identity: np.trace(path)/3}
        return {k:v for c in self.children for k,v in c.reliability(path @ c.interface).items()}

    def integrate(self):
        self.converge()
        p = normalize(self.likelihood)
        self.contextualize(p,np.eye(3))
        return p

    def act(self, labels, budget, mode, rng, beta=24.):
        self.clear()
        r = self.reliability()
        history=[]
        for _ in range(budget):
            p = self.integrate()
            self.propose(beta,mode,r)
            # Whole acts through its field and attention toward the boundary.
            sensor = self.choose(rng, mode in ('softmax','random'))
            sensor.observed = int(labels[sensor.identity])
            history.append(sensor.identity)
        p = self.integrate()
        return p, history


def make_whole(depth=2, branching=3):
    counter = iter(range(10**6))
    def build(level):
        n=Whole(next(counter))
        if level: n.children=[build(level-1) for _ in range(branching)]
        return n
    return build(depth)


def world_params(name, changed=False):
    if name=='independent': return [(1.,.73)]*3
    if changed: return [(.98,.73),(.45,.97),(.94,.65)]
    return [(.83,.98),(.98,.73),(.94,.65)]


def sample_world(rng, params, n):
    # A root, three intermediate wholes, three leaves per intermediate whole.
    labels=np.zeros((n,13),dtype=int)
    labels[:,0]=rng.integers(0,3,n)
    def transmit(s,p):
        return (s+np.where(rng.random(n)<p,0,rng.integers(1,3,n)))%3
    for g,(pg,pl) in enumerate(params):
        j=1+4*g
        labels[:,j]=transmit(labels[:,0],pg)
        for k in range(1,4): labels[:,j+k]=transmit(labels[:,j],pl)
    return labels


def brute_posterior(root):
    # Flat exact reference: enumerate hidden group states; same learned model.
    p=np.zeros(3)
    from itertools import product
    for q in range(3):
        for groups in product(range(3),repeat=len(root.children)):
            weight=1/3
            for g, state in zip(root.children,groups):
                weight*=g.interface[q,state]
                for leaf in g.children:
                    if leaf.observed is not None: weight*=leaf.interface[state,leaf.observed]
            p[q]+=weight
    return normalize(p)


def run(trials=600, seed=20261211, budget=3):
    rng=np.random.default_rng(seed)
    rows=[]; trace=[]; maxdiff=0.
    for env in ('independent','redundant','shift'):
        params=world_params(env)
        calibration=sample_world(rng,params,400)
        if env=='shift':
            worlds=np.concatenate([sample_world(rng,params,trials//2),sample_world(rng,world_params(env,True),trials-trials//2)])
            modes=[('curiosity frozen','curiosity',False),('curiosity corrigible','curiosity',True),('reliability corrigible','reliability',True),('random corrigible','random',True)]
        else:
            worlds=sample_world(rng,params,trials)
            modes=[('curiosity','curiosity',False),('softmax curiosity','softmax',False),('reliability','reliability',False),('random','random',False)]
        for name,mode,adapt in modes:
            root=make_whole()
            for l in calibration: root.learn(l)
            local_rng=np.random.default_rng(seed+100)
            for t,l in enumerate(worlds):
                p,h=root.act(l,budget,mode,local_rng)
                if t<5: maxdiff=max(maxdiff,float(np.max(np.abs(p-brute_posterior(root)))))
                pred=int(np.argmax(p))
                phase='all' if env!='shift' else ('before' if t<trials//2 else 'early' if t<trials//2+trials//6 else 'late')
                rows.append(dict(environment=env,policy=name,phase=phase,trial=t,correct=int(pred==l[0]),logloss=-math.log2(max(1e-300,p[l[0]])),entropy=entropy(p),group_A=sum(i<5 for i in h),group_B=sum(5<=i<9 for i in h),group_C=sum(i>=9 for i in h)))
                if env=='redundant' and name=='curiosity' and t==0:
                    trace=[{'leaf_ids':h,'posterior':p.tolist(),'actual':int(l[0])-1,'predicted':pred-1}]
                # privileged supervised feedback, supplied identically to adapting variants
                if adapt: root.learn(l,decay=.97)
    out=Path(__file__).with_name('rci_v0_1_results.csv')
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print('Maximum hierarchical vs flat posterior discrepancy:',maxdiff)
    print('Example:',trace)
    for env in ('independent','redundant','shift'):
        for policy in dict.fromkeys(r['policy'] for r in rows if r['environment']==env):
            for phase in dict.fromkeys(r['phase'] for r in rows if r['environment']==env and r['policy']==policy):
                rr=[r for r in rows if (r['environment'],r['policy'],r['phase'])==(env,policy,phase)]
                av=lambda k:np.mean([r[k] for r in rr])
                print(f'{env:11} {policy:23} {phase:6} n={len(rr):3} acc={av("correct"):.4f} loss={av("logloss"):.4f} H={av("entropy"):.4f} obs={av("group_A"):.2f},{av("group_B"):.2f},{av("group_C"):.2f}')
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trials',type=int,default=600)
    p.add_argument('--seed',type=int,default=20261211)
    p.add_argument('--budget',type=int,default=3,choices=range(1,10))
    a=p.parse_args();run(a.trials,a.seed,a.budget)
