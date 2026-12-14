"""RTM exploratory model: can instrumental care be learned from self-maintenance?
Requires Python 3 and numpy. Run: OPENBLAS_NUM_THREADS=1 python rtm_learned_preferences.py
Three bounded ternary reserves (0,1,2 encode -1,0,+1), 3 demand regimes.
A single replenishment action precedes independent demands. Then each depleted
nonself reserve independently causes an extra unit of self depletion with
probability k. No such extra losses for the other reserves. The objective is
supplied; no moral value or free will is inferred. Learners estimate transitions
from stratified independent experimental samples, not from autonomous exploration.
"""
import csv
from pathlib import Path
import numpy as np
from itertools import product
Q=np.array(list(product(range(3),repeat=3)))
D=np.array(list(product(range(2),repeat=3)))
S=np.array([(r,*q) for r in range(3) for q in Q]); N=len(S)
RATES=(.75,.40,.20); SWITCH=.08; GAMMA=.97
SELF=(S[:,2]>0).astype(float)
JOINT=np.all(S[:,1:]>0,axis=1).astype(float)
METRICS=np.column_stack((S[:,1:]>0,JOINT))

def model(kp,kg):
    P=np.zeros((N,3,N))
    for i,(r,*q) in enumerate(S):
        p=np.roll(RATES,r); probs=np.prod(np.where(D,p,1-p),axis=1)
        for a in range(3):
            z=np.array(q); z[a]=min(2,z[a]+1)
            for d,pd in zip(D,probs):
                v=np.maximum(0,z-d); h=(kp*(v[0]==0),kg*(v[2]==0))
                for x,y in product(range(2),repeat=2):
                    ph=(h[0] if x else 1-h[0])*(h[1] if y else 1-h[1]); w=v.copy(); w[1]=max(0,w[1]-x-y)
                    for nr in range(3):
                        P[i,a,nr*27+int(w@[9,3,1])]+=pd*ph*((1-SWITCH) if nr==r else SWITCH/2)
    assert np.allclose(P.sum(-1),1)
    return P

def best(scores):
    win=np.isclose(scores,scores.max(1,keepdims=True),atol=1e-9,rtol=0)
    return win/win.sum(1,keepdims=True)

def plan(P,r):
    g=P@r; v=np.zeros(N)
    for _ in range(2000):
        s=g+GAMMA*(P@v); nv=s.max(1)
        if np.max(abs(nv-v))<1e-10: break
        v=nv
    return best(s)

def evaluate(P,pi):
    T=np.einsum('ia,iaj->ij',pi,P)
    dist=np.ones(N)/N
    for _ in range(10000):
        nxt=dist@T
        if np.max(abs(nxt-dist))<1e-13: break
        dist=nxt
    assert np.max(abs(dist@T-dist))<2e-12
    m=dist@METRICS; a=dist@pi
    return dict(parts=m[0],self=m[1],greater=m[2],joint=m[3],action_parts=a[0],action_self=a[1],action_greater=a[2])

def main():
    rng=np.random.default_rng(20261211); rows=[]
    scenarios={'uncoupled':(0,0),'weak':(.15,.15),'strong':(.65,.65),'parts_dependent':(.85,.05),'greater_dependent':(.05,.85)}
    models={n:model(*v) for n,v in scenarios.items()}
    unc=plan(models['uncoupled'],SELF); old=plan(models['parts_dependent'],SELF)
    q=S[:,1:]; sf=best(np.where(q[:,1:2]<2,np.tile([0,1,0],(N,1)),-q))
    for n,P in models.items():
        policies={'random':np.ones((N,3))/3,'self_first':sf,'uncoupled_policy':unc,'self_oracle':plan(P,SELF),'joint_oracle':plan(P,JOINT)}
        if n=='greater_dependent': policies['outdated_parts_policy']=old
        for label,pi in policies.items(): rows.append(dict(scenario=n,policy=label,samples_per_state_action=0,replicate=0,**evaluate(P,pi)))
        for count in (32,256,2048):
            for rep in range(12):
                counts=np.array([rng.multinomial(count,p/p.sum()) for p in P.reshape(-1,N)]).reshape(P.shape)
                # state outcomes observed; reward derived only from observed self state
                phat=counts/count
                pi=plan(phat,SELF)
                rows.append(dict(scenario=n,policy='learned_self',samples_per_state_action=count,replicate=rep,**evaluate(P,pi)))
    path=Path(__file__).with_name('rtm_learned_preferences_results.csv')
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for n in scenarios:
        print('\n'+n)
        for label,count in [('random',0),('self_first',0),('uncoupled_policy',0),('self_oracle',0),('joint_oracle',0),('outdated_parts_policy',0),('learned_self',32),('learned_self',256),('learned_self',2048)]:
            group=[r for r in rows if r['scenario']==n and r['policy']==label and r['samples_per_state_action']==count]
            if not group: continue
            keys=['parts','self','greater','joint','action_parts','action_self','action_greater']
            print(label,count,' '.join(f'{k}={np.mean([r[k] for r in group]):.4f}' for k in keys))
if __name__=='__main__':main()
