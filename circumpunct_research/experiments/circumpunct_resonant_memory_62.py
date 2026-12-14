"""Experiment 62: bounded associative retrieval, hierarchy and verification.
Run: OPENBLAS_NUM_THREADS=1 python circumpunct_resonant_memory_62.py
Synthetic bipolar memories, no learning agents or external actions.
"""
import numpy as np, json, pathlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from collections import defaultdict
P=pathlib.Path(__file__).parent
D=128; N=24; F=48; G=8
CONDITIONS=['partial_10','partial_25','partial_50','noisy_25','family_only','misleading_50']
METHODS=['nearest','hebbian','projection']

def memories(r):
    fam=r.choice([-1.,1.],(G,F))
    return np.concatenate([np.repeat(fam,3,axis=0),r.choice([-1.,1.],(N,D-F))],axis=1)

def cues(r,M,condition,n=96):
    ids=r.integers(N,size=n); c=M[ids].copy(); mask=np.zeros_like(c,dtype=bool)
    if condition=='family_only':
        mask[:,:F]=True
    else:
        fraction={'partial_10':.1,'partial_25':.25,'partial_50':.5,'noisy_25':.25,'misleading_50':.5}[condition]
        for j in range(n): mask[j,r.choice(D,round(D*fraction),replace=False)]=True
        if condition=='noisy_25':
            for j in range(n):
                observed=np.flatnonzero(mask[j]); c[j,r.choice(observed,round(.25*len(observed)),replace=False)]*=-1
        if condition=='misleading_50':
            # All observed coordinates come from a sibling rather than requested memory.
            other=ids//3*3+(ids%3+r.integers(1,3,size=n))%3
            c=M[other].copy()
    c[~mask]=0
    return ids,c,mask

def recurrent(c,W,steps=16):
    # Damped synchronous recurrent dynamics with a weak persistent cue.
    # Unobserved components start at zero. This is not a guaranteed energy descent.
    x=c.copy()
    for _ in range(steps):
        field=x@W+0.35*c
        x=.5*x+.5*np.tanh(3*field)
    return x

def argmax_margin(scores):
    order=np.argsort(-scores,axis=1,kind='stable'); i=order[:,0]
    return i, scores[np.arange(len(i)),i]-scores[np.arange(len(i)),order[:,1]]

def run(seed,worlds):
    r=np.random.default_rng(seed); stats=defaultdict(list); graph=defaultdict(list); audit=defaultdict(list)
    trace=None
    for w in range(worlds):
        M=memories(r); heb=M.T@M/D; proj=M.T@np.linalg.pinv(M@M.T)@M
        np.fill_diagonal(heb,0); np.fill_diagonal(proj,0)
        # versioned payloads: old observations, current reality, independent verification subset
        old=r.integers(0,8,N); current=old.copy(); changed=r.choice(N,8,replace=False)
        current[changed]=(old[changed]+r.integers(1,8,len(changed)))%8
        verified=r.random(N)<.75
        for cond in CONDITIONS:
            ids,c,mask=cues(r,M,cond)
            direct,margin=argmax_margin(c@M.T)
            for method,W in [('nearest',None),('hebbian',heb),('projection',proj)]:
                x=M[direct] if W is None else recurrent(c,W)
                pick=direct if W is None else argmax_margin(x@M.T)[0]
                decoded=np.where(x>=0,1,-1)
                missing=~mask
                stats[(cond,method)].append([np.mean(pick==ids),np.mean(pick//3==ids//3),np.mean(decoded[missing]==M[ids][missing])])
            # Memory retrieval is separate from claim validation. All old payloads were
            # verified at t0; no t1 verification means abstain, not assert old value.
            confidence=(margin>=4)
            for policy,answer,payload in [('recall_only',np.ones(len(ids),bool),old[direct]),('margin_only',confidence,old[direct]),('verified_current',confidence&verified[direct],current[direct])]:
                correct=(payload==current[ids])&(direct==ids)
                audit[(cond,policy)].append([answer.sum(),(answer&correct).sum(),(answer&~correct).sum(),(answer&(direct!=ids)).sum(),len(ids)])
            # Explicit bidirectional graph: leaf -> family -> superfamily.
            # Starting with a recalled leaf, traverse to parent, then select a target
            # sibling using its partial contextual cue (independent of first cue).
            if cond=='partial_25':
                sibling=ids//3*3+(ids%3+r.integers(1,3,len(ids)))%3
                sc=M[sibling].copy(); sm=np.zeros_like(sc,dtype=bool)
                for j in range(len(ids)): sm[j,r.choice(D,13,replace=False)]=True
                sc[~sm]=0; full=sc@M.T
                group_candidates=direct[:,None]//3*3+np.arange(3)
                local=group_candidates[np.arange(len(ids)),np.argmax(np.take_along_axis(full,group_candidates,axis=1),axis=1)]
                global_pick=argmax_margin(full)[0]
                random_pick=group_candidates[np.arange(len(ids)),r.integers(3,size=len(ids))]
                graph['rates'].append([np.mean(direct//3==ids//3),np.mean(random_pick==sibling),np.mean(local==sibling),np.mean(global_pick==sibling)])
                # Explicit dependency invalidation: 8 family modules and 4 superfamily modules
                # Each family payload is a tuple of its three leaf values. Recompute only affected.
                before=old.reshape(8,3).copy(); after=before.copy(); dirty=np.unique(changed//3)
                after[dirty]=current.reshape(8,3)[dirty]
                super_before=before.reshape(4,6); super_after=super_before.copy(); dirty_super=np.unique(dirty//2)
                super_after[dirty_super]=after.reshape(4,6)[dirty_super]
                graph['correction'].append([int(np.sum(after!=current.reshape(8,3))),int(np.sum(super_after!=current.reshape(4,6))),len(dirty)+len(dirty_super),12,int(np.sum(old!=current))])
                if trace is None:
                    trace={'changed_leaf_ids':changed.tolist(),'verified_current_ids':np.flatnonzero(verified).tolist(),'old':old.tolist(),'current':current.tolist(),'dirty_family_ids':dirty.tolist(),'dirty_superfamily_ids':dirty_super.tolist(),'example_requested':int(ids[0]),'example_recalled':int(direct[0]),'example_observed_bits':np.flatnonzero(mask[0]).tolist()}
    result={'seed':seed,'worlds':worlds,'queries_per_condition_per_world':96,'retrieval':{},'claims':{},'hierarchy':{},'trace':trace}
    for (c,m),v in stats.items(): result['retrieval'].setdefault(c,{})[m]=dict(zip(['exact_id','family','missing_bit_accuracy'],np.mean(v,axis=0).tolist()))
    for (c,m),v in audit.items():
        a,b,e,k,t=np.sum(v,axis=0); result['claims'].setdefault(c,{})[m]={'coverage':a/t,'correct_given_answer':b/a if a else None,'error_given_answer':e/a if a else None,'wrong_key_given_answer':k/a if a else None,'counts':[int(z) for z in [a,b,e,k,t]]}
    result['hierarchy']['rates']=dict(zip(['parent_correct','random_sibling','contextual_sibling','global_sibling'],np.mean(graph['rates'],axis=0).tolist()))
    result['hierarchy']['correction']=dict(zip(['family_errors','superfamily_errors','modules_recomputed','full_recompute','changed_leaves'],np.sum(graph['correction'],axis=0).tolist()))
    return result

if __name__=='__main__':
    runs=[run(621,32),run(6262,16)]
    out={'design':{'dimensions':D,'memories':N,'families':G,'shared_family_bits':F,'iterations':16,'confidence_margin':4,'verification_probability':.75},'primary':runs[0],'replication':runs[1]}
    (P/'circumpunct_resonant_memory_62_results.json').write_text(json.dumps(out,indent=2))
    a=runs[0]; print(json.dumps({k:a[k] for k in ['retrieval','claims','hierarchy']},indent=2))
    fig,axs=plt.subplots(2,2,figsize=(13,9),layout='constrained')
    labels=['10% cue','25% cue','50% cue','25% noisy','Family only','Wrong sibling']; xs=np.arange(len(labels)); width=.25
    for j,m in enumerate(METHODS):
        axs[0,0].bar(xs+(j-1)*width,[100*a['retrieval'][c][m]['exact_id'] for c in CONDITIONS],width,label=m)
        axs[0,1].bar(xs+(j-1)*width,[100*a['retrieval'][c][m]['missing_bit_accuracy'] for c in CONDITIONS],width,label=m)
    for ax,title in zip(axs[0],['Exact memory identification','Completion of missing bits']): ax.set_xticks(xs,labels,rotation=25,ha='right'); ax.set_ylim(0,105); ax.set_ylabel('%'); ax.set_title(title); ax.legend()
    policies=['recall_only','margin_only','verified_current']; cs=['partial_10','partial_25','partial_50','misleading_50']; xx=np.arange(len(cs))
    for j,m in enumerate(policies):
        axs[1,0].bar(xx+(j-1)*width,[100*a['claims'][c][m]['error_given_answer'] if a['claims'][c][m]['error_given_answer'] is not None else 0 for c in cs],width,label=m)
        axs[1,1].bar(xx+(j-1)*width,[100*a['claims'][c][m]['coverage'] for c in cs],width,label=m)
    for ax,title in zip(axs[1],['Wrong claim or wrong identity among answers','Answer coverage']): ax.set_xticks(xx,['10% cue','25% cue','50% cue','Wrong sibling'],rotation=20,ha='right'); ax.set_ylim(0,105); ax.set_ylabel('%'); ax.set_title(title); ax.legend(fontsize=8)
    fig.suptitle('Experiment 62 | Resonant memory and verification (32 synthetic worlds)',fontsize=16)
    fig.savefig(P/'circumpunct_resonant_memory_62.png',dpi=160)
