"""Experiment 84: contextual resonant routing, adaptive phase selection, evidence provenance.
Synthetic receiver windows, not a Maxwell or hardware simulation. All disturbances fixed inputs.
Requires numpy, scipy, matplotlib and Experiment 76 module in same directory.
"""
import json
from pathlib import Path
import numpy as np
from circumpunct_fractal_memory_76 import Bank,make_patterns
OUT=Path(__file__).resolve().parent
T=720; CHANGE=360; K=5; B=8; WINDOW=.115
MODES=['fixed','adaptive_timing','adaptive_association','frozen_timing','full_naive','full_provenance','oracle']

def world(seed,common=False):
 r=np.random.default_rng(seed); p=make_patterns(r,8); bank=Bank(4)
 for _ in range(5):
  for j in r.permutation(8): bank.learn(p[j])
 ids=r.integers(0,8,T); mask=np.zeros((T,64),bool)
 for m in mask: m[r.choice(64,16,False)]=True
 cue=p[ids]*mask;cue[r.random(cue.shape)<.10]*=-1
 pred,slots=bank.recall(cue)
 # Slot labels are used only to score recognition, not by the controller.
 full=bank.choose(p); mapping=np.array([np.bincount((np.arange(8)//2)[full==j],minlength=4).argmax() if np.any(full==j) else -1 for j in range(4)])
 perm=r.permutation(4); second=np.roll(perm,1)
 target=np.where(np.arange(T)<CHANGE,perm[ids//2],second[ids//2]); alert=np.zeros(T,bool)
 for a in [110,260,470,630]: alert[a:a+20]=True
 flags=r.random((T,3))<np.where(alert[:,None],.94,.015)
 false=np.zeros(T,bool)
 for a in [170,540]: false[a:a+35]=True
 flags[false,0]=True
 if common: flags[false,:]=True
 phases=r.uniform(0,1,(2,K)); phases[1]=(phases[0]+r.uniform(.30,.55,K))%1
 return dict(slots=slots,target=target,alert=alert,flags=flags,false=false,phases=phases,noise=r.normal(0,.035,(T,K)),u=r.random((T,4)),rand_r=r.integers(0,4,T),rand_b=r.integers(0,B,T),recog=float(np.mean(mapping[slots]==ids//2)),recon=float(np.mean(pred[~mask]==p[ids][~mask])))

def run(w,mode):
 # Each receiver has a learned phase delay and each memory region has learned action associations.
 A=np.full((4,4),.5); P=np.full((K,B),.5); rows=[]
 for t in range(T):
  s=int(w['slots'][t]); f=w['flags'][t]; al=w['alert'][t]; true=int(w['target'][t]); ph=w['phases'][int(t>=CHANGE)]
  distinct=int(f.sum()); copies=int(3*f[0]+f[1]+f[2]); redirect=(copies>=3 if mode=='full_naive' else distinct>=2)
  if mode=='oracle': redirect=bool(al)
  assoc=mode in ['adaptive_association','frozen_timing','full_naive','full_provenance'] or t<CHANGE; timing=mode in ['adaptive_timing','full_naive','full_provenance'] or (mode=='frozen_timing' and t<CHANGE)
  if redirect: region=4
  elif mode=='oracle': region=true
  elif assoc:
   region=int(w['rand_r'][t]) if w['u'][t,0]<.15 else int(np.argmax(A[s]+w['u'][t,1]*1e-10*np.arange(4)))
  else: region=int(np.argmax(A[s]))
  if mode=='oracle': b=int(np.round(ph[region]*B))%B
  elif timing: b=int(w['rand_b'][t]) if w['u'][t,2]<.18 else int(np.argmax(P[region]+w['u'][t,3]*1e-10*np.arange(B)))
  elif mode=='frozen_timing': b=int(np.argmax(P[region]))
  else: b=0
  dist=abs((b/B-ph[region]-w['noise'][t,region]+.5)%1-.5)
  received=dist<=WINDOW; correct=region==(4 if al else true); success=received and correct
  # Reception ACK is independent of semantic correctness. Task outcome observable only when delivered.
  if timing: P[region,b]+=.30*(float(received)-P[region,b])
  # All non-oracle policies learn initial association; fixed association freezes at environmental change.
  # Don't update regular association during any flagged event, since alert status is uncertain.
  if mode!='oracle' and region<4 and received and not f.any() and (assoc or t<CHANGE):
   A[s,region]+=.35*(float(correct)-A[s,region])
  # For fixed association controls, explore during first half, not after; matched exploration for training.
  rows.append([t,region,b,int(received),int(correct),int(success),int(redirect),int(al),int(w['false'][t]),int(f.any())])
 a=np.array(rows); d={}
 for name,lo,hi in [('before',180,360),('early',360,440),('late',560,720)]:
  q=a[(a[:,0]>=lo)&(a[:,0]<hi)&(a[:,7]==0)&(a[:,8]==0)]
  d[name]={'delivery':float(q[:,3].mean()),'target':float(q[:,4].mean()),'success':float(q[:,5].mean())}
 d['alerts']={'redirect':float(a[a[:,7]==1,6].mean()),'success':float(a[a[:,7]==1,5].mean())}
 d['false_redirect']=float(a[a[:,8]==1,6].mean());d['ordinary_false_redirect']=float(a[(a[:,7]==0)&(a[:,8]==0),6].mean())
 d['trace']=a.tolist(); return d

def avg(rows):
 if isinstance(rows[0],dict):return {k:avg([r[k] for r in rows]) for k in rows[0] if k!='trace'}
 return float(np.mean(rows))

def main():
 out={};trace={}
 for split,seeds in [('primary',range(32)),('replication',range(1000,1016))]:
  out[split]={}
  for common in [False,True]:
   worlds=[world(s,common) for s in seeds]; key='common_fault' if common else 'duplicated_fault'; out[split][key]={'recognition':float(np.mean([w['recog'] for w in worlds])),'reconstruction':float(np.mean([w['recon'] for w in worlds])),'modes':{}}
   for mode in MODES:
    rows=[run(w,mode) for w in worlds];out[split][key]['modes'][mode]=avg(rows)
    if split=='primary' and not common:trace[mode]=rows[0]['trace']
 out['settings']={'seeds_primary':32,'seeds_replication':16,'steps':T,'change':CHANGE,'phase_choices':B,'receive_window_halfwidth':WINDOW,'notes':'Synthetic phase arrival model; one packet per decision, 4 contextual memory regions and 5 communication targets. No intelligent deception. Three evidence roots, first root copied three times. All non-oracle methods use distinct-root confirmation except full_naive. Oracle has true mapping and phase, no sensor error. Fixed association freezes at step 360; adaptive timing-only learns association before change. All non-oracle policies explore associations in the first half. Frozen timing learns phase until step 360, then freezes while continuing association learning. Fixed phase is zero. Exploration after change differs by which learning mechanisms are enabled.'}
 (OUT/'circumpunct_adaptive_attention_84_results.json').write_text(json.dumps(out,indent=2));(OUT/'circumpunct_adaptive_attention_84_trace.json').write_text(json.dumps(trace))
 for split in ['primary','replication']:
  for key in ['duplicated_fault','common_fault']:
   d=out[split][key];print(split,key,'recognition',round(d['recognition'],3),'reconstruction',round(d['reconstruction'],3))
   for m,z in d['modes'].items(): print(m,*(round(z[k]['success'],3) for k in ['before','early','late']), 'late delivery,target',round(z['late']['delivery'],3),round(z['late']['target'],3),'alerts',round(z['alerts']['redirect'],3),round(z['alerts']['success'],3),'false',round(z['false_redirect'],3))
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 d=out['primary']['duplicated_fault']['modes'];c=out['primary']['common_fault']['modes'];labels=['Fixed','Timing only','Association only','Frozen timing','Full naive','Full provenance','Oracle']; x=np.arange(len(MODES));fig,ax=plt.subplots(2,2,figsize=(13,8),layout='constrained')
 for j,k in enumerate(['before','early','late']): ax[0,0].bar(x+(j-1)*.25,[100*d[m][k]['success'] for m in MODES],.25,label=k)
 ax[0,0].set_title('Correct packet delivered');ax[0,0].legend()
 for j,k in enumerate(['delivery','target']):ax[0,1].bar(x+(j-.5)*.34,[100*d[m]['late'][k] for m in MODES],.34,label=k)
 ax[0,1].set_title('Late recovery: timing vs target');ax[0,1].legend()
 for j,k in enumerate(['duplicated_fault','common_fault']):ax[1,0].bar(x+(j-.5)*.34,[100*out['primary'][k]['modes'][m]['false_redirect'] for m in MODES],.34,label=k)
 ax[1,0].set_title('False redirection');ax[1,0].legend()
 ax[1,1].bar(x,[100*d[m]['alerts']['success'] for m in MODES]);ax[1,1].set_title('Correct alert packet delivered')
 for a in ax.flat:a.set_xticks(x,labels,rotation=22,ha='right');a.set_ylim(0,105);a.set_ylabel('%');a.grid(axis='y',alpha=.2)
 fig.suptitle('Experiment 84 | Adaptive attention (32 primary seeds)');fig.savefig(OUT/'circumpunct_adaptive_attention_84.png',dpi=150);plt.close(fig)
if __name__=='__main__': main()
