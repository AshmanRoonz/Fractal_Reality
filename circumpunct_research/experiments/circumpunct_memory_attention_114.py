"""Persistent contextual memory versus transient attentional readout.
Requires Experiment 112 and dependencies. Classical calibrated graph waves, not EM.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,json
from pathlib import Path
from circumpunct_adaptive_wave_112 import channels,N,G,L,DT,wrap,circmean,PROBE_THRESHOLD
O=Path(__file__).parent; T=1200; C=4
POL=['fixed_wave','persistent_gain','context_wave','context_frozen','context_direct','sequential']
SC=['stable','reversal','unreliable_cue','noise']
def world(seed,s):
 r=np.random.default_rng(seed);old=r.permutation(N).reshape(C,3);new=old[np.roll(np.arange(C),1)];f=np.zeros((T,N));cue=np.zeros(T,int)
 for t in range(0,T,30):
  c=int(r.integers(C));seen=c if r.random()>(.75 if s=='unreliable_cue' else .08) else int(r.integers(C));m=new if s=='reversal' and t>=600 else old
  j=int(r.choice(m[c] if r.random()<.9 else np.arange(N)));f[t:t+30,j]=r.choice([-1,1])*.55;cue[t:t+30]=seen
 for t in (480,960):f[t:t+60]=.32
 noise,obs,probe,verify=[r.normal(0,.018,(T,N)) for _ in range(4)]
 if s=='noise':f[600:900]=0;noise[600:900]*=5;obs[600:900]*=5;probe[600:900]*=7;verify[600:900]*=7
 return f,cue,noise,obs,probe,verify,old,new

def run(seed,s,p,M):
 f,cue,noise,obs,probe,verify,old,new=world(seed,s);r=np.random.default_rng(seed+300)
 theta=r.uniform(-.025,.025,N);phase=np.exp(1j*r.uniform(0,2*np.pi,(T//5,N)));u=r.random(T//5)
 est=np.zeros(N);age=np.zeros(N);act=np.zeros(N);score=np.zeros(N);hits=np.zeros((C,N));trials=np.zeros((C,N));events=[];rows=[];ptr=0;useful=updates=false_updates=0;audit=0
 for t in range(T):
  q=theta.reshape(G,L);group=circmean(q,1);root=circmean(group)
  theta=wrap(theta+DT*(f[t]-est+(.53*np.sin(group[:,None]-q)+.12*np.sin(root-group)[:,None]).ravel())+noise[t]);age+=1
  if t%5==0:
   k=t//5;c=cue[t];q=wrap(theta+obs[t]).reshape(G,L);group=circmean(q,1);root=circmean(group)
   raw=(abs(wrap(q-group[:,None]))+.65*abs(wrap(group-root))[:,None]).ravel();act=.35*act+.65*(np.maximum(raw-.08,0)+.075*np.minimum(age/120,2));score*=.985
   if p!='context_frozen' or t<600:hits*=.99;trials*=.99
   prior=(hits[c]+1)/(trials[c]+4);A=np.exp(3*(prior-prior.mean()))
   if p=='persistent_gain':
    gain=np.exp(np.clip(score-score.mean(),-.55,.55));gain/=np.sqrt(np.mean(gain**2));e=abs(gain*(M@(gain*act*phase[k])))**2
   elif p=='context_direct':e=act**2*A
   else:
    e=abs(M@(act*phase[k]))**2
    if p in ('context_wave','context_frozen'):e*=A
   if p=='sequential' or audit>0:j=ptr%N;ptr+=1;audit=max(0,audit-1)
   else:
    share=.85*e/max(e.sum(),1e-15)+.15/N;j=min(N-1,int(np.searchsorted(np.cumsum(share),u[k])))
   before=est[j];a=f[t,j]+probe[t,j];b=f[t,j]+verify[t,j];da=a-before;db=b-before
   confirmed=(da*db>0 and min(abs(da),abs(db))>PROBE_THRESHOLD and abs(a-b)<.12);after=a if confirmed else before
   reward=np.clip(((before-b)**2-(after-b)**2)/.25,0,1);actual=abs(f[t,j]-before)>PROBE_THRESHOLD;useful+=int(actual);age[j]=0
   if confirmed:
    updates+=1;false_updates+=int(not actual);est[j]=after
    if raw[j]<.12 and audit==0 and p!='sequential':audit=N-1
   if p=='persistent_gain':score[j]=np.clip(score[j]+.30*reward,-1.5,1.5)
   if p!='context_frozen' or t<600:hits[c,j]+=float(confirmed);trials[c,j]+=1
   events.append([t,int(c),int(j),float(a),float(b),bool(confirmed),float(after)])
  rows.append([abs(f[t]-est).mean(),abs(np.exp(1j*theta).mean()),useful,false_updates])
 x=np.array(rows);return {'mae':float(x[:,0].mean()),'early':float(x[600:750,0].mean()),'late':float(x[900:,0].mean()),'noise_window':float(x[600:900,0].mean()),'coherence':float(x[:,1].mean()),'probes':len(events),'useful':useful,'updates':updates,'false_updates':false_updates}, {'events':events,'trace':x[::5].tolist(),'memory_hits':hits.tolist(),'memory_trials':trials.tolist(),'true_context_map_eval_only':old.tolist(),'new_context_map_eval_only':new.tolist()}
def agg(rr):return {k:float(np.mean([r[k] for r in rr])) for k in rr[0]}
def main():
 seeds=list(range(11400,11412));data={s:{p:[] for p in POL} for s in SC};trace={}
 for i,seed in enumerate(seeds):
  ch,_=channels(seed);M=ch['ring'][0]
  for s in SC:
   for p in POL:
    result,detail=run(seed,s,p,M);data[s][p].append(result)
    if i==0:trace[s+'_'+p]=detail
  print('completed',i+1,flush=True)
 out={'primary_seeds':seeds[:8],'replication_seeds':seeds[8:],'steps':T,'policies':POL,'scenarios':SC,'notes':'One branch every 5 cycles; two measurements per probe. Context scores use verified correction events, not ground truth. Shared random numbers; sequential deterministic. Audits use existing budget. Frozen context retains first-half statistics. Cue corruption replaces cue with uniform random category. True maps evaluation only.','results':{s:{p:{'primary':agg(rr[:8]),'replication':agg(rr[8:]),'per_seed':rr} for p,rr in d.items()} for s,d in data.items()}}
 (O/'circumpunct_memory_attention_114_results.json').write_text(json.dumps(out,indent=2));(O/'circumpunct_memory_attention_114_trace.json').write_text(json.dumps(trace,indent=2))
 for s,d in out['results'].items():
  print(s)
  for p,v in d.items():print(p,{k:round(x,5) for k,x in v['primary'].items()},'rep mae',round(v['replication']['mae'],5))
if __name__=='__main__':main()
