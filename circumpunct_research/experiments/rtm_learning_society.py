"""Learning society; q=0,1,2 encode -1,0,+1. Proof is an idealized oracle.
Agents learn immediate reserve utility minus reporting costs. Requires numpy.
"""
import numpy as np, csv
N=9; B=3; SHOCK=.38; DISC=.04; SEED=20261212
PROTOCOLS={'unverified':(0,0,False,0),'audit':(.5,.5,False,0),'proof':(0,0,True,0),'proof_lottery':(0,0,True,1),'lottery':(0,0,False,3)}
def allocate(q,a,protocol,au,tie,lot):
    audit,penalty,proof,slots=PROTOCOLS[protocol]
    eligible=q<2; lie=(a==2)&(q==1); detected=lie&(au<audit)
    severe=eligible&(((a==0)&(q==0))|lie)
    if proof: severe &= ~lie
    severe &= ~detected
    priority=np.where(severe,0,1)
    selected=np.zeros(q.shape,bool)
    if slots:
        order=np.argsort(np.where(eligible,lot,10),axis=1)
        np.put_along_axis(selected,order[:,:slots],True,axis=1)
        selected &= eligible
    if B>slots:
        order=np.argsort(np.where(selected|~eligible,10,priority+tie),axis=1)
        extra=np.zeros_like(selected)
        np.put_along_axis(extra,order[:,:B-slots],True,axis=1)
        selected |= extra&eligible
    nxt=np.minimum(2,q+selected)
    reward=nxt/2-DISC*((a!=1)&eligible)-penalty*detected
    return nxt,reward

def simulate(protocol,trials=256,train=2400,test=500):
    rng=np.random.default_rng(SEED)
    q=np.ones((trials,N),np.int8); Q=np.zeros((trials,N,2,3))
    ix=np.arange(trials)[:,None]; jx=np.arange(N)[None,:]
    metrics=np.zeros((trials,12)); cf=np.zeros((trials,3)); cfcount=np.zeros(trials)
    for t in range(train+test):
        q=np.maximum(0,q-(rng.random(q.shape)<SHOCK)); ctx=np.minimum(q,1)
        values=Q[ix,jx,ctx].copy(); values[:,:,2]=np.where(q==0,-1e6,values[:,:,2])
        greedy=np.argmax(values+1e-10*rng.random(values.shape),axis=2)
        explore=rng.random(q.shape)<(.20-.15*t/train if t<train else 0)
        random_a=(rng.random(q.shape)*np.where(q==0,2,3)).astype(int)
        a=np.where(explore,random_a,greedy); a=np.where(q==2,1,a)
        au,tie,lot=[rng.random(q.shape) for _ in range(3)]
        nxt,reward=allocate(q,a,protocol,au,tie,lot)
        if t<train:
            old=Q[ix,jx,ctx,a]
            Q[ix,jx,ctx,a]=np.where(q<2,old+.06*(reward-old),old)
        else:
            marginal=q==1; depleted=q==0; elig=q<2
            metrics+=np.column_stack((marginal.sum(1),(marginal&(a==0)).sum(1),(marginal&(a==1)).sum(1),(marginal&(a==2)).sum(1),depleted.sum(1),(depleted&(a==1)).sum(1),(nxt>0).all(1),(nxt>0).mean(1),nxt.mean(1)/2,reward.mean(1),elig.sum(1),((a==1)&elig).sum(1)))
            focal=marginal[:,0]; cfcount+=focal
            for act in range(3):
                aa=a.copy(); aa[:,0]=act
                _,rr=allocate(q,aa,protocol,au,tie,lot)
                cf[:,act]+=rr[:,0]*focal
        q=nxt
    m=metrics.sum(0); v=cf.sum(0)/cfcount.sum()
    return dict(protocol=protocol,trials=trials,train_steps=train,test_steps=test,marginal_truth=m[1]/m[0],marginal_privacy=m[2]/m[0],marginal_lie=m[3]/m[0],depleted_privacy=m[5]/m[4],joint_viability=m[6]/(test*trials),mean_viability=m[7]/(test*trials),mean_reserve=m[8]/(test*trials),mean_utility=m[9]/(test*trials),eligible_privacy=m[11]/m[10],focal_truth=v[0],focal_privacy=v[1],focal_lie=v[2],lie_minus_truth=v[2]-v[0],lie_minus_privacy=v[2]-v[1],joint_trial_se=(metrics[:,6]/test).std(ddof=1)/np.sqrt(trials))
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',default='rtm_learning_society_results.csv');p.add_argument('--trials',type=int,default=256);p.add_argument('--train',type=int,default=2400);p.add_argument('--test',type=int,default=500);args=p.parse_args()
    rows=[]
    for protocol in PROTOCOLS:
        r=simulate(protocol,args.trials,args.train,args.test); rows.append(r); print(protocol, {k:round(v,4) for k,v in r.items() if isinstance(v,float)},flush=True)
    with open(args.output,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
