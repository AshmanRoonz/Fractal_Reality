"""Experiment 88: bounded Boolean grammar induction and grounded code alignment.
Run with Python 3 + numpy. Outputs JSON next to script. No external services.
"""
import itertools as it, json
from pathlib import Path
import numpy as np
OUT=Path(__file__).resolve().parent
X=np.array(list(it.product([0,1],repeat=4)),dtype=int); FULL=(1<<len(X))-1

def mask(x): return sum(int(v)<<i for i,v in enumerate(x))
def vals(m): return np.array([(m>>i)&1 for i in range(16)])

def grammar(maxcost=4):
    # Minimum operator cost, canonical truth table; no task-specific rules.
    seen={0:(0,'0'),FULL:(0,'1')}; seen.update({mask(X[:,i]):(0,chr(65+i)) for i in range(4)})
    levels=[list(seen)]
    for c in range(1,maxcost+1):
        new={}
        def add(m,s):
            if m not in seen and m not in new:new[m]=(c,s)
        for m in levels[c-1]:add(FULL^m,'!'+seen[m][1])
        for l in range(c):
            r=c-1-l
            for a in levels[l]:
                for b in levels[r]:
                    for op,m in [('&',a&b),('|',a|b),('^',a^b)]:add(m,'('+seen[a][1]+op+seen[b][1]+')')
        seen.update(new); levels.append(list(new))
    return seen
G=grammar(); GM=np.array(list(G)); Y=np.stack([vals(m) for m in GM]); COST=np.array([G[m][0] for m in GM]); A,B,C,D=X.T
TASKS={'negation':1-A,'implication':(1-A)|B,'conditional_flip':A^B,'nested':(A&B)|((1-C)&D),'gated_xor':(A^B)&C,'three_way':A^B^D}

def trial(seed):
    rng=np.random.default_rng(seed); out={}
    for noise in [0,1]:
        rs=[]
        for name,y in TASKS.items():
            train=rng.choice(16,10,replace=False); test=np.setdiff1d(np.arange(16),train); obs=y[train].copy()
            if noise:obs[rng.integers(len(obs))]^=1
            row={'task':name}
            # nearest exemplar baseline, ties averaged and resolved to zero
            dist=(X[test,None,:]!=X[None,train,:]).sum(2); nearest=dist==dist.min(1,keepdims=True); p=(nearest@obs*2>nearest.sum(1)).astype(int)
            row['nearest']=float(np.mean(p==y[test]))
            for label,maxc in [('shallow',1),('recursive',4)]:
                ix=np.flatnonzero(COST<=maxc); err=(Y[ix][:,train]!=obs).sum(1); minerr=err.min(); ix=ix[err==minerr]; ix=ix[COST[ix]==COST[ix].min()]; vote=Y[ix][:,test].mean(0); p=(vote>.5).astype(int)
                row[label]=float(np.mean(p==y[test])); row[label+'_exact']=float(np.all(p==y[test])); row[label+'_ambiguous']=float(np.mean((vote>0)&(vote<1))); row[label+'_certain_wrong']=float(np.mean(((vote==0)|(vote==1))&(p!=y[test])));row[label+'_fit_error']=int(minerr)
            rs.append(row)
        out['clean' if not noise else 'one_error']=rs
    # Update only B, not A/C/D. Candidate flips: none, global, one literal.
    guards=np.vstack([np.zeros(16,int),np.ones(16,int),X.T,1-X.T]); actual=2 # A
    corr={}
    for method in ['global','random','active']:
        candidates=np.arange(2 if method=='global' else len(guards)); available=list(range(16)); history=[]
        for n in range(4):
            if method=='active':
                ps=guards[candidates][:,available].mean(0); idx=int(np.argmax(ps*(1-ps))); i=available[idx]
            else:i=int(rng.choice(available))
            available.remove(i); history.append(i)
            if method!='global':candidates=candidates[guards[candidates,i]==guards[actual,i]]
        if method=='global':
            errs=(guards[:2,history]!=guards[actual,history]).sum(1); candidates=np.flatnonzero(errs==errs.min())
        vote=guards[candidates].mean(0);pred=(vote>.5).astype(int); held=np.array(available)
        corr[method]={'accuracy':float(np.mean(pred[held]==guards[actual,held])),'unique':float(len(candidates)==1 and candidates[0]==actual),'remaining':len(candidates)}
    out['correction']=corr
    # Shared episodes; private symbol positions and polarities randomly assigned.
    # Relative mappings range over permutations and bit inversions.
    p1=rng.permutation(4);p2=rng.permutation(4);f1=rng.integers(0,2,4);f2=rng.integers(0,2,4)
    codes1=X[:,p1]^f1;codes2=X[:,p2]^f2
    hypotheses=np.stack([codes1[:,p]^np.array(f) for p in it.permutations(range(4)) for f in it.product([0,1],repeat=4)])
    comm={}
    for method in ['random','active']:
        cand=np.arange(len(hypotheses));available=list(range(16));hist=[]; results=[]
        for n in range(5):
            if n:
                if method=='active':
                    # Information gain over possible output words.
                    h=hypotheses[cand][:,available]@np.array([8,4,2,1]); scores=[]
                    for col in h.T:
                        counts=np.bincount(col,minlength=16);p=counts[counts>0]/len(cand);scores.append(-sum(p*np.log2(p)))
                    i=available[int(np.argmax(scores))]
                else:i=int(rng.choice(available))
                available.remove(i);hist.append(i);cand=cand[np.all(hypotheses[cand,i]==codes2[i],axis=1)]
            # Choose a mapping uniformly in expectation, not using the true mapping.
            acc=np.mean(np.all(hypotheses[cand][:,available]==codes2[None,available,:],axis=2))
            results.append({'accuracy':float(acc),'unique':float(len(cand)==1),'remaining':len(cand)})
        comm[method]=results
    out['communication']=comm
    return out

def aggregate(rows):
    out={}
    for k in ['clean','one_error']:
        out[k]={m:float(np.mean([z[m] for r in rows for z in r[k]])) for m in rows[0][k][0] if m!='task'}
        out[k]['by_task']={name:{m:float(np.mean([z[m] for r in rows for z in r[k] if z['task']==name])) for m in ['nearest','shallow','recursive','recursive_exact','recursive_ambiguous']} for name in TASKS}
    out['correction']={m:{k:float(np.mean([r['correction'][m][k] for r in rows])) for k in rows[0]['correction'][m]} for m in rows[0]['correction']}
    out['communication']={m:[{k:float(np.mean([r['communication'][m][i][k] for r in rows])) for k in rows[0]['communication'][m][i]} for i in range(5)] for m in rows[0]['communication']}
    return out
if __name__=='__main__':
    primary=[trial(i) for i in range(64)]; replication=[trial(i) for i in range(1000,1032)]
    result={'grammar_size':len(G),'shallow_size':int((COST<=1).sum()),'primary':aggregate(primary),'replication':aggregate(replication),'primary_trials':primary,'replication_trials':replication}
    (OUT/'circumpunct_grammar_88_results.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if not k.endswith('_trials')},indent=2))
