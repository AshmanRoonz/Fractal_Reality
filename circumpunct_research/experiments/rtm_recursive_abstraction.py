"""Finite ternary compositional law learning. Python 3 + NumPy.
Symbols 0,1,2 encode residues mod 3 (2 represents -1).
All candidate laws are generated before training; no hidden grouping is supplied to learner.
"""
import itertools, csv
from pathlib import Path
import numpy as np

X = np.array(list(itertools.product(range(3), repeat=4)), dtype=np.int8)
OPS = np.array(list(itertools.product(range(3), repeat=9)), dtype=np.int8)
GROUPS = [(0,1,2,3),(0,2,1,3),(0,3,1,2)]

def laws(group):
    a,b,c,d = group
    left = OPS[:, 3*X[:,a]+X[:,b]]
    right = OPS[:,3*X[:,c]+X[:,d]]
    return np.take_along_axis(OPS,3*left+right,axis=1)

def mixed_law(rng, group):
    a,b,c,d=group
    f,g,h=OPS[rng.integers(len(OPS),size=3)]
    return h[3*f[3*X[:,a]+X[:,b]]+g[3*X[:,c]+X[:,d]]]

def predict(candidates, scores, test, noise):
    if noise == 0:
        best=scores.max()
        if best != 0:
            return None, False
        selected=candidates[scores==best][:,test]
        counts=np.stack([(selected==k).sum(axis=0) for k in range(3)],axis=1)
    else:
        # uniform prior over distinct output tables; independent symmetric noise
        weights=np.exp((scores-scores.max())*np.log((1-noise)/(noise/2)))
        selected=candidates[:,test]
        counts=np.stack([weights @ (selected==k) for k in range(3)],axis=1)
    probs=counts/counts.sum(axis=1,keepdims=True)
    return probs, True

def run(trials=20,seed=8672):
    rng=np.random.default_rng(seed)
    raw=[laws(g) for g in GROUPS]
    tables=[np.unique(t,axis=0) for t in raw]
    family=np.unique(np.concatenate(tables,axis=0),axis=0)
    print('group laws',*[len(t) for t in tables], 'union',len(family),flush=True)
    print('flat laws',3**81,flush=True)
    output=[]
    for env in ['shared','different_operations','random_table']:
      for noise in [0.,.10]:
        for trial in range(trials):
          group=int(rng.integers(3))
          if env=='shared':
              true=raw[group][int(rng.integers(len(OPS)))]
          elif env=='different_operations': true=mixed_law(rng,GROUPS[group])
          else: true=rng.integers(3,size=81,dtype=np.int8)
          order=rng.permutation(81); observed=true[order[:48]].copy()
          bad=rng.random(48)<noise
          observed[bad]=(observed[bad]+rng.integers(1,3,size=bad.sum()))%3
          # Under the noise model, each exact match contributes one log-likelihood increment.
          for name, candidates in [('recursive_unknown',family),('correct_group_oracle',tables[group])]:
            match=(candidates[:,order[:48]]==observed).astype(np.int16)
            scores=np.cumsum(match,axis=1,dtype=np.int16)
            if noise==0: scores-=np.arange(1,49,dtype=np.int16)
            for n in [6,12,24,48]:
              test=order[n:]
              probs,accepted=predict(candidates,scores[:,n-1],test,noise)
              if not accepted:
                  # Reject the compositional grammar and return uninformed flat predictions.
                  probs=np.full((len(test),3),1/3)
              # Expected MAP accuracy with uniform tie-breaking.
              top=np.isclose(probs,probs.max(axis=1,keepdims=True),rtol=1e-10,atol=1e-12)
              acc=np.mean(top[np.arange(len(test)),true[test]]/top.sum(axis=1))
              logloss=-np.mean(np.log2(np.maximum(probs[np.arange(len(test)),true[test]],1e-15)))
              output.append([env,noise,trial,n,name,acc,accepted,logloss])
          for n in [6,12,24,48]:
              output.append([env,noise,trial,n,'flat_lookup',1/3,True,np.log2(3)])
        print('finished',env,noise,flush=True)
    path=Path(__file__).with_name('rtm_recursive_abstraction_results.csv')
    with path.open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['world','noise','trial','observations','model','heldout_accuracy','accepted','heldout_logloss_bits']);w.writerows(output)
    for env in ['shared','different_operations','random_table']:
      for noise in [0.,.10]:
        for n in [6,12,24,48]:
          rows=[r for r in output if r[0]==env and r[1]==noise and r[3]==n and r[4]=='recursive_unknown']
          print(env,noise,n, 'accuracy',round(100*np.mean([r[5] for r in rows]),2),'accepted',round(100*np.mean([r[6] for r in rows]),2))
    return output

if __name__=='__main__': run()
