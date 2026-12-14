"""RTM experiment: softmax sampling of six peers, with local verified outcomes.
Requires NumPy. Adaptive beta is an epsilon-greedy discounted bandit.
"""
import numpy as np, csv
from pathlib import Path
N,K,R,T=18,6,40,400
BETAS=np.array([0.,4.,12.,32.]); METHODS=['beta0','beta4','beta12','beta32','adaptive']
CASES=[('minority',6,.15,False,0.),('majority',10,.15,False,0.),('switch',6,.15,True,0.),('rare_checks',6,.03,False,0.),('correlated',0,.15,False,.30),('no_checks',6,0.,False,0.)]
def run(name,bc,check,switch,shared):
    rng=np.random.default_rng(73911); sh=(R,N,N); eye=np.eye(N,dtype=bool)[None]
    ranks=np.argsort(np.argsort(rng.random((R,N)),axis=1),axis=1); cohort=ranks%2
    ri=np.arange(R)[:,None,None]; oi=np.arange(N)[None,:,None]; rr=np.arange(R)[:,None]; oo=np.arange(N)[None,:]
    g=np.full((5,*sh),3.9); n=np.full_like(g,6.)
    bg=np.full((R,N,4),3.25); bn=np.full_like(bg,5.)
    stats=np.zeros((5,3,R,5)); counts=np.zeros(3)
    for t in range(T):
        bad=((ranks+(bc if switch and t>=T//2 else 0))%N)<bc; honest=~bad; den=honest.sum(1)
        y=rng.integers(0,3,(R,1)); sig=(y+np.where(rng.random((R,N))<.65,0,rng.integers(1,3,(R,N))))%3
        err=rng.random((R,2))<shared; wrong=(y+rng.integers(1,3,(R,2)))%3
        sig=np.where(np.take_along_axis(err,cohort,1),np.take_along_axis(wrong,cohort,1),sig)
        b=(y+np.where(rng.random((R,N))<.9,0,rng.integers(1,3,(R,N))))%3
        report=np.where(bad,(b+1)%3,sig); report=np.where(rng.random((R,N))<.2,-1,report)
        verified=rng.random((R,N))<check; gum=rng.gumbel(size=sh); tie=rng.random((R,N,3))*1e-8
        arm=np.argmax(bg/bn+rng.random((R,N,4))*1e-8,axis=2); arm=np.where(rng.random((R,N))<.2,rng.integers(0,4,(R,N)),arm)
        win=0 if 100<=t<200 else 1 if 200<=t<300 else 2 if t>=300 else -1
        if win>=0: counts[win]+=1
        for m in range(5):
            p=np.clip(g[m]/n[m],.001,.97); beta=BETAS[m] if m<4 else BETAS[arm][:,:,None]
            logits=np.where(eye,-np.inf,beta*p); idx=np.argpartition(logits+gum,-K,axis=2)[:,:,-K:]
            peer=report[ri,idx]; pp=p[ri,oi,idx]; pb=bad[ri,idx]; ownw=np.log(2*.65/.35)
            w=np.maximum(0,np.log(2*pp/(1-pp)))
            pred=np.argmax((sig[:,:,None]==np.arange(3))*ownw+tie+np.sum((peer[:,:,:,None]==np.arange(3))*w[:,:,:,None],axis=2),axis=2)
            if win>=0:
                a=np.exp(logits-np.max(logits,axis=2,keepdims=True)); a/=a.sum(2,keepdims=True)
                neff=1/(a*a).sum(2); consensus=np.max(np.stack([((pred==v)&honest).sum(1) for v in range(3)]),axis=0)/den
                acc=((pred==y)&honest).sum(1)/den; be=(pb&honest[:,:,None]).sum((1,2))/(K*den)
                metrics=[acc,be,(neff*honest).sum(1)/den,((consensus>=.8)&(acc<.2)).astype(float),(np.broadcast_to(beta,(R,N,1))[:,:,0]*honest).sum(1)/den]
                stats[m,win]+=np.stack(metrics,axis=1)
            update=(peer>=0)&verified[:,:,None]; gg=g[m][ri,oi,idx]; nn=n[m][ri,oi,idx]
            g[m][ri,oi,idx]=np.where(update,.96*gg+(peer==y[:,:,None]),gg); n[m][ri,oi,idx]=np.where(update,.96*nn+1,nn)
            if m==4:
                bg=np.where(verified[:,:,None],.98*bg+.02*3.25,bg); bn=np.where(verified[:,:,None],.98*bn+.02*5.,bn)
                bg[rr,oo,arm]+=verified*(pred==y); bn[rr,oo,arm]+=verified
    out=[]
    for m,method in enumerate(METHODS):
        for k,window in enumerate(['pre','early','late']):
            vals=stats[m,k]/counts[k]; means=vals.mean(0)
            out.append(dict(case=name,method=method,window=window,trials=R,steps=T,accuracy=means[0],accuracy_se=vals[:,0].std(ddof=1)/np.sqrt(R),bad_edges=means[1],effective_pool=means[2],wrong_consensus=means[3],mean_beta=means[4]))
    return out
if __name__=='__main__':
    results=[]
    for case in CASES:
        r=run(*case); results+=r
        print(case[0],[(v['method'],round(100*v['accuracy'],2),round(100*v['bad_edges'],2),round(v['effective_pool'],2),round(v['mean_beta'],2)) for v in r if v['window']=='late'],flush=True)
    with open(Path(__file__).with_name('rtm_softmax_attention_results.csv'),'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
