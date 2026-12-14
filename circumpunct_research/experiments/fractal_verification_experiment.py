"""Experiment 15: equal-budget verification under correlated errors.
Five readings; a flip requires >=4 opposing votes. Sources fail independently
unless a global common-mode failure forces every reading to repeat consensus.
A second stress test forces failed sources to report the wrong truth instead.
Exact probability via convolution; Monte Carlo independently verifies it.
"""
from math import comb
import numpy as np
ARCH={'centralized':(5,), 'partial':(2,2,1), 'distributed':(1,1,1,1,1)}
P=.8; N=200_000; SEED=152026

def exact(groups, p=.8, b=.3, global_b=0., majority_correct=False, threshold=4, failure='consensus'):
    q=1-p if majority_correct else p # opposition probability in functioning source
    fail_opp = int(majority_correct) if failure=='wrong' else 0
    dist=np.array([1.])
    for m in groups:
        d=np.array([comb(m,k)*q**k*(1-q)**(m-k) for k in range(m+1)])*(1-b)
        d[m*fail_opp]+=b
        dist=np.convolve(dist,d)
    return (1-global_b)*dist[threshold:].sum() # global failure repeats consensus

def simulate(groups,p=.8,b=.3,global_b=0.,majority_correct=False,threshold=4,failure='consensus',seed=SEED):
    rng=np.random.default_rng(seed)
    q=1-p if majority_correct else p
    votes=np.zeros(N,dtype=int)
    fail_opp=int(majority_correct) if failure=='wrong' else 0
    for m in groups:
        good=rng.binomial(m,q,N)
        fail=rng.random(N)<b
        votes+=np.where(fail,m*fail_opp,good)
    votes[rng.random(N)<global_b]=0
    return np.mean(votes>=threshold)

if __name__=='__main__':
    maxerr=0.; count=0
    for failure,global_b in [('consensus',0.),('consensus',.3),('wrong',0.)]:
        print('\nFailure type:',failure,'global common failure:',global_b)
        for b in (0.,.1,.3,.6,1.):
            for name,g in ARCH.items():
                vals=[]
                for correct in (False,True):
                    e=exact(g,b=b,global_b=global_b,majority_correct=correct,failure=failure)
                    s=simulate(g,b=b,global_b=global_b,majority_correct=correct,failure=failure,seed=SEED+count)
                    maxerr=max(maxerr,abs(e-s)); count+=1
                    vals.append((100*e,100*s))
                print(f'{b:.1f} {name:12s} true correction {vals[0][0]:8.4f} / {vals[0][1]:8.4f}; false flip {vals[1][0]:8.4f} / {vals[1][1]:8.4f}')
    print('\nScenarios',count*N,'max absolute Monte Carlo deviation',maxerr)
    print('\nThreshold tradeoff, 30% local consensus-copy failure')
    for k in (3,4,5):
        for name,g in ARCH.items():
            print(k,name,exact(g,threshold=k),exact(g,threshold=k,majority_correct=True))
