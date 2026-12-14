"""RTM intention-selection toy model. Python 3 + numpy. Exact finite-state Markov evaluation.
Three ternary reserves (parts, self, greater whole); -1 depleted, 0 marginal, +1 sufficient.
Each step one replenishment attempt, then independent Bernoulli demands, then regime transition.
The action has no direct access to future shocks. All policies face identical stochastic laws.
"""
from itertools import product
from pathlib import Path
import csv
import numpy as np

Q=np.array(list(product(range(3),repeat=3))) # storage levels 0,1,2 represent -1,0,+1
D=np.array(list(product(range(2),repeat=3)))
S=np.array([(r,*q) for r in range(3) for q in Q])
SWITCH=.08
RATES={'moderate':(.55,.20,.10),'stress':(.75,.40,.20)}

def model(rates):
    P=np.zeros((81,3,81)); G=np.zeros((81,3,4))
    for i,(r,*q) in enumerate(S):
        q=np.array(q); p=np.roll(rates,r)
        prob=np.prod(np.where(D,p,1-p),axis=1)
        for a in range(3):
            replen=q.copy(); replen[a]=min(2,replen[a]+1)
            nq=np.maximum(0,replen-D)
            for j,v in enumerate(nq):
                ix=int(v@[9,3,1]);
                for nr in range(3):
                    P[i,a,27*nr+ix]+=prob[j]*((1-SWITCH) if nr==r else SWITCH/2)
            G[i,a,0]=prob@np.all(nq>0,axis=1)
            G[i,a,1:]=prob@(nq>0)
    assert np.allclose(P.sum(axis=2),1)
    return P,G

def randomized_best(scores):
    win=np.isclose(scores,scores.max(axis=1,keepdims=True),atol=1e-10,rtol=0)
    return win/win.sum(axis=1,keepdims=True)

def policies(P,G):
    q=S[:,1:]; pol={}
    pol['blind_uniform']=np.ones((81,3))/3
    pol['self_first']=randomized_best(np.where(q[:,1:2]<2,np.tile([0,1,0],(81,1)), -q))
    pol['lowest_reserve']=randomized_best(-q)
    pol['one_step_joint']=randomized_best(G[:,:,0])
    pol['one_step_sum']=randomized_best(G[:,:,1:].sum(axis=2))
    v=np.zeros(81)
    # discounted optimization, fixed discount; evaluate all policies separately using stationary distribution
    for _ in range(2000):
        s=G[:,:,0]+.97*np.einsum('iaj,j->ia',P,v)
        new=s.max(axis=1)
        if np.max(abs(new-v))<1e-11: break
        v=new
    pol['planning_joint']=randomized_best(s)
    return pol

def evaluate(P,G,pi):
    T=np.einsum('ia,iaj->ij',pi,P)
    dist=np.ones(81)/81
    for _ in range(10000):
        nxt=dist@T
        if np.max(abs(nxt-dist))<1e-13: break
        dist=nxt
    assert np.max(abs(dist@T-dist))<2e-12
    m=dist@np.einsum('ia,iaj->ij',pi,G)
    return dict(joint=m[0],parts=m[1],self=m[2],greater=m[3],mean=m[1:].mean(),worst=min(m[1:]),wasted=np.sum(dist[:,None]*pi*(S[:,1:]==2)))

def main():
    rows=[]
    models={k:model(v) for k,v in RATES.items()}
    for scenario,(P,G) in models.items():
        ps=policies(P,G)
        ps['planning_trained_moderate']=policies(*models['moderate'])['planning_joint']
        for name,pi in ps.items():
            row=dict(scenario=scenario,policy=name,**evaluate(P,G,pi));rows.append(row)
            print(scenario,name,' '.join(f'{k}={v:.4f}' for k,v in row.items() if k not in ('scenario','policy')))
    with Path(__file__).with_name('rtm_intention_results.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__': main()
