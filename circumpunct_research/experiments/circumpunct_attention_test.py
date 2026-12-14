"""Experiment 18. Selective memory writing from local density novelty. Uses experiments 15,14,12."""
import numpy as np,json,sys
from pathlib import Path
from scipy.ndimage import gaussian_filter
from concurrent.futures import ProcessPoolExecutor
from circumpunct_memory_test import prepare,corr,N,DT,GAIN,base_step
OUT=Path(__file__).parent
MODES=['uniform','instantaneous','persistent','shifted']
TAUS=np.array([3.,10.,80.])[:,None,None]; WEIGHTS=np.array([.2,.3,.5])[:,None,None]
CYCLES=4;STEPS=240;SLEEP=10.;SLEEP_TAU=20.;NOVELTY_TAU=1.5

def smooth(a):return gaussian_filter(a,.8,mode='wrap')
def gate(s):
    a=.25+np.minimum(s/(s.mean()+1e-12),4.);return a/a.mean()
def trial(seed):
    _,_,_,M,ref=prepare(seed);ref=smooth(ref);rng=np.random.default_rng(seed+18000)
    x,y=np.indices((N,N));cx,cy=np.unravel_index(np.argmin(gaussian_filter(ref,3,mode='wrap')),ref.shape)
    def dist(cx,cy):return np.minimum(abs(x-cx),N-abs(x-cx))**2+np.minimum(abs(y-cy),N-abs(y-cy))**2
    d=dist(cx,cy);d2=dist((cx+N//2)%N,(cy+N//2)%N);cue=np.exp(-d/18.);decoy=np.exp(-d2/18.);patch=d<=9;distract=d2<=9
    restarts=[]
    for i in range(CYCLES):
        q=(1+.025*rng.normal(size=(N,N)))*np.exp(.12j*rng.normal(size=(N,N)));q/=np.sqrt(np.mean(abs(q)**2));restarts.append(q)
    rows=[]
    for mode in MODES:
        for stimulated in [False,True]:
            m=np.repeat(M[None,:,:],3,axis=0)
            for cycle in range(CYCLES):
                m=1+(m-1)*np.exp(-SLEEP/SLEEP_TAU);q=restarts[cycle].copy();w=np.zeros((2,N,N),complex);b=np.zeros((2,N,N));trace=np.zeros((N,N));tail=[];att=[];norms=[]
                for t in range(STEPS):
                    r=abs(q)**2;err=smooth(r-m[2]);trace+=(1-np.exp(-DT/NOVELTY_TAU))*(err-trace)
                    a=np.ones_like(r) if mode=='uniform' else gate(abs(err) if mode=='instantaneous' else abs(trace))
                    if mode=='shifted':a=np.roll(a,(N//3,N//4),axis=(0,1))
                    A=np.stack([a,a,np.ones_like(a)]);m+=(1-np.exp(-DT*A/TAUS))*(r-m);effective=(WEIGHTS*m).sum(0)
                    stim=1.2*(cue*(t<100)+decoy*(t<20)) if stimulated and cycle==1 else 0
                    q*=np.exp(1j*DT*(GAIN*(effective-effective.mean())+stim));q=base_step(q,w,b,t)
                    if cycle==1 and 40<=t<100:att.append([float(a[patch].mean()),float(a[distract].mean())])
                    if t%10==9:
                        norms.append(abs(np.mean(abs(q)**2)-1))
                        if t>=STEPS-80:tail.append(smooth(abs(q)**2))
                r=np.mean(tail,axis=0);rows.append(dict(seed=seed,mode=mode,cued=stimulated,cycle=cycle+1,corr=corr(r,ref),cue_density=float(r[patch].mean()),decoy_density=float(r[distract].mean()),att=np.mean(att,axis=0).tolist() if att else None,norm_error=float(max(norms))))
    return rows

def summarize(rows):
    summary=[]
    for mode in MODES:
        for c in range(1,CYCLES+1):
            a=sorted([r for r in rows if r['mode']==mode and r['cycle']==c and r['cued']],key=lambda r:r['seed']);b=sorted([r for r in rows if r['mode']==mode and r['cycle']==c and not r['cued']],key=lambda r:r['seed']);cue=np.array([x['cue_density']-y['cue_density'] for x,y in zip(a,b)]);dec=np.array([x['decoy_density']-y['decoy_density'] for x,y in zip(a,b)])
            summary.append(dict(mode=mode,cycle=c,original_corr=float(np.mean([x['corr'] for x in a])),cue_delta=float(cue.mean()),decoy_delta=float(dec.mean()),selectivity=float((cue-dec).mean()),per_seed_corr=[x['corr'] for x in a],per_seed_cue=cue.tolist(),per_seed_decoy=dec.tolist(),att=np.mean([x['att'] for x in a],axis=0).tolist() if c==2 else None))
    return dict(params=dict(seeds=sorted({r['seed'] for r in rows}),N=N,dt=DT,cycles=CYCLES,steps=STEPS,taus=TAUS.ravel().tolist(),weights=WEIGHTS.ravel().tolist(),sleep=SLEEP,sleep_tau=SLEEP_TAU,novelty_tau=NOVELTY_TAU,cue_steps=100,decoy_steps=20,cue_gain=1.2),summary=summary,runs=rows,max_norm_error=max(x['norm_error'] for x in rows))
if __name__=='__main__':
    count=int(sys.argv[1]) if len(sys.argv)>1 else 6;rows=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for rr in pool.map(trial,range(20,20+count)):
            rows+=rr;print('seed complete',rr[0]['seed'],flush=True);(OUT/'circumpunct_attention_results.json').write_text(json.dumps(summarize(rows),indent=2,allow_nan=False))
    result=summarize(rows)
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,axs=plt.subplots(1,3,figsize=(12,4),constrained_layout=True)
    for ax,key,label in zip(axs,['original_corr','cue_delta','selectivity'],['Original pattern correlation','Persistent cue density gain','Persistent minus brief cue gain']):
        for mode in MODES:
            v=[r for r in result['summary'] if r['mode']==mode];ax.plot(range(1,5),[r[key] for r in v],'-o',label=mode)
        ax.axhline(0,lw=.7);ax.axvline(2,ls=':');ax.set(xlabel='Wake cycle',ylabel=label,xticks=range(1,5))
    axs[0].legend(fontsize=8);fig.savefig(OUT/'circumpunct_attention_test.png',dpi=150);plt.close(fig)
    print(json.dumps([r for r in result['summary'] if r['cycle'] in (2,4)],indent=2),flush=True)
