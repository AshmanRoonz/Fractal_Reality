"""Active prerequisite discovery in a finite Boolean world. No deceptive agents."""
import itertools, json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent
X=np.array(list(itertools.product([0,1],repeat=8)),dtype=bool).T
OPS=[np.logical_and,np.logical_or,np.logical_xor]
N=256

def pool(env):
    rows=[*env,*[~v for v in env]]
    for a,b in itertools.combinations(env,2): rows.extend(op(a,b) for op in OPS)
    return np.array(rows)

def mi(pair,y,idx):
    code=2*X[pair[0],idx].astype(int)+X[pair[1],idx]
    joint=np.bincount(2*code+y.astype(int),minlength=8).reshape(4,2).astype(float)
    joint/=joint.sum(); expected=joint.sum(1)[:,None]*joint.sum(0)[None,:]
    valid=joint>0
    return float(np.sum(joint[valid]*np.log2(joint[valid]/expected[valid])))

def observations(y,rng,n,noise):
    idx=rng.integers(N,size=n); return idx,y[idx]^(rng.random(n)<noise)

def fit(mat,train,val,threshold):
    idx,y=train; vi,vy=val
    k=int(np.argmin(np.count_nonzero(mat[:,idx]!=y,axis=1)))
    pred=mat[k]; score=float(np.mean(pred[vi]==vy))
    return pred,score,score>=threshold

def trial(seed,mode,noise,budget=4,strong=False):
    rng=np.random.default_rng(seed)
    perm=rng.permutation(8); relevant=[tuple(sorted(perm[:2])),tuple(sorted(perm[2:4]))]
    other=[p for p in itertools.combinations(range(8),2) if p not in relevant]
    distractors=[other[i] for i in rng.choice(len(other),6,replace=False)]
    pairs=relevant+distractors; rng.shuffle(pairs)
    rel=[pairs.index(p) for p in relevant]
    ops=rng.integers(3,size=8)
    if mode=='parity': ops[rel]=2; top=2
    else: top=int(rng.integers(2))
    channels=np.array([OPS[o](X[a],X[b]) for (a,b),o in zip(pairs,ops)])
    target=OPS[top](channels[rel[0]],channels[rel[1]])
    tr=observations(target,rng,128,noise)
    vals=[observations(target,rng,512 if strong else 128,noise) for _ in range(9)]
    aux=[(observations(y,rng,96,noise),observations(y,rng,512 if strong else 96,noise)) for y in channels]
    threshold=(1.0 if noise==0 else .92) if strong else (.95 if noise==0 else .88)
    scores=[mi(p,tr[1],tr[0]) for p in pairs]
    orders={'guided':list(np.argsort(-np.array(scores),kind='stable')),'random':list(rng.permutation(8)), 'exhaustive':list(np.argsort(-np.array(scores),kind='stable')),'passive':[]}
    results={}
    for name,order in orders.items():
        env=list(X); learned=[]; queried=[]; scores_hist=[]
        for stage in range(1+(8 if name=='exhaustive' else budget if name!='passive' else 0)):
            pred,score,accepted=fit(pool(env),tr,vals[stage],threshold)
            scores_hist.append(score)
            if accepted or stage==len(order) or (name!='exhaustive' and stage==budget): break
            k=int(order[stage]); queried.append(k)
            mat=pool([X[i] for i in pairs[k]])
            p,sc,ok=fit(mat,*aux[k],threshold)
            if ok: env.append(p); learned.append(k)
        exact=bool(np.array_equal(pred,target))
        results[name]=dict(accepted=bool(accepted),exact=exact,accuracy=float(np.mean(pred==target)),queries=len(queried),relevant_found=len(set(learned)&set(rel)),false_accept=bool(accepted and not exact),solved=bool(accepted and exact),scores=scores_hist)
    return results

def run():
    cases=[('structured_clean','structured',0),('structured_noise','structured',.05),('parity_clean','parity',0)]
    out={}
    for label,mode,noise in cases:
        for seed in [5901,5902]:
            rec=[trial(seed*10000+i,mode,noise) for i in range(256)]
            summary={}
            for name in rec[0]:
                rr=[r[name] for r in rec]; summary[name]={k:float(np.mean([r[k] for r in rr])) for k in ('accepted','exact','accuracy','queries','relevant_found','false_accept','solved')}
                summary[name]['abstained']=1-summary[name]['accepted']
            out[f'{label}_{seed}']=dict(summary=summary,raw=rec)
            print(label,seed,json.dumps(summary),flush=True)
    for label,mode,noise in cases:
        for seed in [5901,5902]:
            rec=[trial(seed*10000+i,mode,noise,strong=True) for i in range(128)]
            summary={}
            for name in rec[0]:
                rr=[r[name] for r in rec]; summary[name]={k:float(np.mean([r[k] for r in rr])) for k in ('accepted','exact','accuracy','queries','relevant_found','false_accept','solved')}
                summary[name]['abstained']=1-summary[name]['accepted']
            out[f'{label}_{seed}_strong']=dict(summary=summary,raw=rec)
            print(label,seed,'strong',json.dumps(summary),flush=True)
    (P/'circumpunct_curiosity_59_results.json').write_text(json.dumps(out,indent=2))
    fig,axs=plt.subplots(1,2,figsize=(11,4.6),layout='constrained')
    methods=['passive','random','guided','exhaustive']; pos=np.arange(3); w=.19
    for j,m in enumerate(methods):
        for ax,key in zip(axs,['solved','false_accept']):
            v=[100*np.mean([out[f'{label}_{s}']['summary'][m][key] for s in (5901,5902)]) for label,_,_ in cases]
            ax.bar(pos+(j-1.5)*w,v,w,label=m)
    for ax,title in zip(axs,['Accepted and exactly correct','Accepted but incorrect']):
        ax.set(xticks=pos,xticklabels=['Structured\nclean','Structured\n5% noise','Parity\nclean'],ylabel='Trials (%)',ylim=(0,105),title=title); ax.legend(); ax.grid(axis='y',alpha=.2)
    fig.suptitle('Experiment 59 | Active prerequisite discovery'); fig.savefig(P/'circumpunct_curiosity_59.png',dpi=170)
if __name__=='__main__':run()
