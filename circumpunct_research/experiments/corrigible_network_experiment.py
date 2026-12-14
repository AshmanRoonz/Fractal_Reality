"""Experiment 18: synthetic three-group verification network.
Python 3 + NumPy. Run: python corrigible_network_experiment.py
One external audit per five observations for all strategies. Audit labels are noisy.
The hidden truth is used only in generating observations and scoring predictions.
"""
import numpy as np
N,T,B=1200,600,5
SEED=1804

def generate(scenario):
    rng=np.random.default_rng(SEED)
    truth=rng.choice([-1,1],size=(N,T))
    p=np.empty((T,3,3)); p[:300]=np.array([[.87,.84,.80],[.75,.72,.70],[.60,.62,.65]])
    p[300:]=np.array([[.52,.50,.48],[.75,.72,.70],[.89,.86,.83]])
    shocks=np.empty((T,3)); shocks[:300]=[.04,.10,.15]; shocks[300:]=[.35,.10,.04]
    if scenario=='independent': shocks[:]=0
    group_bad=rng.random((N,T,3))<shocks
    global_bad=(rng.random((N,T))<.25)&(np.arange(T)[None,:]>=300) if scenario in ('global_bias','corrupted_audit') else np.zeros((N,T),bool)
    correct=rng.random((N,T,3,3))<p
    correct &= ~group_bad[:,:,:,None] & ~global_bad[:,:,None,None]
    fault=rng.random((N,T,3,3))<.12
    correct=np.where(fault,rng.random(correct.shape)<.5,correct)
    raw=np.where(correct,truth[:,:,None,None],-truth[:,:,None,None]).astype(np.int8)
    # Known instrument fault: private disclosure cost versus expected concealment cost.
    # No invented observations: unreported faults leave the actual noisy reading intact.
    report_cost=rng.uniform(0,.5,size=raw.shape)
    audit_truth=np.where(rng.random((N,T))<.95,truth,-truth)
    if scenario=='corrupted_audit': audit_truth=np.where(global_bad,-truth,audit_truth)
    return truth,raw,fault,report_cost,audit_truth,rng.integers(0,B,size=(N,T//B)),rng.random((N,T))

def run(data,method,protected=True,targeted=False):
    truth,raw,fault,cost,audit,random_idx,tie=data
    report=fault & ((cost+(0 if protected else .5))<.35)
    v=np.where(report,0,raw)
    # Source and group reliability estimates; prior 0.5. Leaky update only on audits.
    r=np.full((N,3,3),.5); g=np.full((N,3),.5)
    # Group summary preserves one vote per shared provenance group; ties abstain.
    gv=np.sign(v.sum(axis=3)); pred=np.empty((N,T),np.int8)
    audited_pred=np.empty((N,T),np.int8); idx=np.arange(N)
    for t in range(0,T,B):
        sl=slice(t,t+B); vb=v[:,sl]; gb=gv[:,sl]
        if method=='majority': score=vb.sum(axis=(2,3))
        elif method=='individual':
            w=np.maximum(0,np.log(np.clip(r,.02,.98)/(1-np.clip(r,.02,.98))))+.01
            score=(vb*w[:,None]).sum(axis=(2,3))
        else:
            w=np.maximum(0,np.log(np.clip(g,.02,.98)/(1-np.clip(g,.02,.98))))+.01
            score=(gb*w[:,None]).sum(axis=2)
        pp=np.where(score>1e-10,1,np.where(score< -1e-10,-1,np.where(tie[:,sl]>.5,1,-1)))
        pred[:,sl]=pp; audited_pred[:,sl]=pp
        # Select one case per block: alternate targeted and uniform random, preserving peripheral exploration.
        # Disagreement between group summaries; no hidden labels used for selection.
        discord=1-np.abs(gb.sum(axis=2))/3
        j=np.argmax(discord+tie[:,sl]*1e-6,axis=1) if targeted and (t//B)%2==0 else random_idx[:,t//B]
        a=t+j; label=audit[idx,a]; audited_pred[idx,a]=label
        obs=v[idx,a]; grp=gv[idx,a]; alpha=.12
        r+=alpha*(obs!=0)*((obs==label[:,None,None])-r)
        g+=alpha*(grp!=0)*((grp==label[:,None])-g)
    acc=(pred==truth); revised=(audited_pred==truth)
    return np.array([acc[:,200:300].mean(),acc[:,300:350].mean(),acc[:,500:].mean(),revised[:,500:].mean(),report.sum()/fault.sum()]),acc

METHODS=[('Majority','majority',True,False),('Individual trust','individual',True,False),('Group trust','group',True,False),('Group + dual focus','group',True,True),('Group + punitive reporting','group',False,True)]
if __name__=='__main__':
    for scenario in ('independent','group_bias','global_bias','corrupted_audit'):
        data=generate(scenario); print('\n'+scenario+' | pre, transition, final, final after audit, known faults disclosed (%)')
        results={}
        for name,method,protected,targeted in METHODS:
            stats,acc=run(data,method,protected,targeted); results[name]=acc
            print(f'{name:28s}', ' '.join(f'{100*x:7.3f}' for x in stats))
        diff=results['Group + dual focus'][:,500:].mean(axis=1)-results['Group trust'][:,500:].mean(axis=1)
        print('Dual vs random final paired difference (percentage points), approximate 95% CI:',100*diff.mean(),100*1.96*diff.std(ddof=1)/np.sqrt(N))
