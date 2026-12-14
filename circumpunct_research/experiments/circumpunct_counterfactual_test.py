"""Experiment 21: full counterfactual wave rollouts. Requires previous modules."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import json,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.ndimage import gaussian_filter
from circumpunct_memory_test import prepare,corr,N,DT,GAIN,base_step
from circumpunct_attention_test import gate,smooth,TAUS,WEIGHTS
OUT=Path(__file__).parent
CYCLES=3; STEPS=180; DECISION=100; TARGET=.55; CANDIDATES=(0.,.5,1.)
MODES=('uniform','selective','fixed_mix','short_plan','long_plan')
def restart(rng):
 q=(1+.025*rng.normal(size=(N,N)))*np.exp(.12j*rng.normal(size=(N,N)));return q/np.sqrt(np.mean(abs(q)**2))
def start(q,m):return [q.copy(),np.zeros((2,N,N),complex),np.zeros((2,N,N)),1+(m-1)*np.exp(-.5),np.zeros((N,N))]
def clone(s):return [x.copy() for x in s]
def evolve(s,t0,t1,alpha,stim=None):
 q,w,b,m,trace=s;tail=[];obs=[];norm=0.
 for t in range(t0,t1):
  r=abs(q)**2;trace+=(1-np.exp(-DT/1.5))*(smooth(r-m[2])-trace)
  a=1+alpha*(gate(abs(trace))-1);A=np.stack([a,a,np.ones_like(a)])
  m+=(1-np.exp(-DT*A/TAUS))*(r-m);eff=(WEIGHTS*m).sum(0)
  q*=np.exp(1j*DT*(GAIN*(eff-eff.mean())+(stim(t) if stim is not None else 0)))
  q=base_step(q,w,b,t)
  if t%10==9:
   r=smooth(abs(q)**2);norm=max(norm,abs(np.mean(abs(q)**2)-1))
   if t>=STEPS-60:tail.append(r)
   if 40<=t<DECISION:obs.append(r)
 return [q,w,b,m,trace],np.mean(tail,axis=0) if tail else None,np.mean(obs,axis=0) if obs else None,norm
def select(state,ref,observed,forecast_restart,long):
 r=ref-ref.mean();nov=observed-observed.mean();nov-=r*(np.sum(nov*r)/(np.sum(r*r)+1e-12))
 options=[]
 for alpha in CANDIDATES:
  end,pattern,_,_=evolve(clone(state),DECISION,STEPS,alpha)
  I=corr(pattern,ref);L=corr(pattern,nov);futureI=None;futureL=None
  if long:
   f=start(forecast_restart,end[3]);f,_,_,_=evolve(f,0,DECISION,.5);_,future,_,_=evolve(f,DECISION,STEPS,alpha)
   futureI=corr(future,ref);futureL=corr(future,nov)
  integrity=min(I,futureI) if long else I;learning=(L+futureL)/2 if long else L
  options.append(dict(alpha=alpha,I=I,L=L,futureI=futureI,futureL=futureL,integrity=integrity,learning=learning))
 valid=[o for o in options if o['integrity']>=TARGET]
 best=max(valid,key=lambda x:(x['learning'],x['integrity'])) if valid else max(options,key=lambda x:(x['integrity'],x['learning']))
 return best,options,bool(valid)
def trial(seed):
 _,_,_,M,ref=prepare(seed);ref=smooth(ref);rng=np.random.default_rng(seed+21000)
 x,y=np.indices((N,N));c=np.unravel_index(np.argmin(gaussian_filter(ref,3,mode='wrap')),ref.shape)
 def dist(c):return np.minimum(abs(x-c[0]),N-abs(x-c[0]))**2+np.minimum(abs(y-c[1]),N-abs(y-c[1]))**2
 ds=[dist(c),dist(((c[0]+N//2)%N,(c[1]+N//3)%N))];cues=[np.exp(-d/18) for d in ds];patches=[d<=9 for d in ds];decoy=np.exp(-dist(((c[0]+N//2)%N,c[1]))/18)
 restarts=[restart(rng) for _ in range(CYCLES)];forecast=[restart(rng) for _ in range(CYCLES)];rows=[]
 for mode in MODES:
  for cued in (False,True):
   m=np.repeat(M[None],3,axis=0)
   for cycle in range(CYCLES):
    def stim(t):
     if not cued or cycle not in (1,3):return 0
     j=0 if cycle==1 else 1;return (1.2 if j==0 else .9)*cues[j]*(t<(100 if j==0 else 70))+1.2*decoy*(t<15)
    state=start(restarts[cycle],m);first={'uniform':0.,'selective':1.}.get(mode,.5)
    state,_,obs,norm=evolve(state,0,DECISION,first,stim)
    best=options=feasible=None
    if mode in ('short_plan','long_plan'):
     best,options,feasible=select(state,ref,obs,forecast[cycle],mode=='long_plan');alpha=best['alpha']
    else:alpha={'uniform':0.,'selective':1.,'fixed_mix':.5,'late_uniform':0.,'late_selective':1.}[mode]
    state,r,_,norm2=evolve(state,DECISION,STEPS,alpha);m=state[3]
    rows.append(dict(seed=seed,mode=mode,cued=cued,cycle=cycle+1,corr=corr(r,ref),cue1=float(r[patches[0]].mean()),cue2=float(r[patches[1]].mean()),alpha=alpha,norm_error=max(norm,norm2),prediction=best,options=options,feasible=feasible))
 return rows
def summarize(rows):
 summary=[]
 for mode in MODES:
  for c in range(1,CYCLES+1):
   a=sorted([r for r in rows if r['mode']==mode and r['cycle']==c and r['cued']],key=lambda r:r['seed']);b=sorted([r for r in rows if r['mode']==mode and r['cycle']==c and not r['cued']],key=lambda r:r['seed']);v1=np.array([x['cue1']-y['cue1'] for x,y in zip(a,b)]);v2=np.array([x['cue2']-y['cue2'] for x,y in zip(a,b)])
   summary.append(dict(mode=mode,cycle=c,original_corr=float(np.mean([x['corr'] for x in a])),cue1_delta=float(v1.mean()),cue2_delta=float(v2.mean()),alpha=float(np.mean([x['alpha'] for x in a])),integrity_pass=float(np.mean([x['corr']>=TARGET for x in a])),per_seed_corr=[x['corr'] for x in a],per_seed_cue1=v1.tolist(),per_seed_cue2=v2.tolist(),per_seed_alpha=[x['alpha'] for x in a]))
 planned=[r for r in rows if r['prediction'] is not None]
 return dict(params=dict(seeds=sorted({r['seed'] for r in rows}),N=N,dt=DT,cycles=CYCLES,steps=STEPS,decision=DECISION,target=TARGET,candidates=CANDIDATES,modes=MODES,forecast='independent restart, no future stimuli'),summary=summary,runs=rows,max_norm_error=max(r['norm_error'] for r in rows),max_current_prediction_error=max(abs(r['corr']-r['prediction']['I']) for r in planned))
if __name__=='__main__':
 rows=[];count=int(sys.argv[1]) if len(sys.argv)>1 else 4
 with ProcessPoolExecutor(max_workers=4) as pool:
  for rr in pool.map(trial,range(64,64+count)):
   rows+=rr;print('seed complete',rr[0]['seed'],flush=True);(OUT/'circumpunct_counterfactual_results.json').write_text(json.dumps(summarize(rows),indent=2,allow_nan=False))
 result=summarize(rows)
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 fig,axs=plt.subplots(2,2,figsize=(12,8),constrained_layout=True)
 for ax,key,label in zip(axs.flat,['original_corr','cue1_delta','cue2_delta','alpha'],['Original pattern correlation','First cue: paired density gain','Second cue: paired density gain','Selective fraction after decision']):
  for mode in MODES:
   v=[r for r in result['summary'] if r['mode']==mode];ax.plot(range(1,CYCLES+1),[r[key] for r in v],'-o',label=mode)
  ax.axvline(2,ls=':',color='gray');ax.axvline(4,ls=':',color='gray');ax.set(xlabel='Wake cycle',ylabel=label,xticks=range(1,CYCLES+1))
 axs[0,0].axhline(TARGET,ls='--',color='gray');axs[0,0].legend(fontsize=8);fig.savefig(OUT/'circumpunct_counterfactual_test.png',dpi=150);plt.close(fig)
 print(json.dumps([r for r in result['summary'] if r['cycle']==CYCLES],indent=2),flush=True)
