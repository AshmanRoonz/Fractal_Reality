import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import json, numpy as np
from circumpunct_imagination_65 import H, names, nbase, X, lookup
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
N=128; BUDGET=32; DISC=24; MODES=['random_batch','random_confirm','coverage_confirm','full_coverage_confirm']; CONDITIONS=['clean','noisy','rare_exception','masked_exception']

def discovery(rng, sensor, noise):
 lp=np.zeros(len(H)); observations=[]; eps=max(noise,1e-8); odds=np.log((1-eps)/eps)
 for t in range(DISC):
  p=np.exp(lp-lp.max());p/=p.sum(); score=np.abs(p@H-.5); q=int(rng.choice(np.flatnonzero(score<=score.min()+1e-10)))
  y=int(sensor[q])^int(rng.random()<noise); observations.append((q,y)); lp-=odds*(H[:,q]!=y)
 p=np.exp(lp-lp.max());p/=p.sum(); j=int(np.argmax(p));return j,float(p[j]),observations

def audit(rng, mode, sensor, pred, noise, history):
 # audit uses fresh noise, independent of discovery conditional on the sensor function
 events=[]; rejected=False; seen=set(); mismatch_count=0; flagged=[]
 def observe(q):
  y=int(sensor[q])^int(rng.random()<noise); events.append((int(q),y));return int(y!=pred[q])
 if mode=='random_batch':
  for q in rng.integers(64,size=BUDGET): mismatch_count+=observe(q);seen.add(int(q))
  rejected=mismatch_count>(0 if noise==0 else 4)
 else:
  prev={q for q,y in history}; bad={q for q,y in history if y!=pred[q]}
  if mode=='full_coverage_confirm': limit=64*5; order=list(rng.permutation(64))
  elif mode=='coverage_confirm':
   limit=BUDGET; order=list(rng.permutation(64));order.sort(key=lambda q: (0 if q in bad else 1 if q not in prev else 2))
  else: limit=BUDGET;order=list(rng.integers(64,size=BUDGET))
  for q in order:
   if len(events)>=limit:break
   q=int(q);seen.add(q); m=observe(q); mismatch_count+=m
   if m:
    if noise==0: rejected=True;flagged.append(q);break
    # confirmation is required; unfinished confirmation is inconclusive, not acceptance
    if len(events)+4>limit: rejected=True;flagged.append(q);break
    m+=sum(observe(q) for _ in range(4))
    if m>=3:rejected=True;flagged.append(q);break
 return not rejected,len(events),len(seen),events,flagged

def simulate(seed):
 rng=np.random.default_rng(seed);res={};trace=None
 for cond in CONDITIONS:
  rows={m:[] for m in MODES}
  for t in range(N):
   j=int(rng.integers(nbase,len(H))); target=H[j].astype(np.uint8).copy(); sensor=target.copy(); exception=None;noise=0 if cond=='clean' else .05
   if cond in ('rare_exception','masked_exception'):
    for q in rng.permutation(64):
     target[q]^=1
     if target.tobytes() not in lookup:exception=int(q);break
     target[q]^=1
    assert exception is not None
    if cond=='rare_exception':sensor=target.copy()
   best,conf,history=discovery(rng,sensor,noise);pred=H[best].astype(np.uint8);exact=bool(np.array_equal(pred,target))
   for m in MODES:
    passed,cost,coverage,events,flagged=audit(rng,m,sensor,pred,noise,history)
    accepted=passed and conf>=.90
    rows[m].append([exact,accepted,passed,cost,coverage,exception is not None and any(q==exception for q,y in events),conf])
    if trace is None and cond=='rare_exception' and m=='coverage_confirm' and exception in flagged:
     trace={'seed':seed,'target_base':names[j],'exception':exception,'candidate':names[best],'confidence':conf,'discovery':history,'audit':events,'flagged':flagged,'accepted':accepted}
  res[cond]={}
  for m,r in rows.items():
   a=np.array(r);ex=a[:,0].astype(bool);ac=a[:,1].astype(bool)
   res[cond][m]={'trials':N,'accepted_correct':int((ex&ac).sum()),'accepted_incorrect':int((~ex&ac).sum()),'withheld':int((~ac).sum()),'exact_before_audit':int(ex.sum()),'audit_pass':int(a[:,2].sum()),'mean_audit_observations':float(a[:,3].mean()),'mean_distinct_audit_inputs':float(a[:,4].mean()),'exception_sampled':int(a[:,5].sum()),'mean_confidence':float(a[:,6].mean())}
 return res,trace
if __name__=='__main__':
 a,t=simulate(6601);b,t2=simulate(6602)
 out={'design':{'discovery_observations':DISC,'bounded_audit_budget':BUDGET,'full_audit_max':320,'hypotheses':len(H),'trials_per_condition_per_seed':N,'noise':.05,'confidence_threshold':.9,'confirmation':'one discrepancy triggers four additional readings; reject on at least three discrepancies in five, or withhold if budget insufficient','masked_exception':'physical output differs from base at one input but a fixed measurement bias conceals it from every query'},'primary':a,'replication':b}
 (OUT/'circumpunct_scientific_mind_66_results.json').write_text(json.dumps(out,indent=2));(OUT/'circumpunct_scientific_mind_66_trace.json').write_text(json.dumps(t or t2,indent=2))
 for c in CONDITIONS:
  print(c,flush=True)
  for m in MODES:
   print(m,{k:round((a[c][m][k]+b[c][m][k])/2,3) if k.startswith('mean') else a[c][m][k]+b[c][m][k] for k in a[c][m]},flush=True)
 fig,ax=plt.subplots(1,2,figsize=(12,4.5),layout='constrained');x=np.arange(4);w=.19
 for i,m in enumerate(MODES):
  for k,key in enumerate(['accepted_correct','accepted_incorrect']):
   ax[k].bar(x+(i-1.5)*w,[100*(a[c][m][key]+b[c][m][key])/(2*N) for c in CONDITIONS],w,label=['Random batch','Random + confirm','Coverage + confirm','Full coverage + confirm'][i]);ax[k].set_xticks(x,['Clean','5% noise','Rare exception','Masked exception']);ax[k].set_ylim(0,105);ax[k].set_ylabel('Trials (%)');ax[k].grid(axis='y',alpha=.2)
 ax[0].set_title('Accepted and exactly correct');ax[1].set_title('Accepted but incorrect');ax[0].legend(fontsize=8);fig.suptitle('Experiment 66 | Critical attention and falsification');fig.savefig(OUT/'circumpunct_scientific_mind_66.png',dpi=160)
