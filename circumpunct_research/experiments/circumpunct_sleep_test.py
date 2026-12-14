"""Experiment 16: repeated reset, memory decay, temporary cue. Requires experiment 15, 14 and 12 modules."""
import numpy as np, json
from pathlib import Path
from scipy.ndimage import gaussian_filter
from circumpunct_memory_test import prepare,corr,N,DT,TAU,GAIN,base_step
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
SEEDS=4; DURATIONS=[0,10,40]; SLEEP_TAU=20.; CYCLES=4; STEPS=240
MODES=['adaptive','frozen','erased','adaptive_no_cue']
def smooth(a):return gaussian_filter(a,.8,mode='wrap')
rows=[]
for seed in range(SEEDS):
    _,_,_,M,ref=prepare(seed); rng=np.random.default_rng(seed+16000); ref=smooth(ref)
    x,y=np.indices((N,N));cx,cy=np.unravel_index(np.argmin(gaussian_filter(ref,3,mode='wrap')),ref.shape)
    d2=np.minimum(abs(x-cx),N-abs(x-cx))**2+np.minimum(abs(y-cy),N-abs(y-cy))**2
    cue=np.exp(-d2/18.);patch=d2<=9
    restarts=[]
    for i in range(CYCLES):
        q=(1+.025*rng.normal(size=(N,N)))*np.exp(.12j*rng.normal(size=(N,N)));q/=np.sqrt(np.mean(abs(q)**2));restarts.append(q)
    for duration in DURATIONS:
        for mode in MODES:
            m=M.copy()
            for cycle in range(CYCLES):
                m=1+(m-1)*np.exp(-duration/SLEEP_TAU)
                if mode=='erased':m[:]=1
                q=restarts[cycle].copy();w=np.zeros((2,N,N),complex);b=np.zeros((2,N,N));tail=[];norms=[]
                for t in range(STEPS):
                    r=abs(q)**2
                    if mode!='frozen':m+=(DT/TAU)*(r-m)
                    q*=np.exp(1j*DT*(GAIN*(m-m.mean())+(1.2*cue if cycle==1 and t<100 and mode!='adaptive_no_cue' else 0)))
                    q=base_step(q,w,b,t)
                    if t%10==9:
                        norms.append(abs(np.mean(abs(q)**2)-1))
                        if t>=STEPS-80:tail.append(smooth(abs(q)**2))
                r=np.mean(tail,axis=0)
                rows.append(dict(seed=seed,duration=duration,mode=mode,cycle=cycle+1,corr=corr(r,ref),instant_corr=float(np.mean([corr(z,ref) for z in tail])),memory_corr=corr(m,ref),cue_density=float(r[patch].mean()),cue_memory=float(m[patch].mean()),norm_error=float(max(norms))))
    print('seed',seed,'finished',flush=True)
    (OUT/'circumpunct_sleep_partial.json').write_text(json.dumps(rows))
summary=[];learning=[]
for d in DURATIONS:
    for mode in MODES:
        for c in range(1,CYCLES+1):
            rr=[r for r in rows if r['duration']==d and r['mode']==mode and r['cycle']==c]
            summary.append(dict(duration=d,mode=mode,cycle=c,**{k:float(np.mean([r[k] for r in rr])) for k in ['corr','instant_corr','memory_corr','cue_density','cue_memory','norm_error']}))
    for c in range(1,CYCLES+1):
        a=[r for r in rows if r['duration']==d and r['cycle']==c and r['mode']=='adaptive'];b=[r for r in rows if r['duration']==d and r['cycle']==c and r['mode']=='adaptive_no_cue'];v=np.array([x['cue_density']-y['cue_density'] for x,y in zip(a,b)]);diff=np.array([x['corr']-y['corr'] for x,y in zip(a,b)])
        learning.append(dict(duration=d,cycle=c,cue_density_delta=float(v.mean()),positive_seeds=int((v>0).sum()),old_pattern_delta=float(diff.mean()),paired_deltas=v.tolist()))
result=dict(params=dict(seeds=SEEDS,N=N,dt=DT,cycles=CYCLES,wake_steps=STEPS,sleep_durations=DURATIONS,sleep_tau=SLEEP_TAU,cue_cycle=2,cue_steps=100,cue_gain=1.2),summary=summary,learning=learning,runs=rows,max_norm_error=max(r['norm_error'] for r in rows))
(OUT/'circumpunct_sleep_results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
fig,axs=plt.subplots(1,3,figsize=(12,4),constrained_layout=True)
for ax,d in zip(axs,DURATIONS):
    for mode in MODES:
        rr=[r for r in summary if r['duration']==d and r['mode']==mode];ax.plot(range(1,5),[r['corr'] for r in rr],'-o',label=mode)
    ax.axvline(2,ls=':',color='gray');ax.set(title=f'Dormancy = {d}',xlabel='Wake cycle',ylabel='Correlation with original pattern',xticks=range(1,5),ylim=(-.4,1))
axs[0].legend(fontsize=7);fig.savefig(OUT/'circumpunct_sleep_test.png',dpi=150);plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(9,4),constrained_layout=True)
for d in DURATIONS:
    rr=[r for r in learning if r['duration']==d];axs[0].plot(range(1,5),[r['cue_density_delta'] for r in rr],'-o',label=f'dormancy {d}');axs[1].plot(range(1,5),[r['old_pattern_delta'] for r in rr],'-o',label=f'dormancy {d}')
for ax in axs:ax.axhline(0,color='gray',lw=1);ax.axvline(2,color='gray',ls=':');ax.set(xlabel='Wake cycle',xticks=range(1,5));ax.legend(fontsize=8)
axs[0].set_title('New cue: density gain vs no cue');axs[1].set_title('Old pattern: correlation change vs no cue');fig.savefig(OUT/'circumpunct_sleep_learning.png',dpi=150);plt.close(fig)
