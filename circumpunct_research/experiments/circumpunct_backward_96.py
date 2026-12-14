"""Experiment 96. Reduced reciprocal delay-line/scattering model, not Maxwell EM.
Eight target resonators, eight contextual resonators, learned surface links.
The coherent matched receiver is evaluated analytically (linear superposition),
with an explicit delayed time trace exported for a representative query.
"""
import numpy as np, json, hashlib
from pathlib import Path
from collections import deque
O=Path(__file__).parent; N=8; WIN=8; RHO=.9997; GAIN=1.2; OMEGA=.37
class Axis:
 def __init__(self): self.rows=[]; self.tip='0'*64
 def append(self,kind,**kw):
  r=dict(i=len(self.rows),kind=kind,prev=self.tip,**kw); self.tip=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest(); r['hash']=self.tip; self.rows.append(r); return r['i']
 def verify(self):
  p='0'*64
  for i,r in enumerate(self.rows):
   if r['i']!=i or r['prev']!=p or hashlib.sha256(json.dumps({k:v for k,v in r.items() if k!='hash'},sort_keys=True).encode()).hexdigest()!=r['hash']: return False
   p=r['hash']
  return p==self.tip

def weights(mem):
 return np.array([np.bincount(list(x),minlength=N)/max(1,len(x)) for x in mem])

def pulses(tip,depth,a,p,w):
 # Two branches have identical local cue, and no target address is supplied.
 # Context anchor responds to a separate cue component. The surface transfers
 # its amplitude to the two target branches through reciprocal links.
 d=tip-depth; out=[]
 for j in (2*p,2*p+1):
  t=int(2*d[j]); out.append((j,t,RHO**t,'direct'))
  t=int(d[N+a]+abs(d[N+a]-d[j])+1+d[j]); out.append((j,t,GAIN*w[a,j]*RHO**t,'surface'))
 return out

def read(pulse,code,noise,eps):
 # Equal integration and receiver noise for every condition. A coherent
 # demodulator cancels known carrier phase at each sample. DFT spatial
 # signatures (calibrated) distinguish target branches, not their relevance.
 y=np.zeros(N,complex)
 for j,t,amp,kind in pulse: y+=amp*code[:,j]*np.exp(-1j*OMEGA*t)*np.exp(1j*OMEGA*t)
 y+=noise*eps
 return np.abs(code.conj().T@y)

def run(seed):
 rng=np.random.default_rng(seed); axis=Axis(); depth=np.empty(2*N,int)
 for j in rng.permutation(2*N): depth[j]=axis.append('branch_created',branch=int(j))
 code=np.exp(2j*np.pi*np.outer(np.arange(N),rng.permutation(N))/N)/np.sqrt(N)
 truth=np.arange(N)^np.repeat(rng.integers(0,2,N//2),2); old=truth.copy(); changed=np.repeat([True,False,True,False],2)
 mem=[deque(maxlen=WIN) for _ in range(N)]; lifetime=[[] for _ in range(N)]
 def observe(a,j):
  # 5% fixed observation corruption, independent of query noise.
  y=int(j^(rng.random()<.05)); mem[a].append(y); lifetime[a].append(y); axis.append('observed_relationship',anchor=int(a),target=y)
 for _ in range(12):
  for a in rng.permutation(N): observe(a,truth[a])
 frozen=weights(mem); prefix=[r['hash'] for r in axis.rows]; shuffle=np.arange(N)^1
 # shuffled control permutes the learned target columns within each pair,
 # with independently randomized swaps (rather than deliberate inversion).
 perm=np.arange(N)^np.repeat(rng.integers(0,2,N//2),2)
 results=[]; example=None
 for stage,n in [('before',160),('early',32),('late',128)]:
  if stage=='early': truth=truth.copy(); truth[changed]^=1
  for i in range(n):
   a=int(rng.integers(N)); p=a//2; target=int(truth[a]); tip=len(axis.rows); w=weights(mem); allw=weights(lifetime); eps=(rng.normal(size=N)+1j*rng.normal(size=N))/np.sqrt(2)
   # Balanced tie breaking for the graph-only control.
   graph=int(2*p+np.argmax(w[a,2*p:2*p+2]+rng.uniform(0,1e-9,2)))
   row=dict(stage=stage,changed=bool(changed[a]),graph=graph==target)
   for name,ww in [('isolated',np.zeros_like(w)),('uniform',np.ones_like(w)*0.5),('learned',w),('shuffled',w[:,perm]),('frozen',frozen),('lifetime',allw)]:
    pp=pulses(tip,depth,a,p,ww)
    for noise in (.05,.20,.50):
     scores=read(pp,code,noise,eps)
     # Receiver considers every target branch, not just the two candidates.
     pred=int(np.argmax(scores)); row[f'{name}_{noise}']=pred==target
     if name=='learned' and noise==.20: decision=pred
     if seed==9600 and stage=='before' and i==0 and name=='learned' and noise==.20:
      trace=[]
      for j,t,amp,kind in pp:
       yy=amp*code[:,j]*np.exp(-1j*OMEGA*t)
       trace.append(dict(branch=j,arrival=t,amplitude=float(amp),kind=kind,sensor_real=yy.real.tolist(),sensor_imag=yy.imag.tolist()))
      example=dict(anchor=a,cue_pair=p,truth=target,tip=tip,branch_positions=depth.tolist(),pulses=trace,decoded_scores=scores.tolist(),chosen=pred)
   axis.append('decision',anchor=a,cue_pair=p,chosen=decision)
   # Subsequent feedback supplied by simulated environment, not inferred by model.
   observe(a,target)
   results.append(row)
 assert axis.verify(); assert prefix==[r['hash'] for r in axis.rows[:len(prefix)]]
 def agg(rr): return {k:float(np.mean([r[k] for r in rr])) for k in rr[0] if k not in ('stage','changed')}
 summary={s:agg([r for r in results if r['stage']==s]) for s in ('before','early','late')}
 for s in ('early','late'):
  for ch in (True,False): summary[s+('_changed' if ch else '_unchanged')]=agg([r for r in results if r['stage']==s and r['changed']==ch])
 return summary,dict(history_valid=True,events=len(axis.rows),prefix_preserved=True), (dict(query=example,axis=axis.rows) if example else None)

def main():
 trials=[]; example=None
 for seed in range(9600,9648):
  r,h,e=run(seed); trials.append(dict(seed=seed,metrics=r,history=h));
  if e: example=e
 def agg(ts): return {s:{k:float(np.mean([t['metrics'][s][k] for t in ts])) for k in ts[0]['metrics'][s]} for s in ts[0]['metrics']}
 result=dict(primary=agg(trials[:32]),replication=agg(trials[32:]),trials=trials,notes='Reduced coherent delay-line with reciprocal surface path, preassigned resonators and orthogonal spatial readout, 5% noisy feedback, 12 observations/anchor, rolling 8 observations, 160/32/128 query stages. Noise is post-integration complex receiver noise. Direct graph baseline uses same learned relationships. No Maxwell solver or physical cable.')
 (O/'circumpunct_backward_96_results.json').write_text(json.dumps(result,indent=2));(O/'circumpunct_backward_96_trace.json').write_text(json.dumps(example,indent=2));
 for s in ['before','early_changed','late_changed','late_unchanged']:
  print(s, {k:round(v,4) for k,v in result['primary'][s].items() if k.endswith('_0.2') or k=='graph'},flush=True)
 print('replication before', {k:round(v,4) for k,v in result['replication']['before'].items() if k.endswith('_0.2') or k=='graph'})
 print('noise', {k:round(v,4) for k,v in result['primary']['before'].items() if k.startswith('learned') or k.startswith('isolated')})
 print('events',trials[0]['history'])
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 fig,ax=plt.subplots(1,2,figsize=(11,4.5)); r=result['primary']; keys=['isolated_0.2','uniform_0.2','shuffled_0.2','learned_0.2','graph'];labels=['Isolated','Uniform','Shuffled','Learned surface','Direct graph'];ax[0].barh(labels,[100*r['before'][k] for k in keys]);ax[0].invert_yaxis();ax[0].set(xlim=(0,100),xlabel='Correct retrieval (%)',title='Ambiguous local cues');
 for key,label in [('learned_0.2','Adaptive surface'),('frozen_0.2','Frozen surface'),('lifetime_0.2','Lifetime counts'),('graph','Direct graph')]: ax[1].plot(['Before','Early change','Late change'],[100*r[s][key] for s in ['before','early_changed','late_changed']],marker='o',label=label)
 ax[1].set(ylim=(0,105),ylabel='Correct retrieval (%)',title='Reversal of half the relationships');ax[1].legend();fig.tight_layout();fig.savefig(O/'circumpunct_backward_96.png',dpi=160)
if __name__=='__main__':main()
