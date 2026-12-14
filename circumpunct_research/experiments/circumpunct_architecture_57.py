import numpy as np
import json, itertools
from scipy.stats import binom
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path(__file__).parent
X=np.array(list(itertools.product([0,1],repeat=6)),dtype=np.int8)
# All Boolean functions with both inputs essential.
funcs=[]
for code in range(16):
    t=np.array([(code>>i)&1 for i in range(4)])
    if (t[0]!=t[2] or t[1]!=t[3]) and (t[0]!=t[1] or t[2]!=t[3]):
        funcs.append(code)
rules=[(a,b,c) for a,b in itertools.combinations(range(6),2) for c in funcs]
Y=np.array([((c>>(2*X[:,a]+X[:,b]))&1) for a,b,c in rules],dtype=np.int8)
# Fixed downstream nodes and 4 conclusions, with deliberately shared dependence.
B=X[:,2]&X[:,3]; C=X[:,4]^X[:,5]
def descendants(a):
    d=a&B; e=a|C; f=d^e; h=a|d
    return np.array([d,e,f,h])
N=96; BLOCKS=16; CHANGE=8
pvals=np.ones((N+1,N+1))
for wins in range(N+1):
    for losses in range(N+1-wins):
        pvals[wins,losses]=binom.sf(wins-1,wins+losses,.5) if wins+losses else 1
MODES=['fixed','refit','guarded']
SCENARIOS=['stable','changed','discovery_corrupt','shared_corruption','outside_rule_family']

def run(seed,trials):
    rng=np.random.default_rng(seed)
    output={}
    for scenario in SCENARIOS:
        acc=np.zeros((trials,3,BLOCKS)); desc=acc.copy(); changes=acc.copy(); flags=acc.copy(); valacc=acc.copy(); exact=acc.copy()
        for t in range(trials):
            initial=int(rng.integers(len(rules)))
            alternatives=[i for i,r in enumerate(rules) if r[:2]!=rules[initial][:2] and np.mean(Y[i]!=Y[initial])>=.25]
            other=int(rng.choice(alternatives)); current=[initial]*3
            for k in range(BLOCKS):
                late=k>=CHANGE
                if scenario=='changed' and late: truth=Y[other]
                elif scenario=='outside_rule_family' and late: truth=X[:,0]^X[:,1]^X[:,2]
                else: truth=Y[initial]
                train=rng.integers(64,size=N); test=rng.integers(64,size=N)
                yt=truth[train]^(rng.random(N)<.10); yv=truth[test]^(rng.random(N)<.10)
                if late and scenario in ['discovery_corrupt','shared_corruption']: yt=1-yt
                if late and scenario=='shared_corruption': yv=1-yv
                train_score=np.mean(Y[:,train]==yt,axis=1)
                best=np.flatnonzero(train_score==train_score.max())
                # Deterministic tie break, no access to validation data for proposal.
                candidate=int(best[0]); old=current.copy(); current[1]=candidate
                ca=Y[candidate,test]==yv; oa=Y[old[2],test]==yv
                wins=int(np.sum(ca&~oa)); losses=int(np.sum(oa&~ca))
                if ca.mean()>=.80 and (wins-losses)/N>=.05 and pvals[wins,losses]<=.01:
                    current[2]=candidate
                for j,rule in enumerate(current):
                    pred=Y[rule]; acc[t,j,k]=np.mean(pred==truth)
                    desc[t,j,k]=np.mean(descendants(pred)==descendants(truth))
                    changes[t,j,k]=rule!=old[j]
                    valacc[t,j,k]=np.mean(pred[test]==yv)
                    flags[t,j,k]=valacc[t,j,k]<.80
                    exact[t,j,k]=np.array_equal(pred,truth)
        def means(a, sl): return dict(zip(MODES,np.mean(a[:,:,sl],axis=(0,2)).tolist()))
        output[scenario]={'post_accuracy':means(acc,slice(12,None)), 'post_descendant_accuracy':means(desc,slice(12,None)), 'post_exact':means(exact,slice(12,None)), 'post_flag':means(flags,slice(12,None)), 'post_validation_accuracy':means(valacc,slice(12,None)), 'revisions_per_trial':dict(zip(MODES,changes.sum(axis=2).mean(axis=0).tolist())), 'any_revision':dict(zip(MODES,(changes.sum(axis=2)>0).mean(axis=0).tolist())), 'accuracy_curve':dict(zip(MODES,acc.mean(axis=0).tolist())), 'flag_curve':dict(zip(MODES,flags.mean(axis=0).tolist())), 'post_paired_delta_ci':None}
        delta=(acc[:,2,12:]-acc[:,1,12:]).mean(axis=1)
        boot=delta[rng.integers(trials,size=(2000,trials))].mean(axis=1)
        output[scenario]['post_paired_delta_ci']=[float(delta.mean()),*np.quantile(boot,[.025,.975]).tolist()]
    return output

if __name__=='__main__':
    primary=run(5701,256); replication=run(5702,128)
    result={'design':{'rules':len(rules),'essential_boolean_functions':funcs,'inputs':6,'states':64,'blocks':BLOCKS,'change_block_zero_index':CHANGE,'discovery_per_block':N,'validation_per_block':N,'random_label_error':.1,'guard_min_validation_accuracy':.8,'guard_min_improvement':.05,'guard_max_paired_sign_p':.01,'primary_trials_per_scenario':256,'replication_trials_per_scenario':128,'evaluation':'exact noise-free uniform truth table, last four blocks; validation cases independently sampled with replacement; same known candidate family for all methods'},'primary':primary,'replication':replication}
    (OUT/'circumpunct_architecture_57_results.json').write_text(json.dumps(result,indent=2))
    fig,axes=plt.subplots(2,3,figsize=(14,8),layout='constrained'); labels=['Stable rules','Actual rule change','Corrupted discovery','Shared feedback corruption','Outside rule family']
    for ax,scenario,label in zip(axes.flat,SCENARIOS,labels):
        for mode in MODES: ax.plot(np.arange(1,17),np.array(primary[scenario]['accuracy_curve'][mode])*100,label=mode)
        ax.axvline(8.5,ls=':',color='gray'); ax.set(title=label,ylim=(-3,103),xlabel='Evidence block',ylabel='True rule accuracy (%)'); ax.grid(alpha=.2)
    ax=axes.flat[-1]; xx=np.arange(5); w=.25
    for i,mode in enumerate(MODES): ax.bar(xx+(i-1)*w,[primary[s]['post_flag'][mode]*100 for s in SCENARIOS],w,label=mode)
    ax.set_xticks(xx,['Stable','Changed','Discovery\ncorrupt','Shared\ncorrupt','Outside\nfamily'],rotation=15); ax.set(ylabel='Unresolved blocks (%)',title='Validation warning: final four blocks',ylim=(0,105)); ax.legend(); axes[0,0].legend(loc='lower left'); fig.suptitle('Experiment 57 | Rule revision with independent validation',fontsize=17); fig.savefig(OUT/'circumpunct_architecture_57.png',dpi=155); plt.close(fig)
    for s in SCENARIOS:
        v=primary[s]; print(s, '\n acc',v['post_accuracy'],'\n desc',v['post_descendant_accuracy'],'\n exact',v['post_exact'],'\n flags',v['post_flag'],'\n revisions',v['revisions_per_trial'],'\n any',v['any_revision'],'\n CI',v['post_paired_delta_ci'],'\n replication',replication[s]['post_accuracy'])
