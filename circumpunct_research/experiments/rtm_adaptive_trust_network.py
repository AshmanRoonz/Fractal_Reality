"""Adaptive directed trust network, requires numpy. Ternary labels 0,1,2.
Each agent queries six peers; outcome checks are private. Rules are imposed."""
import numpy as np, csv
from pathlib import Path
N,K,R,T=18,6,48,400
METHODS=['fixed_equal','consensus','evidence_greedy','evidence_explore']
def run(bad_count,check,switch=False,shared_error=0):
    rng=np.random.default_rng(49107); shape=(R,N,N); eye=np.eye(N,dtype=bool)[None]
    order=np.argsort(np.argsort(rng.random((R,N)),axis=1),axis=1); cohort=order%2
    fixed=np.argsort(np.where(eye,-1,rng.random(shape)),axis=2)[:,:,-K:]
    good={m:np.full(shape,3.9) for m in METHODS}; total={m:np.full(shape,6.) for m in METHODS}
    stats={m:np.zeros((3,R,5)) for m in METHODS}; row=np.arange(R)[:,None,None]; obs=np.arange(N)[None,:,None]
    for t in range(T):
        bad=((order+(bad_count if switch and t>=T//2 else 0))%N)<bad_count; honest=~bad
        y=rng.integers(0,3,(R,1)); signal=(y+np.where(rng.random((R,N))<.65,0,rng.integers(1,3,(R,N))))%3
        err=rng.random((R,2))<shared_error; wrong=(y+rng.integers(1,3,(R,2)))%3
        signal=np.where(np.take_along_axis(err,cohort,1),np.take_along_axis(wrong,cohort,1),signal)
        b=(y+np.where(rng.random((R,N))<.9,0,rng.integers(1,3,(R,N))))%3
        report=np.where(bad,(b+1)%3,signal); report=np.where(rng.random((R,N))<.2,-1,report)
        verified=rng.random((R,N,1))<check; jitter=rng.random(shape)*1e-7; random_select=rng.random(shape); tie=rng.random((R,N,3))*1e-8
        win=0 if 100<=t<200 else 1 if 200<=t<300 else 2 if 300<=t else None
        for m in METHODS:
            p=np.clip(good[m]/total[m],.001,.97)
            if m=='fixed_equal': idx=fixed
            else:
                rank=np.where(eye,-1,p+jitter)
                if m=='evidence_explore':
                    core=np.argsort(rank,axis=2)[:,:,-(K-1):]; rr=np.where(eye,-1,random_select); rr[row,obs,core]=-1
                    idx=np.concatenate([core,np.argmax(rr,axis=2)[:,:,None]],2)
                else: idx=np.argsort(rank,axis=2)[:,:,-K:]
            peer=report[row,idx]; pp=p[row,obs,idx]; pb=bad[row,idx]; own_w=np.log(2*.65/.35)
            w=np.full_like(pp,own_w) if m=='fixed_equal' else np.maximum(0,np.log(2*pp/(1-pp)))
            scores=(signal[:,:,None]==np.arange(3))*own_w+tie+np.sum((peer[:,:,:,None]==np.arange(3))*w[:,:,:,None],axis=2)
            pred=np.argmax(scores,axis=2); den=honest.sum(1); hc=honest[:,:,None]; same=(cohort[row,idx]==cohort[:,:,None])
            acc=((pred==y)&honest).sum(1)/den; be=(pb&hc).sum((1,2))/(K*den); ce=((~same)&hc).sum((1,2))/(K*den)
            consensus=np.max(np.stack([((pred==v)&honest).sum(1) for v in range(3)]),axis=0)/den; wc=(consensus>=.8)&(acc<.2)
            if win is not None: stats[m][win]+=np.stack([acc,be,ce,consensus,wc],1)
            if m!='fixed_equal':
                update=(peer>=0)&(True if m=='consensus' else verified); truth=pred[:,:,None] if m=='consensus' else y[:,:,None]
                g=good[m][row,obs,idx]; n=total[m][row,obs,idx]
                good[m][row,obs,idx]=np.where(update,.96*g+(peer==truth),g); total[m][row,obs,idx]=np.where(update,.96*n+1,n)
    out=[]
    for m in METHODS:
        for k,label in enumerate(('pre','early_post','late')):
            a=stats[m][k]/100; v=a.mean(0)
            out.append(dict(bad_count=bad_count,check=check,switch=switch,shared_error=shared_error,method=m,window=label,trials=R,steps=T,accuracy=v[0],accuracy_se=a[:,0].std(ddof=1)/np.sqrt(R),bad_edges=v[1],cross_cohort_edges=v[2],consensus=v[3],wrong_consensus=v[4]))
    return out
if __name__=='__main__':
    results=[]
    for case in [(6,.15,False,0),(10,.15,False,0),(6,.15,True,0),(6,0,False,0),(0,.15,False,.30),(6,.03,False,0)]:
        r=run(*case); results+=r
        print(case,[(v['method'],*[round(100*v[k],2) for k in ('accuracy','bad_edges','cross_cohort_edges','wrong_consensus')]) for v in r if v['window']=='late'],flush=True)
    with open(Path(__file__).with_name('rtm_adaptive_trust_network_results.csv'),'w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(results[0]));writer.writeheader();writer.writerows(results)
