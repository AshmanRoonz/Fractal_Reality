"""Adaptive plasticity of reciprocal wave ports; reduced classical phase model.
Requires Experiment 112 and its dependencies. All policies use same verified correction rule.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import json,numpy as np
from pathlib import Path
from circumpunct_adaptive_wave_112 import world,T,N,G,L,DT,wrap,circmean,PROBE_THRESHOLD,channels
O=Path(__file__).parent
POL=['fixed','slow','fast','phase_adaptive','verified_adaptive','verified_only','sequential']; SC=['stable','shift','noise']
def run(seed,scenario,p,M,budget=None):
 f,noise,obs,probe,verify,old,new=world(seed,scenario=='shift')
 if scenario=='noise':
  f[600:900]=0;noise[600:900]*=5;obs[600:900]*=5;probe[600:900]*=7;verify[600:900]*=7
 r=np.random.default_rng(seed+300);theta=r.uniform(-.025,.025,N);phases=np.exp(1j*r.uniform(0,2*np.pi,(T//5,N)))
 est=np.zeros(N);age=np.zeros(N);act=np.zeros(N);credit=np.zeros(N);score=np.zeros(N);surprise=np.zeros(N);gain=np.ones(N);rate=np.zeros(N);decay=np.zeros(N)
 ptr=0;audit=False;count=useful=false_updates=updates=0;rows=[];counts=[];events=[]
 for t in range(T):
  q=theta.reshape(G,L);group=circmean(q,1);root=circmean(group)
  theta=wrap(theta+DT*(f[t]-est+(.53*np.sin(group[:,None]-q)+.12*np.sin(root-group)[:,None]).ravel())+noise[t]);age+=1
  if t%5==0:
   q=wrap(theta+obs[t]).reshape(G,L);group=circmean(q,1);root=circmean(group)
   raw=(abs(wrap(q-group[:,None]))+.65*abs(wrap(group-root))[:,None]).ravel();act=.35*act+.65*(np.maximum(raw-.08,0)+.075*np.minimum(age/120,2));surprise*=.94
   phase_need=np.clip((raw-.08)/.45,0,1)
   if p in ('fixed','sequential'):rate[:]=0;decay[:]=0
   elif p=='slow':rate[:]=.10;decay[:]=.005
   elif p=='fast':rate[:]=.55;decay[:]=.045
   else:
    gate=phase_need if p=='phase_adaptive' else surprise if p=='verified_only' else surprise*(.35+.65*phase_need)
    rate=.10+.45*gate;decay=.005+.04*(gate if p=='phase_adaptive' else np.maximum(gate,.5*surprise.max()))
   score*=1-decay;gain=np.exp(np.clip(score-score.mean(),-.55,.55));gain/=np.sqrt(np.mean(gain**2))
   if p=='sequential':
    n=budget[t//5];sel=[(ptr+i)%N for i in range(n)];ptr=(ptr+n)%N
   else:
    a=act*phases[t//5];e=abs(gain*(M@(gain*a)))**2;credit+=.95*(.9*e/max(e.sum(),1e-15)+.1/N);sel=np.flatnonzero(credit>=1).tolist();credit[sel]-=1
    if audit:sel=list(range(N));audit=False;credit[:]=0
   counts.append(len(sel))
   for j in sel:
    count+=1;age[j]=0;before=est[j];a=f[t,j]+probe[t,j];b=f[t,j]+verify[t,j];da=a-before;db=b-before
    confirmed=(da*db>0 and min(abs(da),abs(db))>PROBE_THRESHOLD and abs(a-b)<.12)
    after=a if confirmed else before;reward=np.clip(((before-b)**2-(after-b)**2)/.25,-1,1)
    if confirmed:
     updates+=1;useful+=int(abs(f[t,j]-before)>PROBE_THRESHOLD);false_updates+=int(abs(f[t,j]-before)<=PROBE_THRESHOLD);est[j]=after;surprise[j]=max(surprise[j],min(min(abs(da),abs(db))/.4,1))
     if p!='sequential' and len(sel)<N and raw[j]<.12:audit=True
    if p in ('verified_adaptive','verified_only'):
     gate=surprise[j]*(.35+.65*phase_need[j]) if p=='verified_adaptive' else surprise[j];rate[j]=.10+.45*gate
    score[j]=np.clip(score[j]+rate[j]*reward,-1.5,1.5)
   if sel:events.append([t,sel])
  rows.append([abs(f[t]-est).mean(),abs(np.exp(1j*theta).mean()),count,useful,false_updates,float(gain[old].mean()),float(gain[new].mean()),float(rate.mean()),float(decay.mean()),float(rate.max()),float(gain.max()/gain.min())])
 x=np.array(rows)
 return dict(mae=float(x[:,0].mean()),first=float(x[:600,0].mean()),early=float(x[600:750,0].mean()),late=float(x[900:,0].mean()),noise_interval=float(x[600:900,0].mean()),coherence=float(x[:,1].mean()),probes=count,useful=useful,false_updates=false_updates,noise_false_updates=int(x[899,4]-x[599,4]),updates=updates,old_gain=float(x[900:,5].mean()),new_gain=float(x[900:,6].mean()),mean_rate=float(x[:,7].mean()),noise_rate=float(x[650:900,7].mean()),mean_decay=float(x[:,8].mean()),gain_ratio=float(x[:,10].mean())),counts,x,events

def agg(rr):return {k:float(np.mean([r[k] for r in rr])) for k in rr[0]}
def main():
 seeds=list(range(11300,11312));results={s:{p:[] for p in POL} for s in SC};trace={}
 for ix,seed in enumerate(seeds):
  ch,_=channels(seed);M=ch['ring'][0]
  for s in SC:
   for p in POL:
    r,b,x,ev=run(seed,s,p,M,budget if p=='sequential' else None);results[s][p].append(r)
    if p=='verified_adaptive':budget=b
    if ix==0:trace[s+'_'+p]={'columns':['mae','coherence','probes','useful','false_updates','old_gain','new_gain','mean_rate','mean_decay','max_rate','gain_ratio'],'values':x[::5].tolist(),'events':ev}
  print('completed',ix+1,flush=True)
 out={'primary_seeds':seeds[:8],'replication_seeds':seeds[8:],'steps':T,'scenarios':SC,'policies':POL,'notes':'Noise scenario true drift zero t=600..899, independent phase and measurement noise raised. Same corroborated correction rule across policies. Sequential uses verified_adaptive probe timing. Gain rates vary, not predictor rates. Rates and thresholds designed.','results':{s:{p:{'primary':agg(rr[:8]),'replication':agg(rr[8:]),'per_seed':rr} for p,rr in d.items()} for s,d in results.items()}}
 (O/'circumpunct_plasticity_113_results.json').write_text(json.dumps(out,indent=2));(O/'circumpunct_plasticity_113_trace.json').write_text(json.dumps(trace,indent=2))
 for s,d in out['results'].items():
  print(s)
  for p,r in d.items():print(p,{k:round(v,5) for k,v in r['primary'].items()},'rep mae',round(r['replication']['mae'],5))
if __name__=='__main__':main()
