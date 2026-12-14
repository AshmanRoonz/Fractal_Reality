"""Three-scale governance: common resource, local maintenance, voluntary bids.
Toy simulation, not an incentive-compatible auction or a physical model.
Python 3 + numpy. All units dimensionless. Matched random environments.
"""
import numpy as np
import csv
from pathlib import Path
N,B,T,RUNS=9,8,360,128
REGIMES={'scarce':.45,'moderate':.9,'abundant':1.6}
POLICIES=['uniform','truthful','false_bid','audit25','audit100']

def simulate(regen,policy):
    rngs=[np.random.default_rng(i+1000) for i in range(RUNS)]
    h=np.array([r.uniform(.75,.95,N) for r in rngs]); s=np.full(RUNS,.8)
    efficiency=np.array([r.uniform(.65,1.35,N) for r in rngs]); efficiency[:,0]=1.0
    wear=np.array([r.uniform(.012,.036,(T,N)) for r in rngs]); weather=np.array([r.uniform(.8,1.2,T) for r in rngs])
    shocks=np.array([(r.random(T)<.035)*r.uniform(.01,.09,T) for r in rngs]); audits=np.array([r.random(T) for r in rngs]); tie=np.array([r.random((T,N,5))*1e-8 for r in rngs])
    hist=[]; audit_total=np.zeros(RUNS); detected=np.zeros(RUNS)
    for t in range(T):
        m=np.where(h<.65,3,np.where(h<.85,2,1))
        cap=np.minimum(5,B-m-1)
        target=np.minimum(np.rint(N*np.clip((.72-s)*8+1,0,5)).astype(int),cap.sum(1))
        # Each agent computes marginal opportunity cost of restoration from its private health and productivity.
        # Coordinator gets only bids and aggregate stock, not individual health. Diminishing output with effort.
        p0=B-m
        j=np.arange(5)[None,None,:]
        p=p0[:,:,None]-j
        hh=h[:,:,None]+.055*m[:,:,None]-.024
        def estimate(p): return efficiency[:,:,None]*s[:,None,None]*p*np.clip(hh-.01*p,0,1)
        bids=estimate(p)-estimate(p-1)+.12*j # increasing burden penalty
        if policy=='uniform':
            # even allocation; ties rotate through matched random order
            bids=np.broadcast_to(j,(RUNS,N,5)).astype(float).copy()
        if policy in ('false_bid','audit25','audit100'):
            # agent zero claims that restoration would be prohibitively costly.
            # audit is trusted verification of local opportunity cost; cost separately counted.
            prob={'false_bid':0,'audit25':.25,'audit100':1}[policy]
            audited=audits[:,t]<prob
            audit_total+=audited; detected+=audited
            bids[~audited,0,:]+=100
        bids=np.where(j<cap[:,:,None],bids+tie[:,t],np.inf)
        order=np.argsort(bids.reshape(RUNS,-1),axis=1)
        chosen=np.zeros((RUNS,N*5),int)
        np.put_along_axis(chosen,order,(np.arange(N*5)[None,:]<target[:,None]).astype(int),axis=1)
        r=chosen.reshape(RUNS,N,5).sum(2)
        assert np.all(r.sum(1)==target) and np.all(r<=cap)
        p=B-m-r; assert np.all(p>=1)
        h=np.clip(h+.055*m-wear[:,t,:]-.010*p,0,1)
        extracted=.0025*p*h*s[:,None]; out=extracted/.0025*efficiency
        s=np.clip(s+regen*.075*s*(1-s)*weather[:,t]+.005*r.sum(1)*(1-s)-extracted.sum(1)-shocks[:,t],0,1)
        hist.append(np.stack([s,h.mean(1),h.min(1),out.mean(1),out[:,0],out[:,1:].mean(1),r[:,0],r[:,1:].mean(1),r.mean(1),p.mean(1),m.mean(1),r.std(1)],axis=1))
    a=np.array(hist)[120:].mean(0)
    keys=['stock','health','min_health','output','agent0_output','others_output','agent0_restore','others_restore','restore','production','maintenance','burden_sd']
    return [dict(zip(keys,a[i]),audits=audit_total[i],detected=detected[i]) for i in range(RUNS)]
if __name__=='__main__':
    rows=[]
    for regime,regen in REGIMES.items():
        for policy in POLICIES:
            rr=simulate(regen,policy)
            for i,r in enumerate(rr): rows.append(dict(regime=regime,policy=policy,seed=i+1000,**r))
            print(regime,policy,' '.join(f'{k}={np.mean([x[k] for x in rr]):.4f}' for k in rr[0]))
    with Path(__file__).with_suffix('.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
