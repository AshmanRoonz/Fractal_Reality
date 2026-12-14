"""Decentralized ternary forecasting. Requires numpy. Each observer sees six neighbors.
Outcome checks are locally available after forecasting, not shared; no central reputation.
Reports use 0,1,2 for balanced trits; -1 marks abstention (not a trit).
"""
import numpy as np, csv
from pathlib import Path
N=9; TRIALS=128; STEPS=800; SEED=71622
NEIGHBORS=(np.arange(N)[:,None]+np.array([-3,-2,-1,1,2,3]))%N
METHODS=('private','equal','consensus','checked_static','checked_adaptive','oracle')
def experiment(bad_count=3,check=.15,switch=False,correlated=0.,trials=TRIALS,steps=STEPS):
    rng=np.random.default_rng(SEED); shape=(trials,N,6); mid=steps//2
    good={m:np.full(shape,3.9) for m in METHODS}; total={m:np.full(shape,6.) for m in METHODS}
    metrics={m:np.zeros((trials,4,3)) for m in METHODS}
    rank=np.argsort(np.argsort(rng.random((trials,N)),axis=1),axis=1)
    for t in range(steps):
        bad=((rank+(bad_count if switch and t>=mid else 0))%N)<bad_count
        y=rng.integers(0,3,(trials,1)); signal=(y+np.where(rng.random((trials,N))<.65,0,rng.integers(1,3,(trials,N))))%3
        common=rng.random((trials,1))<correlated; wrong=(y+rng.integers(1,3,(trials,1)))%3
        signal=np.where(common,wrong,signal)
        bad_signal=(y+np.where(rng.random((trials,N))<.90,0,rng.integers(1,3,(trials,N))))%3
        report=np.where(bad,(bad_signal+1)%3,signal)
        report=np.where(rng.random((trials,N))<.20,-1,report)
        peer=report[:,NEIGHBORS]; peer_bad=bad[:,NEIGHBORS]; available=peer>=0
        verified=rng.random((trials,N,1))<check; tie=rng.random((trials,N,3))*1e-9
        honest=~bad; own_weight=np.log(2*.65/.35)
        windows=[3]+([0] if mid-200<=t<mid else [])+([1] if mid<=t<mid+100 else [])+([2] if t>=steps-200 else [])
        for m in METHODS:
            p=np.clip(good[m]/total[m],.001,.97)
            if m=='private': weight=np.zeros(shape)
            elif m=='equal': weight=np.full(shape,own_weight)
            elif m=='oracle': weight=np.where(peer_bad,0,own_weight)
            else: weight=np.maximum(0,np.log(2*p/(1-p)))
            scores=(signal[:,:,None]==np.arange(3))*own_weight+tie
            scores=scores+np.sum((peer[:,:,:,None]==np.arange(3))*weight[:,:,:,None],axis=2)
            pred=np.argmax(scores,axis=2)
            correct=((pred==y)&honest).sum(1); count=honest.sum(1)
            for w in windows:
                metrics[m][:,w,0]+=correct; metrics[m][:,w,1]+=count; metrics[m][:,w,2]+=correct==count
            if m in ('consensus','checked_static','checked_adaptive'):
                if m=='consensus': evidence=pred[:,:,None]; update=available
                else: evidence=y[:,:,None]; update=available&verified
                if m=='checked_adaptive':
                    good[m]=np.where(update,.96*good[m],good[m]); total[m]=np.where(update,.96*total[m],total[m])
                good[m]+=update&(peer==evidence); total[m]+=update
    rows=[]
    for m in METHODS:
        p=good[m]/total[m]; h=honest[:,:,None]
        for w,label in enumerate(('pre','early_post','late','overall')):
            acc=metrics[m][:,w,0]/metrics[m][:,w,1]; num_steps=[200,100,200,steps][w]
            rows.append(dict(bad_count=bad_count,check_rate=check,switch=switch,common_error=correlated,trials=trials,steps=steps,method=m,window=label,accuracy=acc.mean(),trial_se=acc.std(ddof=1)/np.sqrt(trials),all_honest_correct=metrics[m][:,w,2].mean()/num_steps,final_honest_peer_score=p[h&~peer_bad].mean() if np.any(h&~peer_bad) else float('nan'),final_bad_peer_score=p[h&peer_bad].mean() if np.any(h&peer_bad) else float('nan')))
    return rows
if __name__=='__main__':
    cases=[(0,.15,False,0),(3,0,False,0),(3,.03,False,0),(3,.15,False,0),(5,.15,False,0),(3,.15,True,0),(3,.15,False,.25)]
    rows=[]
    for case in cases:
        r=experiment(*case); rows.extend(r)
        print(case,[(x['method'],round(x['accuracy']*100,2)) for x in r if x['window']=='late'],flush=True)
    with open(Path(__file__).with_name('rtm_decentralized_trust_results.csv'),'w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
