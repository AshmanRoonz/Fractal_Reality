"""Experiment 20. Adaptive evaluation weights with fixed integrity target.
Shadow memories observe the actual trajectory, not full counterfactual wave dynamics.
Requires experiment 18, 15, 14, 12 modules."""
import numpy as np,json,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from scipy.ndimage import gaussian_filter
from circumpunct_memory_test import prepare,corr,N,DT,GAIN,base_step
from circumpunct_attention_test import gate,smooth,TAUS,WEIGHTS
OUT=Path(__file__).parent
MODES=['uniform','persistent','fixed_mix','fixed_beta','adaptive_beta','reversed_beta']
CYCLES=5; STEPS=180; BLOCK=30; BETA=.5; LR=4.; TARGET=.55; BETA_LR=12.; BETA_MAX=30.
def trial(seed):
    _,_,_,M,ref=prepare(seed);ref=smooth(ref);anchor=M.copy();rng=np.random.default_rng(seed+20000)
    x,y=np.indices((N,N));c=np.unravel_index(np.argmin(gaussian_filter(ref,3,mode='wrap')),ref.shape)
    def dist(c):return np.minimum(abs(x-c[0]),N-abs(x-c[0]))**2+np.minimum(abs(y-c[1]),N-abs(y-c[1]))**2
    ds=[dist(c),dist(((c[0]+N//2)%N,(c[1]+N//3)%N))];cues=[np.exp(-d/18) for d in ds];patches=[d<=9 for d in ds];decoy=np.exp(-dist(((c[0]+N//2)%N,c[1]))/18)
    restarts=[]
    for _ in range(CYCLES):
        q=(1+.025*rng.normal(size=(N,N)))*np.exp(.12j*rng.normal(size=(N,N)));q/=np.sqrt(np.mean(abs(q)**2));restarts.append(q)
    rows=[]
    for mode in MODES:
        for cued in [False,True]:
            m=np.repeat(M[None],3,axis=0);logit=0.;updates=0;beta=BETA
            for cycle in range(CYCLES):
                m=1+(m-1)*np.exp(-.5);q=restarts[cycle].copy();w=np.zeros((2,N,N),complex);b=np.zeros((2,N,N));trace=np.zeros((N,N));tail=[];norms=[];alphas=[];scores=[];obs=[];prev=None;shadow=np.stack([m.copy(),m.copy()])
                for t in range(STEPS):
                    r=abs(q)**2;err=smooth(r-m[2]);trace+=(1-np.exp(-DT/1.5))*(err-trace);a=gate(abs(trace));alpha={'uniform':0.,'persistent':1.,'fixed_mix':.5}.get(mode,1/(1+np.exp(-logit)));alphas.append(alpha)
                    actual=1+alpha*(a-1);A=np.stack([actual,actual,np.ones_like(a)]);m+=(1-np.exp(-DT*A/TAUS))*(r-m)
                    if mode in ('fixed_beta','adaptive_beta','reversed_beta'):
                        for j,aj in enumerate([np.ones_like(a),a]):
                            aj=np.stack([aj,aj,np.ones_like(a)]);shadow[j]+=(1-np.exp(-DT*aj/TAUS))*(r-shadow[j])
                        obs.append(r)
                        if (t+1)%BLOCK==0:
                            observed=smooth(np.mean(obs,axis=0));obs=[]
                            if prev is not None:
                                scale=np.mean((observed-1)**2)+1e-8;losses=[float(np.mean((smooth(z)-observed)**2)/scale+beta*(1-corr(z,anchor))) for z in prev]
                                logit=float(np.clip(logit+LR*(losses[0]-losses[1]),-4,4));updates+=1;scores.append(losses)
                            prev=(WEIGHTS[None]*shadow).sum(1);shadow=np.stack([m.copy(),m.copy()])
                    effective=(WEIGHTS*m).sum(0);stim=0
                    if cued and cycle in (1,3):
                        j=0 if cycle==1 else 1;stim=(1.2 if j==0 else .9)*cues[j]*(t<(100 if j==0 else 70))+1.2*decoy*(t<15)
                    q*=np.exp(1j*DT*(GAIN*(effective-effective.mean())+stim));q=base_step(q,w,b,t)
                    if t%10==9:
                        norms.append(abs(np.mean(abs(q)**2)-1))
                        if t>=STEPS-60:tail.append(smooth(abs(q)**2))
                r=np.mean(tail,axis=0);integrity=corr(r,ref);beta_used=beta
                if mode in ('adaptive_beta','reversed_beta'):
                    beta=float(np.clip(beta+BETA_LR*(TARGET-integrity)*(1 if mode=='adaptive_beta' else -1),0,BETA_MAX))
                rows.append(dict(beta=beta_used,beta_next=beta,seed=seed,mode=mode,cued=cued,cycle=cycle+1,corr=corr(r,ref),cue1=float(r[patches[0]].mean()),cue2=float(r[patches[1]].mean()),alpha=float(np.mean(alphas)),alpha_end=float(alphas[-1]),updates=updates,shadow_losses=scores,norm_error=float(max(norms))))
    return rows
def summarize(rows):
    summary=[]
    for mode in MODES:
        for c in range(1,CYCLES+1):
            a=sorted([r for r in rows if r['mode']==mode and r['cycle']==c and r['cued']],key=lambda r:r['seed']);b=sorted([r for r in rows if r['mode']==mode and r['cycle']==c and not r['cued']],key=lambda r:r['seed']);v1=np.array([x['cue1']-y['cue1'] for x,y in zip(a,b)]);v2=np.array([x['cue2']-y['cue2'] for x,y in zip(a,b)])
            summary.append(dict(mode=mode,cycle=c,original_corr=float(np.mean([x['corr'] for x in a])),cue1_delta=float(v1.mean()),cue2_delta=float(v2.mean()),alpha=float(np.mean([x['alpha'] for x in a])),per_seed_corr=[x['corr'] for x in a],per_seed_cue1=v1.tolist(),per_seed_cue2=v2.tolist(),per_seed_alpha=[x['alpha'] for x in a],beta=float(np.mean([x['beta'] for x in a])),integrity_pass=float(np.mean([x['corr']>=TARGET for x in a])),per_seed_beta=[x['beta'] for x in a]))
    return dict(params=dict(seeds=sorted({r['seed'] for r in rows}),N=N,dt=DT,cycles=CYCLES,steps=STEPS,block=BLOCK,identity_penalty=BETA,integrity_target=TARGET,beta_lr=BETA_LR,beta_max=BETA_MAX,learning_rate=LR,stim_cycles=[2,4],modes=MODES),summary=summary,runs=rows,max_norm_error=max(r['norm_error'] for r in rows))
if __name__=='__main__':
    count=int(sys.argv[1]) if len(sys.argv)>1 else 4;rows=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for rr in pool.map(trial,range(60,60+count)):
            rows+=rr;print('seed complete',rr[0]['seed'],flush=True);(OUT/'circumpunct_standards_results.json').write_text(json.dumps(summarize(rows),indent=2,allow_nan=False))
    result=summarize(rows)
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,axs=plt.subplots(2,3,figsize=(14,8),constrained_layout=True)
    for ax,key,label in zip(axs.flat,['original_corr','cue1_delta','cue2_delta','alpha','beta','integrity_pass'],['Original pattern correlation','First cue: paired density gain','New cue: paired density gain','Selective attention fraction','Identity penalty beta','Fraction meeting integrity target']):
        for mode in MODES:
            v=[r for r in result['summary'] if r['mode']==mode];ax.plot(range(1,6),[r[key] for r in v],'-o',label=mode)
        ax.axhline(0,lw=.6);ax.axvline(2,ls=':');ax.axvline(4,ls=':');ax.set(xlabel='Wake cycle',ylabel=label,xticks=range(1,6))
    axs[0,0].axhline(TARGET,ls='--',color='gray');axs[0,0].legend(fontsize=8);fig.savefig(OUT/'circumpunct_standards_test.png',dpi=150);plt.close(fig)
