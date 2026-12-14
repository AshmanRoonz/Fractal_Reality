import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).resolve().parent
X=((np.arange(64)[:,None]>>np.arange(6))&1).astype(np.uint8)
ops={'AND':np.bitwise_and,'OR':np.bitwise_or,'XOR':np.bitwise_xor}
base={}; expanded={}
def add(d,v,s): d.setdefault(v.tobytes(),(v,s))
leaves=[]
for i in range(6):
 for inv in (0,1):
  v=X[:,i]^inv; s=('NOT ' if inv else '')+chr(65+i); leaves.append((i,v,s));add(base,v,s)
pairs=[]
for i,a,sa in leaves:
 for j,b,sb in leaves:
  if i>=j: continue
  for op,f in ops.items():
   v=f(a,b); s=f'({sa} {op} {sb})'; add(base,v,s);pairs.append((i,j,v,s))
expanded.update(base)
for i,j,a,sa in pairs:
 for k,b,sb in leaves:
  if k in (i,j):continue
  for op,f in ops.items(): add(expanded,f(a,b),f'({sa} {op} {sb})')
H=np.array([v for v,s in expanded.values()],dtype=np.float64)
names=[s for v,s in expanded.values()]; nbase=len(base); lookup=set(expanded)
MODES=['fixed_random','imagine_random','imagine_active']; CONDS=['clean','noisy','near_unknown','far_unknown']
BUDGET=24; AUDIT=32; TRIALS=128

def simulate(seed):
 rng=np.random.default_rng(seed); results={}; trace=None
 for cond in CONDS:
  noise=0 if cond=='clean' else .05
  stats={m:[] for m in MODES}
  for t in range(TRIALS):
   target_i=int(rng.integers(nbase,len(H))); target=H[target_i].astype(np.uint8).copy(); target_name=names[target_i]
   if cond=='near_unknown':
    for j in rng.permutation(64):
     target[j]^=1
     if target.tobytes() not in lookup: break
     target[j]^=1
    target_name+=f' except input {j}'
   elif cond=='far_unknown':
    target=np.bitwise_xor.reduce(X,axis=1)^int(rng.integers(2)); target_name='six-variable parity (possibly negated)'
   assert (target.tobytes() in lookup)==(cond in ('clean','noisy'))
   random_queries=rng.permutation(64)[:BUDGET]
   errors=rng.random((BUDGET,64))<noise
   aq=rng.integers(64,size=AUDIT); ay=target[aq]^(rng.random(AUDIT)<noise).astype(np.uint8)
   for mode in MODES:
    hs=H[:nbase] if mode=='fixed_random' else H
    lp=np.zeros(len(hs)); eps=max(noise,1e-8); logodds=np.log((1-eps)/eps); log=[]
    for step in range(BUDGET):
     p=np.exp(lp-lp.max());p/=p.sum()
     if mode=='imagine_active':
      # Predictive disagreement maximizes binary mutual information for fixed symmetric noise.
      pred=p@hs; dist=abs(pred-.5); ties=np.flatnonzero(dist<=dist.min()+1e-10); q=int(rng.choice(ties))
     else:q=int(random_queries[step])
     y=int(target[q])^int(errors[step,q]);lp-=logodds*(hs[:,q]!=y)
     if t==0 and cond=='noisy' and mode=='imagine_active':
      log.append({'step':step+1,'input':q,'bits':X[q].tolist(),'observation':y,'candidate_before':names[int(np.argmax(p))],'confidence_before':float(p.max())})
    p=np.exp(lp-lp.max()); p/=p.sum(); best=int(np.argmax(p)); conf=float(p[best]); pred=hs[best].astype(np.uint8)
    error=float(np.mean(pred!=target)); audit_errors=int(np.sum(pred[aq]!=ay)); accepted=bool(conf>=.90 and audit_errors<=(0 if noise==0 else 4))
    stats[mode].append([error,accepted,conf,audit_errors,bool(conf>=.90)])
    if log:trace={'seed':seed,'condition':cond,'target_for_offline_evaluation':target_name,'selected':names[best],'confidence':conf,'audit_errors':audit_errors,'accepted':accepted,'events':log,'independent_audit':[{'input':int(q),'observation':int(y)} for q,y in zip(aq,ay)]}
  results[cond]={}
  for m,rows in stats.items():
   a=np.array(rows); exact=a[:,0]==0; accept=a[:,1].astype(bool); confidence=a[:,4].astype(bool)
   results[cond][m]={'trials':TRIALS,'exact_map':int(exact.sum()),'accepted_correct':int((exact&accept).sum()),'accepted_incorrect':int((~exact&accept).sum()),'accepted':int(accept.sum()),'confidence_only_incorrect':int((~exact&confidence).sum()),'mean_truth_table_error':float(a[:,0].mean()),'mean_confidence':float(a[:,2].mean()),'mean_audit_errors':float(a[:,3].mean())}
 return results,trace
if __name__=='__main__':
 print('candidate sizes',nbase,len(H),flush=True)
 a,trace=simulate(6501); b,_=simulate(6502)
 res={'design':{'primitive_candidates':nbase,'expanded_candidates':len(H),'queries':BUDGET,'audit_queries':AUDIT,'trials_per_condition_per_seed':TRIALS,'confidence_threshold':.9,'audit_max_errors_clean':0,'audit_max_errors_noisy':4},'primary':a,'replication':b}
 (OUT/'circumpunct_imagination_65_results.json').write_text(json.dumps(res,indent=2));(OUT/'circumpunct_imagination_65_trace.json').write_text(json.dumps(trace,indent=2))
 print(json.dumps(res,indent=2),flush=True)
 fig,ax=plt.subplots(1,2,figsize=(12,4.8),layout='constrained'); x=np.arange(4); w=.25
 labels=['Fixed / random','Imagined / random','Imagined / directed']; colors=['#8b929b','#5787b4','#22966c']
 for j,m in enumerate(MODES):
  for k,key in enumerate(['accepted_correct','accepted_incorrect']):
   ax[k].bar(x+(j-1)*w,[100*(a[c][m][key]+b[c][m][key])/(2*TRIALS) for c in CONDS],w,label=labels[j],color=colors[j]);ax[k].set_xticks(x,['Clean','5% noise','Rare exception','Parity']);ax[k].set_ylim(0,105);ax[k].set_ylabel('Trials (%)');ax[k].grid(axis='y',alpha=.2)
 ax[0].set_title('Accepted and exactly correct');ax[1].set_title('Accepted but mathematically wrong');ax[0].legend(loc='upper right',fontsize=8);fig.suptitle('Experiment 65 | Imagination and independent validation',fontsize=15)
 fig.savefig(OUT/'circumpunct_imagination_65.png',dpi=160)
