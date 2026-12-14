import numpy as np,json,itertools
from pathlib import Path
from circumpunct_active_perception_129 import Model,gen,STATES,NAMES,TRAIN,TEST
SEEDS=list(range(12951,12967));POL=['fixed_C','fixed_D0','fixed_D1','fixed_D2','random','best_fixed','adaptive_entropy','adaptive_accuracy']

def run(seed):
 r=np.random.default_rng(seed);perm=np.stack([r.permutation(4) for _ in range(3)]);_,yt,ref=gen(r,TRAIN,'independent',perm);x,y,_=gen(r,TEST,'independent',perm);m=Model(yt,ref)
 rawA=np.argsort(perm[0])[y[:,0]];rawB=np.argsort(perm[1])[y[:,1]];conflict=(rawA//2)!=(rawB%2)
 def score(h,a,mode):
  if mode=='entropy':return sum(w*m.entropy(ch) for ch,w in m.children(h,a))
  return -sum(w*m.posterior(ch).max() for ch,w in m.children(h,a))
 histories=[((0,a),(1,b)) for a in range(4) for b in range(4)]
 best=min(range(2,6),key=lambda a:sum(m.mass(h).sum()*score(h,a,'entropy') for h in histories))
 lookup={mode:{h:min(range(2,6),key=lambda a:score(h,a,mode)) for h in histories} for mode in ['entropy','accuracy']}
 out={};random=r.integers(2,6,TEST)
 for p in POL:
  probs=[];acts=[]
  for i,row in enumerate(y):
   h=((0,int(row[0])),(1,int(row[1])))
   if p.startswith('fixed'):a=POL.index(p)+2
   elif p=='best_fixed':a=best
   elif p=='random':a=int(random[i])
   else:a=lookup[p.split('_')[1]][h]
   acts.append(a);probs.append(m.posterior(h+((a,int(row[a])),)))
  probs=np.array(probs);acts=np.array(acts);ok=probs.argmax(1)==x
  out[p]={'accuracy':float(ok.mean()),'logloss':float(-np.log2(probs[np.arange(TEST),x]).mean()),'confidence':float(probs.max(1).mean()),'conflict_accuracy':float(ok[conflict].mean()),'agreement_accuracy':float(ok[~conflict].mean()),'conflict_D1':float((acts[conflict]==4).mean()),'agreement_D1':float((acts[~conflict]==4).mean()),'conflict_C':float((acts[conflict]==2).mean()),'agreement_C':float((acts[~conflict]==2).mean()),'actions':{NAMES[a]:float((acts==a).mean()) for a in range(2,6)}}
 m.clear();return dict(seed=seed,conflict_fraction=float(conflict.mean()),metrics=out)
if __name__=='__main__':
 rows=[run(s) for s in SEEDS];summary={g:{p:{k:float(np.mean([r['metrics'][p][k] for r in rr])) for k in rr[0]['metrics'][p] if k!='actions'} for p in POL} for g,rr in [('all',rows),('primary',rows[:12]),('replication',rows[12:])]}
 Path(__file__).with_name('circumpunct_active_perception_129_confirmation_results.json').write_text(json.dumps(dict(seeds=SEEDS,train=TRAIN,test=TEST,runs=rows,summary=summary),indent=2));print('conflict fraction',np.mean([r['conflict_fraction'] for r in rows]));print(json.dumps(summary,indent=1))
