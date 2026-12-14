"""Label-free adaptive circumpunct. NumPy; no strategic deception.
Truth is used only by environment and evaluator. Known sensor families
are conditionally independent across families, not within them.
"""
import numpy as np
RUNS=64; T=8000; SHIFT=4000; BUDGET=3; ETA=.035; EPS=.30
BEFORE=np.array([.94,.79,.84,.65,.73,.58,.63,.55]); AFTER=BEFORE[::-1].copy()
MODES=('Adaptive','Frozen after change','Random orientation and choice','Naive overlapping evidence','Random independent majority','Oracle benchmark')
def environment():
    rng=np.random.default_rng(1729)
    truth=rng.choice([-1,1],(T,RUNS)); data=np.empty((T,RUNS,8),dtype=np.int8)
    for lo,hi,r in [(0,SHIFT,BEFORE),(SHIFT,T,AFTER)]:
        for g in range(4):
            pair=r[2*g:2*g+2]; base=pair.max()
            latent=truth[lo:hi]*np.where(rng.random((hi-lo,RUNS))<base,1,-1)
            for j in range(2):
                p=.5+(pair[j]-.5)/(2*base-1)
                data[lo:hi,:,2*g+j]=latent*np.where(rng.random((hi-lo,RUNS))<p,1,-1)
    return truth,data

def agent(readings, mode, seed=933):
    # No target or correctness signal is passed to this function.
    rng=np.random.default_rng(seed); r=np.full((RUNS,8),.70); rows=np.arange(RUNS)[:,None]
    pred=np.empty((T,RUNS)); hist=np.empty((T,RUNS,8)); overlap=np.empty((T,RUNS),bool)
    for t,x in enumerate(readings):
        est=r if mode!='Oracle benchmark' else np.broadcast_to(BEFORE if t<SHIFT else AFTER,r.shape)
        exploration=rng.random((RUNS,1))<EPS if mode!='Oracle benchmark' else np.zeros((RUNS,1),bool)
        random=mode in ('Random orientation and choice','Random independent majority')
        if mode=='Naive overlapping evidence':
            scores=np.where(exploration,rng.random(est.shape),est); idx=np.argsort(scores,axis=1)[:,-BUDGET:]
        else:
            group=est.reshape(RUNS,4,2).max(axis=2)
            gs=np.where(exploration|random,rng.random(group.shape),group)
            chosen=np.argsort(gs,axis=1)[:,-BUDGET:]
            best=np.argmax(est.reshape(RUNS,4,2),axis=2)[rows,chosen]
            explore_sensor=(rng.random(best.shape)<EPS) if mode!='Oracle benchmark' else np.zeros(best.shape,bool)
            idx=2*chosen+np.where(explore_sensor|random,rng.integers(0,2,best.shape),best)
        z=x[rows,idx]; p=est[rows,idx]
        if mode=='Random independent majority': p=np.full_like(p,.75)
        logodds=(z*np.log(p/(1-p))).sum(axis=1)
        prob=1/(1+np.exp(-logodds)); pred[t]=prob
        overlap[t]=(np.diff(np.sort(idx//2,axis=1),axis=1)==0).any(axis=1)
        # Reflection: expected correctness under the latent-state model.
        # A positive-reliability prior fixes polarity.
        if mode not in ('Random independent majority','Oracle benchmark') and not (mode=='Frozen after change' and t>=SHIFT):
            soft=np.where(z==1,prob[:,None],1-prob[:,None]); r[rows,idx]=np.clip(p+ETA*(soft-p),.501,.98)
        hist[t]=r
    return pred,hist,overlap

def main():
    truth,readings=environment(); target=(truth+1)/2
    results={}
    for mode in MODES:
        pred,hist,overlap=agent(readings,mode); acc=(pred>=.5)==target
        late=slice(6000,8000); brier=(pred-target)**2
        results[mode]=acc[late].mean(axis=0)
        print(mode, 'pre',round(acc[2000:4000].mean(),5),'early',round(acc[4000:4400].mean(),5),'late',round(acc[late].mean(),5),'brier',round(brier[late].mean(),5),'overlap',round(overlap[late].mean(),5),flush=True)
        if mode=='Adaptive':
            print('estimated reliabilities before',np.round(hist[3000:4000].mean((0,1)),3),'after',np.round(hist[7000:].mean((0,1)),3),flush=True)
            print('post shift blocks',[(i,round(acc[i:i+500].mean(),5)) for i in range(SHIFT,T,500)],flush=True)
    diff=results['Adaptive']-results['Frozen after change']; se=diff.std(ddof=1)/np.sqrt(RUNS)
    print('paired improvement and approx 95% CI',diff.mean(),diff.mean()-2*se,diff.mean()+2*se)
    # Exact model symmetry: p(x|r)=p(x|1-r), for balanced hidden truth.
    import itertools
    def likelihood(x,r):
        return .5*(np.prod(np.where(x==1,r,1-r))+np.prod(np.where(x==-1,r,1-r)))
    residual=max(abs(likelihood(np.array(x),BEFORE)-likelihood(np.array(x),1-BEFORE)) for x in itertools.product([-1,1],repeat=8))
    print('independent-sensor global polarity likelihood residual',residual)
if __name__=='__main__': main()
