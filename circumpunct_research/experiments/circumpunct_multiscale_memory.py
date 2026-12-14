"""Experiment 17: paired multiscale density memory. Requires experiment 15,14,12 modules."""
import numpy as np, json, sys
from pathlib import Path
from scipy.ndimage import gaussian_filter
from circumpunct_memory_test import prepare,corr,N,DT,GAIN,base_step
from concurrent.futures import ProcessPoolExecutor
OUT=Path(__file__).parent
MODES={'fast':([3.],[1.]),'original':([10.],[1.]),'slow':([43.6],[1.]),'multiscale':([3.,10.,80.],[.2,.3,.5]),'frozen':([float('inf')],[1.])}
CYCLES=4; STEPS=240; SLEEP_DURATION=10.; SLEEP_TAU=20.
def smooth(a):return gaussian_filter(a,.8,mode='wrap')
def trial(seed):
    _,_,_,M,ref=prepare(seed); ref=smooth(ref); rng=np.random.default_rng(seed+17000)
    x,y=np.indices((N,N));cx,cy=np.unravel_index(np.argmin(gaussian_filter(ref,3,mode='wrap')),ref.shape)
    d2=np.minimum(abs(x-cx),N-abs(x-cx))**2+np.minimum(abs(y-cy),N-abs(y-cy))**2
    cue=np.exp(-d2/18.);patch=d2<=9
    restarts=[]
    for i in range(CYCLES):
        q=(1+.025*rng.normal(size=(N,N)))*np.exp(.12j*rng.normal(size=(N,N)));q/=np.sqrt(np.mean(abs(q)**2));restarts.append(q)
    rows=[]
    for mode,(taus,weights) in MODES.items():
        rates=(1-np.exp(-DT/np.array(taus)))[:,None,None]; weights=np.array(weights)[:,None,None]
        for stimulated in [False,True]:
            m=np.repeat(M[None,:,:],len(taus),axis=0)
            for cycle in range(CYCLES):
                m=1+(m-1)*np.exp(-SLEEP_DURATION/SLEEP_TAU)
                q=restarts[cycle].copy();w=np.zeros((2,N,N),complex);b=np.zeros((2,N,N));tail=[];norms=[]
                for t in range(STEPS):
                    r=abs(q)**2; m+=rates*(r-m); effective=(weights*m).sum(0)
                    q*=np.exp(1j*DT*(GAIN*(effective-effective.mean())+(1.2*cue if cycle==1 and t<100 and stimulated else 0)))
                    q=base_step(q,w,b,t)
                    if t%10==9:
                        norms.append(abs(np.mean(abs(q)**2)-1))
                        if t>=STEPS-80:tail.append(smooth(abs(q)**2))
                r=np.mean(tail,axis=0)
                rows.append(dict(seed=seed,mode=mode,cued=stimulated,cycle=cycle+1,corr=corr(r,ref),cue_density=float(r[patch].mean()),memory_corr=corr((weights*m).sum(0),ref),memory_layers_corr=[corr(z,ref) for z in m],norm_error=float(max(norms))))
    return rows

def summarize(rows):
    seeds=sorted({r['seed'] for r in rows}); summary=[]
    for mode in MODES:
        for c in range(1,CYCLES+1):
            a=sorted([r for r in rows if r['mode']==mode and r['cycle']==c and r['cued']],key=lambda r:r['seed']); b=sorted([r for r in rows if r['mode']==mode and r['cycle']==c and not r['cued']],key=lambda r:r['seed']); v=np.array([x['cue_density']-y['cue_density'] for x,y in zip(a,b)]); summary.append(dict(mode=mode,cycle=c,original_corr=float(np.mean([x['corr'] for x in a])),original_corr_uncued=float(np.mean([x['corr'] for x in b])),cue_delta=float(v.mean()),positive_seeds=int((v>0).sum()),paired_cue_deltas=v.tolist(),per_seed_original=[x['corr'] for x in a],memory_layers_corr=np.mean([x['memory_layers_corr'] for x in a],axis=0).tolist()))
    return dict(params=dict(seeds=seeds,N=N,dt=DT,cycles=CYCLES,wake_steps=STEPS,sleep_duration=SLEEP_DURATION,sleep_tau=SLEEP_TAU,modes={k:[['infinity' if np.isinf(t) else t for t in v[0]],v[1]] for k,v in MODES.items()},gain=GAIN,cue_cycle=2,cue_steps=100,cue_gain=1.2),summary=summary,runs=rows,max_norm_error=max(r['norm_error'] for r in rows))
if __name__=='__main__':
    seeds=int(sys.argv[1]) if len(sys.argv)>1 else 6; rows=[]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for rr in pool.map(trial,range(seeds)):
            rows.extend(rr); print('seed complete',rr[0]['seed'],flush=True); (OUT/'circumpunct_multiscale_memory_results.json').write_text(json.dumps(summarize(rows),indent=2,allow_nan=False))
    result=summarize(rows)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    for key,label,filename in [('original_corr','Correlation with original pattern','circumpunct_multiscale_identity.png'),('cue_delta','Density gain versus paired no-cue control','circumpunct_multiscale_learning.png')]:
        fig,ax=plt.subplots(figsize=(8,4.5),constrained_layout=True)
        for mode in MODES:
            rr=[r for r in result['summary'] if r['mode']==mode];ax.plot(range(1,5),[r[key] for r in rr],'-o',label=mode)
        ax.axvline(2,ls=':',label='Temporary cue');ax.axhline(0,lw=.7);ax.set(xlabel='Wake cycle',ylabel=label,xticks=range(1,5));ax.legend();fig.savefig(OUT/filename,dpi=150);plt.close(fig)
    print(json.dumps([r for r in result['summary'] if r['cycle']==4],indent=2),flush=True)
