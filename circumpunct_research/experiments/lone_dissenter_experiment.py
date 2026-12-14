"""Experiment 14: binary truth, dissent and imperfect evidence.
All cases are equally weighted stress tests, not empirical prevalence estimates.
Five evidence observations per audit; reverse only with >=4 opposing votes.
A common-mode failure makes all five observations agree with the initial majority.
"""
import numpy as np
from math import comb

N=100_000
SEED=142026
CASES=('correct consensus','accurate lone dissenter','mistaken lone dissenter','collective delusion')
MAJORITY_CORRECT=np.array([True,False,True,False])
DISSENT=np.array([False,True,True,False])
METHODS=('majority','automatic dissent','dissent audit','random audit','hybrid audit')

def exact(p=.8, common_failure=0., threshold=4):
    true_support=sum(comb(5,k)*p**k*(1-p)**(5-k) for k in range(threshold,6))
    false_support=sum(comb(5,k)*(1-p)**k*p**(5-k) for k in range(threshold,6))
    # failure guarantees no evidence against the majority
    flip=np.where(MAJORITY_CORRECT,false_support,true_support)*(1-common_failure)
    base=MAJORITY_CORRECT.astype(float)
    audits=np.array([np.zeros(4),np.zeros(4),DISSENT.astype(float),np.full(4,.55),np.where(DISSENT,1.,.1)])
    accuracy=base[None,:]+audits*flip[None,:]*(1-2*base[None,:])
    accuracy[1]=np.logical_xor(MAJORITY_CORRECT,DISSENT)
    return accuracy,audits

def simulate(p=.8,common_failure=0.,threshold=4,seed=SEED):
    rng=np.random.default_rng(seed)
    truth=rng.integers(0,2,(4,N),dtype=np.int8)
    majority=np.where(MAJORITY_CORRECT[:,None],truth,1-truth)
    readings=np.where(rng.random((4,N,5))<p,truth[:,:,None],1-truth[:,:,None])
    failed=rng.random((4,N))<common_failure
    readings=np.where(failed[:,:,None],majority[:,:,None],readings)
    flip=(readings!=majority[:,:,None]).sum(axis=2)>=threshold
    random_draw=rng.random((4,N))
    audit_masks=[np.zeros((4,N),bool),np.zeros((4,N),bool),np.broadcast_to(DISSENT[:,None],(4,N)),random_draw<.55, DISSENT[:,None]|(random_draw<.1)]
    out=[]; rates=[]
    for i,mask in enumerate(audit_masks):
        change=np.broadcast_to(DISSENT[:,None],(4,N)) if i==1 else mask&flip
        decision=np.where(change,1-majority,majority)
        out.append((decision==truth).mean(axis=1)); rates.append(mask.mean())
    return np.array(out),np.array(rates)

if __name__=='__main__':
    for b in (0.,.3,1.):
        simulated,rates=simulate(common_failure=b)
        theoretical,_=exact(common_failure=b)
        print(f'common failure={b:.1f}; accuracy percent (4 cases, overall); audit percent')
        for name,row,rate in zip(METHODS,simulated,rates):
            print(f'{name:18s}',np.round(row*100,3),round(row.mean()*100,3),round(rate*100,3))
        print('max absolute simulation versus exact difference:',np.abs(simulated-theoretical).max())
    print('\nThreshold tradeoff, independent evidence')
    for t in (3,4,5):
        a,_=exact(threshold=t)
        print(t,'true dissent corrected:',a[2,1],'false dissent accepted:',1-a[2,2])
    print('\nAccuracy versus verifier reliability (hybrid):')
    for p in (.5,.6,.7,.8,.9,1.):
        a,_=exact(p=p)
        print(p, a[4],a[4].mean())
