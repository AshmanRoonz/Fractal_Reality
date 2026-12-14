import heapq,itertools,json
from pathlib import Path
import numpy as np
N=12; END=80.; WINDOW=.24; REFRACT=.55

def run(seed,mode,kick=True,shock=True,frequency_change=False):
 r=np.random.default_rng(seed); T=r.uniform(.9,1.1,N); delay=r.uniform(.17,.21,N); sensory=r.uniform(.01,.035,N); init=r.random(N); shift=r.random(N)
 if mode=='jitter': delay=r.uniform(.08,.42,N)
 strength=.5 if mode=='partial' else 1.; quorum=12 if mode=='high_quorum' else 8
 q=[]; serial=itertools.count(); gen=[0]*N; phase=init.copy(); updated=np.zeros(N); recent=np.full(N,-100.); last=-100.; events=[]; fires=[]; samples=[]; emissions=[]
 def push(t,k,i=-1,v=0): heapq.heappush(q,(float(t),next(serial),k,i,v))
 def schedule(i,t,p):
  phase[i]=p; updated[i]=t; gen[i]+=1; push(t+(1-p)*T[i],'fire',i,gen[i])
 def pulse(t):
  emissions.append(t)
  for i in range(N): push(t+delay[i],'pulse',i)
 for i in range(N): schedule(i,0,init[i])
 if kick: pulse(0.)
 if shock: push(35,'shock')
 if frequency_change: push(35,'frequency')
 if mode=='replay':
  for t in np.arange(1.15,END,1.15): push(t,'replay')
 for t in np.arange(.1,END,.1): push(t,'sample')
 while q:
  t,_,k,i,v=heapq.heappop(q)
  if t>END: break
  if k=='fire':
   if v!=gen[i]: continue
   fires.append((t,i)); schedule(i,t,0); push(t+sensory[i],'arrival',i)
  elif k=='arrival':
   recent[i]=t
   if t-last>=REFRACT and np.count_nonzero(t-recent<=WINDOW)>=quorum:
    events.append(t); last=t; recent[:]=-100.
    if mode not in ('open','replay') and not(mode=='cut' and t>=40): pulse(t)
  elif k=='pulse':
   p=min(max(phase[i]+(t-updated[i])/T[i],0),1-1e-12); s=1. if t<=.43 and kick else strength
   schedule(i,t,(1-s)*p)
  elif k=='shock':
   for j in range(N): schedule(j,t,shift[j])
   recent[:]=-100.
  elif k=='frequency':
   p=np.clip(phase+(t-updated)/T,0,1-1e-12); T*=1.35
   for j in range(N): schedule(j,t,float(p[j]))
   recent[:]=-100.
  elif k=='replay': pulse(t)
  elif k=='sample':
   p=phase+(t-updated)/T; samples.append((t,float(abs(np.exp(2j*np.pi*p).mean()))))
 e=np.array(events); f=np.asarray(fires); s=np.array(samples)
 def metrics(a,b):
  x=e[(e>=a)&(e<b)]; z=s[(s[:,0]>=a)&(s[:,0]<b),1]; intervals=np.diff(x); bins=np.arange(a,b+1e-9,2.); local=f[(f[:,0]>=a)&(f[:,0]<b)]
  return dict(events=len(x),rate=len(x)/(b-a),coherence=float(z.mean()),coverage=float(np.mean(np.histogram(x,bins=bins)[0]>0)),period=float(intervals.mean()) if len(intervals) else None,period_cv=float(intervals.std()/intervals.mean()) if len(intervals)>1 else None,local_rate=len(local)/(N*(b-a)))
 return dict(pre=metrics(10,30),post=metrics(40,60),late=metrics(60,80),first=float(e[0]) if len(e) else None,trace=dict(events=events,fires=fires,samples=samples,emissions=emissions))

def aggregate(runs,w):
 return {k:float(np.mean([r[w][k] for r in runs if r[w][k] is not None])) if any(r[w][k] is not None for r in runs) else None for k in runs[0][w]}

def main():
 modes=['open','closed','partial','jitter','high_quorum','cut','replay','no_launch']; results={}; traces={}
 for group,seeds in [('primary',range(32)),('replication',range(100,116))]:
  results[group]={}
  for mode in modes:
   runs=[run(seed,'closed' if mode=='no_launch' else mode,mode!='no_launch',mode!='no_launch') for seed in seeds]
   results[group][mode]={w:aggregate(runs,w) for w in ['pre','post','late']}; results[group][mode]['late_sustained']=float(np.mean([r['late']['coverage']>=.9 for r in runs])); results[group][mode]['first_event_median']=float(np.median([r['first'] for r in runs if r['first'] is not None])) if any(r['first'] is not None for r in runs) else None
   if group=='primary': traces[mode]=runs[0]['trace']
 results['frequency_change']={}
 for mode in ['closed','replay','open']:
  runs=[run(seed,mode,True,False,True) for seed in range(32)]
  results['frequency_change'][mode]={w:aggregate(runs,w) for w in ['pre','post','late']}
  results['frequency_change'][mode]['late_sustained']=float(np.mean([r['late']['coverage']>=.9 for r in runs]))
 path=Path(__file__).parent; (path/'circumpunct_async_81_results.json').write_text(json.dumps(results,indent=2)); (path/'circumpunct_async_81_trace.json').write_text(json.dumps(traces))
 for g,rr in results.items():
  print(g)
  for m,r in rr.items(): print(m,'pre',round(r['pre']['coherence'],3),'late',round(r['late']['coherence'],3),'rate',round(r['late']['rate'],3),'cv',r['late']['period_cv'],'sustain',r['late_sustained'],'first',r.get('first_event_median'),'period',r['late']['period'])
 import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
 fig,ax=plt.subplots(3,1,figsize=(10,9),layout='constrained')
 for m in ['open','closed','cut','jitter']:
  s=np.array(traces[m]['samples']); ax[0].plot(s[:,0],s[:,1],label=m,alpha=.85)
 ax[0].axvline(35,ls='--',color='gray'); ax[0].axvline(40,ls=':',color='gray'); ax[0].set(ylabel='Phase coherence',title='Example trajectories: phase scramble at 35; cut feedback at 40'); ax[0].legend(ncol=4)
 for j,m in enumerate(modes):
  e=traces[m]['events']; ax[1].scatter(e,[j]*len(e),s=6)
 ax[1].set(yticks=range(len(modes)),yticklabels=modes,xlabel='Simulation time',title='Collective quorum events, one seed'); ax[1].axvline(35,ls='--',color='gray')
 x=np.arange(len(modes))
 for j,w in enumerate(['pre','post','late']): ax[2].bar(x+(j-1)*.25,[results['primary'][m][w]['coherence'] for m in modes],width=.25,label=w)
 ax[2].set(xticks=x,xticklabels=modes,ylabel='Mean phase coherence',ylim=(0,1.05),title='Primary seeds (32 per condition)'); ax[2].tick_params(axis='x',rotation=20); ax[2].legend(); fig.savefig(path/'circumpunct_async_81.png',dpi=160)
if __name__=='__main__':main()
