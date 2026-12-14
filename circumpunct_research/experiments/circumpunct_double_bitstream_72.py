"""Experiment 72: two binary streams coupled through a simulated physical plant.
Run: OPENBLAS_NUM_THREADS=1 python circumpunct_double_bitstream_72.py
No real hardware actuation. All control policies and connections fixed; readouts trained.
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent
N=64; T=1800; CUT=1050; WASH=100; LAGS=[1,2,4,8]
# sensor input weight, actuation magnitude, sensor delay
MODES={'isolated':(0,0,0),'sense only':(.65,0,0),'instant weak':(.65,.10,0),'instant medium':(.65,.25,0),'instant strong':(.65,.50,0),'delay 2':(.65,.25,2),'delay 5':(.65,.25,5),'replay':(.65,.25,0),'replay donor':(.65,.25,0)}
NAMES=list(MODES); K=len(NAMES); G=np.array(list(MODES.values())); D=G[:,2].astype(int)
def sign(x): return np.where(x>=0,1.,-1.)
def env(rng):
    bits=rng.choice([-1.,1.],T); d=rng.normal(0,.055,T)+.045*bits
    starts=np.arange(125,T-25,125); directions=rng.choice([-1.,1.],len(starts))
    for t,s in zip(starts,directions): d[t:t+12]+=.24*s
    return bits,d,rng.normal(0,.035,T),starts

def trial(seed, trace=False):
    rng=np.random.default_rng(seed)
    src=np.array([rng.choice(N,5,replace=False) for _ in range(N)])
    w=rng.choice([-1.,1.],(N,5))*.82/np.sqrt(5)
    u=np.zeros(N); ids=rng.choice(N,24,replace=False); u[ids]=rng.choice([-1.,1.],24)*1.1
    f=np.zeros(N); ids=rng.choice(N,24,replace=False); f[ids]=rng.choice([-1.,1.],24)
    theta=rng.uniform(-.2,.2,N); inds=rng.choice(N,5,replace=False); signs=rng.choice([-1.,1.],5)
    bit,d,noise,starts=env(rng); bit2,d2,noise2,_=env(rng)
    B=np.tile(bit[:,None],(1,K)); B[:,-1]=bit2
    dist=np.tile(d[:,None],(1,K)); dist[:,-1]=d2
    ns=np.tile(noise[:,None],(1,K)); ns[:,-1]=noise2
    states=np.zeros((T,K,N)); x=np.tile(rng.choice([-1.,1.],N),(K,1)); body=np.zeros((T+1,K)); sensor=np.ones((T,K)); cmd=np.zeros((T,K)); sent=np.zeros((T,K))
    for t in range(T):
        sensor[t]=sign(body[t]+ns[t]); sensed=sensor[np.maximum(0,t-D),np.arange(K)]
        x=sign(theta+B[t,:,None]*u+G[:,0,None]*sensed[:,None]*f+np.sum(x[:,src]*w,axis=-1))
        states[t]=x
        # Binary output: fixed negative feedback plus contribution from distributed activity.
        z=np.mean(x[:,inds]*signs,axis=1)
        cmd[t]=sign(-.60*sensed+z)
        cmd[t,7]=cmd[t,8] # yoked action from independently disturbed closed-loop plant
        sent[t]=G[:,1]*cmd[t]
        body[t+1]=.94*body[t]+sent[t]+dist[t]
    targets=np.column_stack([np.roll(bit,k) for k in LAGS]); result={}
    for j,name in enumerate(NAMES[:-1]):
        X=np.column_stack([np.ones(T),states[:,j]]); tr=X[WASH:CUT]; te=X[CUT+16:]; y=targets[WASH:CUT]; yt=targets[CUT+16:]
        reg=np.eye(N+1); reg[0,0]=0
        coef=np.linalg.solve(tr.T@tr+reg,tr.T@y)
        acc=(sign(te@coef)==yt).mean(axis=0)
        sl=slice(CUT+16,T); z=body[1:,j][sl]; valid=starts[starts>=CUT+16]; shock=np.array([np.abs(body[t+1:t+25,j]) for t in valid]);
        result[name]={'rms':float(np.sqrt(np.mean(z*z))),'outside':float(np.mean(np.abs(z)>.75)), 'shock_abs':float(shock.mean()),'oppose':float(np.mean(cmd[sl,j]==-sensor[sl,j])) if G[j,1]>0 else None,'memory':acc.tolist(),'shock_curve':shock.mean(axis=0).tolist()}
    return result, ({'body':body[:,[1,3,5,6,7]].tolist(),'sensor':sensor[:,3].tolist(),'command':cmd[:,3].tolist(),'disturbance':d.tolist()} if trace else None)

def main():
    seeds=list(range(16))+list(range(100,108)); trials=[]; example=None
    for seed in seeds:
        r,tr=trial(seed,seed==0); trials.append(r)
        if tr is not None: example=tr
    summary={}
    for mode in NAMES[:-1]:
        summary[mode]={}
        for key in trials[0][mode]:
            if trials[0][mode][key] is None: continue
            a=np.array([t[mode][key] for t in trials]); summary[mode][key]=a.mean(axis=0).tolist()
            if key in ['rms','outside','memory','shock_abs']:
                summary[mode]['primary_'+key]=a[:16].mean(axis=0).tolist(); summary[mode]['replication_'+key]=a[16:].mean(axis=0).tolist()
    rng=np.random.default_rng(723); idx=rng.integers(0,len(seeds),(5000,len(seeds))); ci={}
    for other in ['sense only','instant weak','instant strong','delay 2','delay 5','replay']:
        a=np.array([t['instant medium']['rms']-t[other]['rms'] for t in trials]); ci[other]=np.percentile(a[idx].mean(axis=1),[2.5,97.5]).tolist()
    result={'seeds':seeds,'steps':T,'nodes':N,'test_steps':T-CUT-16,'modes':MODES,'lags':LAGS,'summary':summary,'medium_minus_other_rms_paired_bootstrap_95':ci,'trials':trials}
    (P/'circumpunct_double_bitstream_72_results.json').write_text(json.dumps(result,indent=2)); (P/'circumpunct_double_bitstream_72_trace.json').write_text(json.dumps(example))
    fig,ax=plt.subplots(2,2,figsize=(12,8)); names=list(summary); labels=[s.replace('instant ','now\n').replace('sense only','sense\nonly') for s in names]
    ax[0,0].bar(labels,[summary[n]['rms'] for n in names]); ax[0,0].set(ylabel='RMS body deviation',title='Physical regulation (simulated)'); ax[0,0].tick_params(axis='x',labelsize=8)
    for n in ['isolated','sense only','instant medium','delay 5','replay']: ax[0,1].plot(LAGS,np.array(summary[n]['memory'])*100,'o-',label=n)
    ax[0,1].set(xlabel='Delay (steps)',ylabel='Held-out bit accuracy (%)',title='Distributed short-term memory',xticks=LAGS); ax[0,1].axhline(50,ls=':',color='gray'); ax[0,1].legend(fontsize=8)
    for n in ['sense only','instant weak','instant medium','instant strong','delay 5','replay']: ax[1,0].plot(np.arange(1,25),summary[n]['shock_curve'],label=n)
    ax[1,0].set(xlabel='Steps after disturbance begins',ylabel='Mean absolute body deviation',title='Response to disturbance'); ax[1,0].axvline(12,ls=':',color='gray'); ax[1,0].legend(fontsize=8)
    b=np.array(example['body']); s=slice(1120,1280)
    for j,n in enumerate(['sense only','instant medium','delay 2','delay 5','replay']): ax[1,1].plot(np.arange(len(b))[s],b[s,j],label=n,alpha=.8)
    ax[1,1].set(xlabel='Time step',ylabel='Body deviation',title='One paired trajectory'); ax[1,1].legend(fontsize=8)
    fig.suptitle('Experiment 72 | Coupled input and output bitstreams'); fig.tight_layout(); fig.savefig(P/'circumpunct_double_bitstream_72.png',dpi=160); plt.close(fig)
    for n,r in summary.items(): print(n, {k: np.round(r[k],4).tolist() for k in ['rms','outside','shock_abs','memory','replication_rms']}, 'oppose',r.get('oppose'))
    print('CI medium minus others',ci)
if __name__=='__main__': main()
