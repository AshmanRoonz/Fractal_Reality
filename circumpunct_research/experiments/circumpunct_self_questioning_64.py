"""Experiment 64: bounded self-generated questions, no deceptive agents.
Run: python circumpunct_self_questioning_64.py
Each query is a read-only observation of a synthetic pairwise relation.
"""
import numpy as np, json, pathlib, hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=pathlib.Path(__file__).parent
N=24; BUDGET=24; E=np.array([(i,j) for i in range(N) for j in range(i+1,N)]); U,V=E.T; M=len(E)
IDX={tuple(e):i for i,e in enumerate(E)}
METHODS=['passive','random','resonance','gap_only','self_questioning','self_questioning_repeat']
CONDS=['clean','noisy','nontransitive']

def world(seed,cond):
    r=np.random.default_rng(seed); lab=r.integers(0,2,N); truth=lab[U]^lab[V]; perm=r.permutation(N)
    seed_edges=[]
    for group in perm.reshape(6,4):
        for a,b in zip(group[:-1],group[1:]): seed_edges.append(IDX[tuple(sorted((a,b)))])
    rest=np.setdiff1d(np.arange(M),seed_edges)
    if cond=='nontransitive': truth[r.choice(rest,32,replace=False)]^=1
    # Context tags independent of truth; shared tags make some pairs resonate.
    emb=r.normal(size=(N,12)); emb/=np.linalg.norm(emb,axis=1,keepdims=True)
    vec=emb[U]+emb[V]; vec/=np.maximum(np.linalg.norm(vec,axis=1,keepdims=True),1e-12)
    claims=np.full((M,2),-1,dtype=int)
    ids=r.choice(rest,100,replace=False); claims[ids,0]=truth[ids]^(r.random(100)<.25)
    ids2=r.choice(ids,36,replace=False); claims[ids2,1]=truth[ids2]^(r.random(36)<.25)
    err=r.random((M,3))<(.08 if cond=='noisy' else 0.)
    reads=truth[:,None]^err
    return truth,seed_edges,vec,claims,reads

def infer(verified):
    adj=[[] for _ in range(N)]
    for k,val in verified.items():
        a,b=E[k]; adj[a].append((b,val)); adj[b].append((a,val))
    comp=np.full(N,-1); lab=np.zeros(N,dtype=int); sizes=[]; bad=[]
    for a in range(N):
        if comp[a]>=0: continue
        c=len(sizes); comp[a]=c; stack=[a]; count=0; conflict=False
        while stack:
            u=stack.pop(); count+=1
            for v,val in adj[u]:
                want=lab[u]^val
                if comp[v]<0: comp[v]=c; lab[v]=want; stack.append(v)
                elif lab[v]!=want: conflict=True
        sizes.append(count); bad.append(conflict)
    sizes=np.array(sizes); bad=np.array(bad); same=comp[U]==comp[V]
    known=same & ~bad[comp[U]]; pred=np.where(known,lab[U]^lab[V],-1)
    return comp,sizes,bad,pred

def metrics(pred,truth,bad):
    known=pred>=0; correct=(pred==truth)&known; wrong=known&~correct
    return [float(correct.mean()),float(known.mean()),float(wrong.mean()),float(wrong.sum()/max(1,known.sum())),int(bad.sum())]

def run(seed,cond,method,trace=False):
    truth,initial,vec,claims,reads=world(seed,cond); r=np.random.default_rng(seed+9381)
    verified={k:int(truth[k]) for k in initial}; asked=set(initial); ctx=vec[initial[0]].copy(); history=[]; curve=[]; reasons={}
    comp,sizes,bad,pred=infer(verified); curve.append(metrics(pred,truth,bad))
    spent=0; cost=3 if method.endswith('repeat') else 1
    while spent<BUDGET:
        if method=='passive': curve.extend([curve[-1]]*(BUDGET-spent)); break
        # Questions are generated from missing inferred links, disagreement between
        # memories, or a conflict between an old memory and the present model.
        gap=comp[U]!=comp[V]; gain=np.where(gap,sizes[comp[U]]*sizes[comp[V]],0)
        gain=gain/max(1,gain.max()); present=claims>=0
        memory_conflict=present.all(axis=1)&(claims[:,0]!=claims[:,1])
        stale=np.any(present&(claims!=pred[:,None]),axis=1)&(pred>=0)
        contradiction=memory_conflict|stale
        resonance=(vec@ctx+1)/2
        if method=='random': score=r.random(M)
        elif method=='resonance': score=resonance
        elif method=='gap_only': score=3*gain+r.random(M)*.01
        else: score=3*gain+.65*contradiction+.12*resonance+.01*r.random(M)
        score[list(asked)]=-np.inf; k=int(np.argmax(score)); asked.add(k)
        reason='gap+contradiction' if gap[k] and contradiction[k] else 'gap' if gap[k] else 'contradiction' if contradiction[k] else 'open audit'
        reasons[reason]=reasons.get(reason,0)+1
        votes=reads[k,:cost]; val=int(votes.sum()>cost/2); verified[k]=val
        a,b=map(int,E[k]); ctx=.35*ctx+.65*vec[k]; ctx/=np.linalg.norm(ctx)
        old=curve[-1]; comp,sizes,bad,pred=infer(verified); new=metrics(pred,truth,bad)
        curve.extend([old]*(cost-1)+[new]); spent+=cost
        if trace:
            record={'step':spent,'question':f'Do entities {a} and {b} have the same hidden binary property?', 'origin':reason,'memory_claims':claims[k].tolist(),'observations':votes.tolist(),'accepted_relation':val,'correct_fraction':new[0],'coverage':new[1],'conflicted_components':new[4]}
            record['previous_hash']=history[-1]['hash'] if history else 'GENESIS'; record['hash']=hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest(); history.append(record)
    return np.array(curve),reasons,history

def main():
    results={'design':{'entities':N,'relations':M,'initial_verified':18,'budget':BUDGET,'metric_order':['correct_fraction_all','coverage','wrong_fraction_all','error_among_answers','conflicted_components'],'notes':'Seed observations accurate; noisy queries independent 8% bit flips; nontransitive flips 32 fixed nonseed relations. Repeated method uses three observations per question, charged individually.'},'runs':{}}
    for label,start,n in [('primary',64000,128),('replication',74000,64)]:
        results['runs'][label]={}
        for cond in CONDS:
            results['runs'][label][cond]={}
            for method in METHODS:
                arr=[]; rs={}
                for seed in range(start,start+n):
                    c,reasons,_=run(seed,cond,method); arr.append(c)
                    for k,v in reasons.items(): rs[k]=rs.get(k,0)+v
                a=np.array(arr); avg=a.mean(axis=0); final=a[:,-1,:]
                results['runs'][label][cond][method]={'n':n,'mean_curve':avg.tolist(),'reason_counts':rs,'perfect_final_trials':int((final[:,0]==1).sum()),'any_error_final_trials':int((final[:,2]>0).sum()),'conflict_final_trials':int((final[:,4]>0).sum()),'mean_error_answered_pooled':float(final[:,2].sum()/max(1e-12,final[:,1].sum()))}
    trace=run(64000,'clean','self_questioning',True)[2]
    (P/'circumpunct_self_questioning_64_trace.json').write_text(json.dumps(trace,indent=2))
    (P/'circumpunct_self_questioning_64_results.json').write_text(json.dumps(results,indent=2))
    fig,axs=plt.subplots(1,3,figsize=(14,4.6),layout='constrained')
    labels={'passive':'Passive','random':'Random','resonance':'Resonance','gap_only':'Gap only','self_questioning':'Gap + contradiction','self_questioning_repeat':'Gap + contradiction, 3 reads'}
    for ax,cond in zip(axs,CONDS):
        for method in METHODS:
            d=results['runs']['primary'][cond][method]; a=np.array(d['mean_curve']); ax.plot(np.arange(BUDGET+1),100*a[:,0],label=labels[method],linewidth=1.8)
        ax.set(title=cond.capitalize(),xlabel='Observation budget used',ylim=(0,102)); ax.grid(alpha=.25)
    axs[0].set_ylabel('Correct relations (% of all 276)'); axs[-1].legend(fontsize=8,loc='lower right'); fig.suptitle('Experiment 64 | Self-generated inquiry under a shared observation budget'); fig.savefig(P/'circumpunct_self_questioning_64.png',dpi=170)
    for label,rr in results['runs'].items():
        for cond,methods in rr.items():
            print(label,cond)
            for m,d in methods.items():
                a=np.array(d['mean_curve']); print(m,'correct@6,12,24',np.round(a[[6,12,24],0]*100,2),'coverage',round(a[-1,1]*100,2),'wrong all',round(a[-1,2]*100,2),'error answered pooled',round(d['mean_error_answered_pooled']*100,2),'perfect',d['perfect_final_trials'],'conflicts',d['conflict_final_trials'])
    print('trace',[(x['step'],x['origin'],round(x['correct_fraction'],3)) for x in trace[:10]])
if __name__=='__main__': main()
