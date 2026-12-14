"""Experiment 112: adaptive reciprocal transducers on Experiment 111's graph.
Not physical EM. Gains are at branch ports, not interior graph edges.
Each investigation costs two independently noisy measurements.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import json,numpy as np
from pathlib import Path
from circumpunct_wave_attention_111 import channels
from circumpunct_fractal_attention_109 import wrap,circmean,N,G,L,DT,PROBE_THRESHOLD
O=Path(__file__).parent
T=1200
POL=['fixed_wave','coactivation','reward_frozen','reward_adaptive','reward_direct','round_robin']
def world(seed,shift):
 r=np.random.default_rng(seed); old=r.choice(N,3,replace=False); other=r.choice(np.setdiff1d(np.arange(N),old),3,replace=False); new=other if shift else old
 f=np.zeros((T,N)); signs=r.choice([-1,1],(T//30,N));
 for t in range(0,T,30):
  hot=old if t<600 else new
  j=int(r.choice(hot if r.random()<.85 else np.arange(N)));f[t:t+30,j]=signs[t//30,j]*.55
 for t in (480,960): f[t:t+60,:]=.32
 return f,r.normal(0,.018,(T,N)),r.normal(0,.018,(T,N)),r.normal(0,.018,(T,N)),r.normal(0,.018,(T,N)),old,new

def run(seed,shift,p,M,budget=None):
 f,noise,obs,probe,verify,old,new=world(seed,shift); rng=np.random.default_rng(seed+200); theta=rng.uniform(-.025,.025,N); est=np.zeros(N); age=np.zeros(N); act=np.zeros(N); credit=np.zeros(N); score=np.zeros(N); pointer=0; audit=False; count=0; useful=0; rows=[]; counts=[]; ev=[]; gains=np.ones(N)
 for t in range(T):
  q=theta.reshape(G,L); group=circmean(q,1); root=circmean(group); theta=wrap(theta+DT*(f[t]-est+(.53*np.sin(group[:,None]-q)+.12*np.sin(root-group)[:,None]).ravel())+noise[t]); age+=1
  if t%5==0:
   q=wrap(theta+obs[t]).reshape(G,L); group=circmean(q,1); root=circmean(group); raw=(abs(wrap(q-group[:,None]))+.65*abs(wrap(group-root))[:,None]).ravel(); act=.35*act+.65*(np.maximum(raw-.08,0)+.075*np.minimum(age/120,2.))
   if p=='round_robin':
    n=budget[t//5]; sel=[(pointer+i)%N for i in range(n)];pointer=(pointer+n)%N
   else:
    if p in ('coactivation','reward_adaptive','reward_direct'):score*=.985
    gains=np.exp(np.clip(score-score.mean(),-.55,.55)); gains/=np.sqrt(np.mean(gains**2))
    if p=='reward_direct':e=(gains**2*act)**2
    else:
     a=act*np.exp(1j*rng.uniform(0,2*np.pi,N)); e=abs(gains*(M@(gains*a)))**2
    share=.9*e/max(e.sum(),1e-15)+.1/N
    credit+=.95*share;sel=np.flatnonzero(credit>=1).tolist();credit[sel]-=1
    if audit:sel=list(range(N));audit=False;credit[:]=0
   counts.append(len(sel))
   for j in sel:
    reading=f[t,j]+probe[t,j]; v=f[t,j]+verify[t,j]; before=est[j]; after=reading if abs(reading-before)>PROBE_THRESHOLD else before
    reward=np.clip(((before-v)**2-(after-v)**2)/.25,-1,1)
    count+=1;useful+=int(abs(f[t,j]-before)>PROBE_THRESHOLD);age[j]=0;est[j]=after
    if p!='round_robin' and len(sel)<N and abs(reading-before)>PROBE_THRESHOLD and raw[j]<.12:audit=True
    if p=='coactivation':score[j]+=.18*min(act[j]/.3,1)
    elif p in ('reward_adaptive','reward_direct') or (p=='reward_frozen' and t<600):score[j]+=.30*reward
    score=np.clip(score,-1.5,1.5)
   if sel:ev.append([t,sel])
  rows.append([abs(f[t]-est).mean(),abs(np.exp(1j*theta).mean()),count,useful,float(gains[old].mean()),float(gains[new].mean()),float(gains.max()/gains.min())])
 x=np.array(rows); return {'mae':float(x[:,0].mean()),'first':float(x[:600,0].mean()),'early_second':float(x[600:750,0].mean()),'late_second':float(x[900:,0].mean()),'common':float(x[np.r_[480:540,960:1020],0].mean()),'coherence':float(x[:,1].mean()),'probes':count,'useful':useful,'old_gain':float(x[600:,4].mean()),'new_gain':float(x[600:,5].mean()),'gain_ratio':float(x[:,6].mean())},counts,x,ev

def agg(r):return {k:float(np.mean([a[k] for a in r])) for k in r[0]}
def main():
 seeds=list(range(11200,11224)); data={str(s):{p:[] for p in POL} for s in (False,True)}; trace={}
 for seed in seeds:
  ch,_=channels(seed);M=ch['ring'][0]
  for shift in (False,True):
   for p in POL:
    r,b,x,e=run(seed,shift,p,M,budget if p=='round_robin' else None);data[str(shift)][p].append(r)
    if p=='reward_adaptive':budget=b
    if seed==seeds[0]:trace[str(shift)+'_'+p]={'columns':['mae','coherence','diagnostic_pairs','useful','old_gain','new_gain','gain_ratio'],'values':x.tolist(),'events':e}
  if (seed-seeds[0]+1)%8==0:print('completed',seed-seeds[0]+1,flush=True)
 out={'primary_seeds':seeds[:16],'replication_seeds':seeds[16:],'steps':T,'policies':POL,'notes':'Reciprocal B diag(g) port gains, random phases, fixed 10% exploration, two independent noisy measurements per investigation, round robin uses adaptive reward investigation times. reward_frozen learns only first 600 steps with no decay; other adaptive scores decay each tick.','results':{s:{p:{'primary':agg(r[:16]),'replication':agg(r[16:]),'per_seed':r} for p,r in d.items()} for s,d in data.items()}}
 (O/'circumpunct_adaptive_wave_112_results.json').write_text(json.dumps(out,indent=2));(O/'circumpunct_adaptive_wave_112_trace.json').write_text(json.dumps(trace,indent=2))
 for s,d in out['results'].items():
  print('shift',s)
  for p,r in d.items():print(p,{k:round(v,5) for k,v in r['primary'].items()},'rep mae',round(r['replication']['mae'],5))
if __name__=='__main__':main()
