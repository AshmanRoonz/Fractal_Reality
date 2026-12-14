"""Exact six-query comparison of flat vs group-aware ternary attention.
Run: python rtm_hierarchical_attention.py
Only dependency: numpy. Outputs CSV alongside this script.
"""
from itertools import product
from functools import lru_cache
from math import factorial, exp
from pathlib import Path
import csv
import numpy as np

N, BUDGET = 9, 6  # nine sources in each of three groups
ENV = {
    'Equal independent': ((.65,.65,.65),(0.,0.,0.)),
    'Equal correlated': ((.65,.65,.65),(.9,.9,.9)),
    'Reliable but redundant': ((.8,.7,.6),(.95,0.,0.)),
    'One strong independent group': ((.85,.48,.38),(0.,0.,0.)),
    'One strong correlated group': ((.85,.55,.55),(.9,0.,0.)),
}

def confusion(p):
    return np.eye(3)*p+(1-np.eye(3))*(1-p)/2

@lru_cache(None)
def counts_likelihood(n,p,rho):
    # q is true trit, g is shared noisy signal. Each source copies g
    # with probability rho, otherwise draws an independent noisy signal.
    C=confusion(p)
    counts=np.array([(a,b,n-a-b) for a in range(n+1) for b in range(n-a+1)])
    L=np.zeros((len(counts),3))
    for i,c in enumerate(counts):
        coef=factorial(n)/np.prod([factorial(int(v)) for v in c])
        for q in range(3):
            for g in range(3):
                probs=(1-rho)*C[q]+rho*np.eye(3)[g]
                L[i,q]+=C[q,g]*coef*np.prod(probs**c)
    assert np.allclose(L.sum(0),1.)
    return counts,L

def acc_for(n,p,rho):
    data=[counts_likelihood(k,float(a),float(b)) for k,a,b in zip(n,p,rho)]
    c0,c1,c2=[d[0] for d in data]; l0,l1,l2=[d[1] for d in data]
    L=l0[:,None,None,:]*l1[None,:,None,:]*l2[None,None,:,:]/3
    # Exact success probability of Bayes-optimal decoder.
    bayes=L.max(axis=-1).sum()
    # Equal vote, ties broken uniformly.
    votes=c0[:,None,None,:]+c1[None,:,None,:]+c2[None,None,:,:]
    ties=votes==votes.max(axis=-1,keepdims=True)
    vote=(L*ties/ties.sum(axis=-1,keepdims=True)).sum()
    return float(bayes),float(vote)

def flat_alloc(p,beta):
    # Sampling individual sources with softmax without replacement.
    w=np.exp(beta*np.array(p)); dist={(0,0,0):1.}
    for _ in range(BUDGET):
        nxt={}
        for n,v in dist.items():
            probs=(N-np.array(n))*w; probs/=probs.sum()
            for j,prob in enumerate(probs):
                m=list(n);m[j]+=1;m=tuple(m)
                nxt[m]=nxt.get(m,0)+v*prob
        dist=nxt
    assert abs(sum(dist.values())-1)<1e-12
    return dist

def evaluate():
    rows=[]
    allocs=[(a,b,BUDGET-a-b) for a in range(BUDGET+1) for b in range(BUDGET-a+1)]
    for env,(p,rho) in ENV.items():
        scores={n:acc_for(n,p,rho) for n in allocs}
        best=max(allocs,key=lambda n:scores[n][0])
        policies={'Flat uniform':flat_alloc(p,0),'Flat selective (beta=12)':flat_alloc(p,12),
                  'Equal group quota':{(2,2,2):1.},'Optimal group allocation':{best:1.}}
        for policy,dist in policies.items():
            expected=np.sum([np.array(scores[n])*v for n,v in dist.items()],axis=0)
            mean=np.sum([np.array(n)*v for n,v in dist.items()],axis=0)
            rows.append(dict(environment=env,policy=policy,bayes_accuracy=expected[0],vote_accuracy=expected[1],queries_group_1=mean[0],queries_group_2=mean[1],queries_group_3=mean[2]))
        print(env, 'optimal allocation:',best)
        for row in rows[-4:]: print(' ',row['policy'],f"Bayes {row['bayes_accuracy']:.4%} Vote {row['vote_accuracy']:.4%}",tuple(round(row[f'queries_group_{i}'],2) for i in range(1,4)))
    path=Path(__file__).with_name('rtm_hierarchical_attention_results.csv')
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

if __name__=='__main__': evaluate()
