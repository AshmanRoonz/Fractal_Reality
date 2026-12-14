"""Experiment 15: distributed organizational memory. Requires Experiment 14 module."""
import numpy as np, json, sys
from pathlib import Path
from scipy.ndimage import gaussian_filter
from circumpunct_regeneration_test import step as base_step, N, DT
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
PRE=800; POST=400; TAU=10.; GAIN=.7; PATCH=12
MODES=['adaptive','frozen','no_feedback','shifted','erased']
def step(p,W,B,M,t,mode):
    r=abs(p)**2
    if mode not in ('frozen','shifted'): M+=(DT/TAU)*(r-M)
    if mode!='no_feedback': p*=np.exp(1j*DT*GAIN*(M-M.mean()))
    return base_step(p,W,B,t)
def corr(a,b):
    a=a.ravel()-a.mean(); b=b.ravel()-b.mean(); d=np.linalg.norm(a)*np.linalg.norm(b)
    return float(a@b/d) if d>1e-12 else 0.
def metric(p,M,ref,instant,mask,other):
    r=abs(p)**2; a=gaussian_filter(r,.8,mode='wrap')[mask]; b=gaussian_filter(ref,.8,mode='wrap')[mask]; c=gaussian_filter(instant,.8,mode='wrap')[mask]
    x=a>=np.quantile(a,.8); y=b>=np.quantile(b,.8)
    return dict(corr=corr(a,b),instant_corr=corr(a,c),wrong_corr=corr(a,other[mask]),iou=float((x&y).sum()/(x|y).sum()),std=float(a.std()),norm_error=float(abs(r.mean()-1)),memory_corr=corr(M[mask],ref[mask]))
def prepare(seed):
    rng=np.random.default_rng(seed); p=(1+.025*rng.normal(size=(N,N)))*np.exp(.12j*rng.normal(size=(N,N))); p/=np.sqrt(np.mean(abs(p)**2)); W=np.zeros((2,N,N),complex); B=np.zeros((2,N,N)); M=np.ones((N,N)); refs=[]
    for t in range(PRE):
        p=step(p,W,B,M,t,'adaptive')
        if t>=PRE-100 and t%5==0:refs.append(abs(p)**2)
    return p,W,B,M,np.mean(refs,axis=0)
def run(seed,prepared,other):
    p,W,B,M,ref=prepared; instant=abs(p)**2; rng=np.random.default_rng(seed+1000)
    ix=(np.arange(PATCH)+rng.integers(N))%N; iy=(np.arange(PATCH)+rng.integers(N))%N; patch=np.zeros((N,N),bool); patch[np.ix_(ix,iy)]=True
    phase=rng.uniform(-np.pi,np.pi,(N,N)); restart=(1+.025*rng.normal(size=(N,N)))*np.exp(.12j*rng.normal(size=(N,N))); restart/=np.sqrt(np.mean(abs(restart)**2))
    runs=[]; pics={}
    for lesion in ['local','restart']:
        mask=patch if lesion=='local' else np.ones((N,N),bool)
        for mode in MODES:
            q=p.copy(); w=W.copy(); b=B.copy(); m=M.copy()
            if lesion=='local':
                q[mask]=np.sqrt(np.mean(abs(p[mask])**2))*np.exp(1j*phase[mask]); w[:,mask]=0; b[:,mask]=0
            else:q=restart.copy(); w[:]=0; b[:]=0
            if mode=='shifted':m=np.roll(m,(N//2,N//3),axis=(0,1))
            if mode=='erased':m[mask]=1.
            hist=[]
            for t in range(POST+1):
                if t%20==0:
                    hist.append(metric(q,m,ref,instant,mask,other))
                    if seed==0 and lesion=='restart' and t in (0,POST):pics[mode,t]=abs(q)**2
                if t<POST:q=step(q,w,b,m,t+PRE,mode)
            runs.append(dict(seed=seed,lesion=lesion,mode=mode,history=hist))
    return runs,pics
if __name__=='__main__':
    seeds=int(sys.argv[1]) if len(sys.argv)>1 else 8
    prepared=[prepare(s) for s in range(seeds)]; runs=[]
    for s in range(seeds):
        r,p=run(s,prepared[s],gaussian_filter(prepared[(s+1)%seeds][-1],.8,mode='wrap'));runs+=r
        if s==0:pics=p
        print(s,[(x['lesion'],x['mode'],round(np.mean([h['corr'] for h in x['history'][10:]]),3)) for x in r],flush=True)
    keys=list(runs[0]['history'][0]); summary={}
    for lesion in ['local','restart']:
        summary[lesion]={}
        for mode in MODES:
            rr=[r for r in runs if r['mode']==mode and r['lesion']==lesion]; per_seed=[{k:float(np.mean([h[k] for h in r['history'][10:]])) for k in keys} for r in rr]
            summary[lesion][mode]={k:float(np.mean([d[k] for d in per_seed])) for k in keys};summary[lesion][mode]['per_seed']=per_seed
    result=dict(params=dict(N=N,dt=DT,pre=PRE,post=POST,tau=TAU,gain=GAIN,seeds=seeds,tail_time=[10,20]),summary=summary,runs=runs)
    (OUT/'circumpunct_memory_results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    fig,axs=plt.subplots(2,2,figsize=(10,7),constrained_layout=True)
    for i,lesion in enumerate(['local','restart']):
        for j,key in enumerate(['corr','iou']):
            ax=axs[i,j]
            for mode in MODES:
                rr=[r for r in runs if r['mode']==mode and r['lesion']==lesion]; vals=np.array([[h[key] for h in r['history']] for r in rr]); x=np.arange(vals.shape[1]); ax.plot(x,vals.mean(0),label=mode)
            ax.set(title=f'{lesion}: {key}',xlabel='Time after disruption',ylabel='Pattern similarity');ax.axvspan(10,20,alpha=.08)
    axs[0,0].legend(fontsize=8);fig.savefig(OUT/'circumpunct_memory_test.png',dpi=150);plt.close(fig)
    fig,axs=plt.subplots(2,4,figsize=(11,6),constrained_layout=True); items=[('Pre-damage mean',prepared[0][-1]),('Retained memory',prepared[0][3]),('Restart',pics['adaptive',0]),('Adaptive t=20',pics['adaptive',POST]),('Frozen t=20',pics['frozen',POST]),('No feedback t=20',pics['no_feedback',POST]),('Shifted t=20',pics['shifted',POST]),('Erased t=20',pics['erased',POST])]; vmax=np.quantile(np.concatenate([a.ravel() for _,a in items]),.98)
    for ax,(label,a) in zip(axs.ravel(),items):im=ax.imshow(a,vmin=0,vmax=vmax);ax.set_title(label);ax.set_xticks([]);ax.set_yticks([])
    fig.colorbar(im,ax=axs.ravel().tolist(),label='Density / density memory');fig.savefig(OUT/'circumpunct_memory_maps.png',dpi=150)
