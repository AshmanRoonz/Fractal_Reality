"""Three-scale action/attention budget toy model. Python 3 + NumPy.
All units dimensionless. No claim of physical or ethical universality.
"""
import numpy as np
import csv
from pathlib import Path

N=9; B=8; T=360; RUNS=128
POLICIES=['self_only','self_parts','three_fixed','three_adaptive','all_restore','one_free_rider']
REGIMES={'scarce':.45,'moderate':.9,'abundant':1.6,'very_high_renewal':5.0}

def run_all(policy,regen):
    rngs=[np.random.default_rng(seed) for seed in range(RUNS)]
    health=np.array([rng.uniform(.75,.95,N) for rng in rngs]); stock=np.full(RUNS,.8)
    wear=np.array([rng.uniform(.012,.036,(T,N)) for rng in rngs])
    weather=np.array([rng.uniform(.8,1.2,T) for rng in rngs])
    shock=np.array([(rng.random(T)<.035)*rng.uniform(.01,.09,T) for rng in rngs])
    hist=[]
    for t in range(T):
        m=np.zeros((RUNS,N),dtype=int); r=m.copy()
        if policy in ('self_parts','three_fixed','one_free_rider'): m[:]=2
        if policy in ('three_fixed','one_free_rider'): r[:]=2
        if policy=='all_restore': m[:]=2; r[:]=6
        if policy=='one_free_rider': r[:,0]=0
        if policy=='three_adaptive':
            m=np.where(health<.65,3,np.where(health<.85,2,1))
            r[:]=np.clip(np.ceil((.72-stock)*8+1),0,5).astype(int)[:,None]
        p=B-m-r
        assert np.all(p>=0)
        health=np.clip(health+.055*m-wear[:,t,:]-.010*p,0,1)
        demand=.0025*p*health
        extracted=demand*stock[:,None]
        output=extracted/.0025
        stock=np.clip(stock+regen*.075*stock*(1-stock)*weather[:,t]+.005*r.sum(axis=1)*(1-stock)-extracted.sum(axis=1)-shock[:,t],0,1)
        hist.append(np.stack([stock,health.mean(axis=1),output.mean(axis=1),p.mean(axis=1),m.mean(axis=1),r.mean(axis=1),output[:,0],output[:,1:].mean(axis=1),(health<.3).mean(axis=1)],axis=1))
    h=np.array(hist); a=h[120:].mean(axis=0)
    keys=['stock','health','output','production_actions','maintenance_actions','restoration_actions','agent0_output','others_output','low_health_fraction']
    return [dict(zip(keys,a[i]),final_stock=h[-1,i,0],total_output=h[:,i,2].sum()) for i in range(RUNS)]

if __name__=='__main__':
    rows=[]
    for regime,regen in REGIMES.items():
        for policy in POLICIES:
            for seed, result in enumerate(run_all(policy,regen)):
                rows.append(dict(regime=regime,seed=seed,policy=policy,**result))
    out=Path(__file__).with_suffix('.csv')
    with out.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    for regime in REGIMES:
        print(regime)
        for policy in POLICIES:
            rr=[r for r in rows if r['regime']==regime and r['policy']==policy]
            print(policy, ' '.join(f'{k}={np.mean([r[k] for r in rr]):.4f}' for k in ['stock','health','output','production_actions','maintenance_actions','restoration_actions','agent0_output','others_output','low_health_fraction','total_output']))
