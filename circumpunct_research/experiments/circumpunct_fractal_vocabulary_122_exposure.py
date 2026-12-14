import numpy as np,json,collections,pathlib
from circumpunct_fractal_vocabulary_122 import generate,candidates
P=pathlib.Path(__file__).parent
rows=[]
for seed in range(12201,12225):
 for mode in ['fixed','variable']:
  r=np.random.default_rng(seed);_,v,_=generate(r,mode); motifs=v[0]; ids=r.integers(0,len(motifs),4000); x=[]; truth=[]
  for k in ids:
   start=len(x);x.extend(motifs[k]);truth.append((start,len(x)))
  x=np.array(x);_,x=np.unique(x,return_inverse=True); n=len(x);ch,flat,ft,_=candidates(x);val,kind,L,off,bd,te=ch; accept=flat-val>=.065
  bd=np.unique(np.r_[bd,n]); pred={(int(i),int(j)) for i,j in zip(bd[:-1],bd[1:]) if i>=.8*n} if accept else set(); actual={(i,j) for i,j in truth if i>=.8*n};hits=len(pred&actual)
  # Control: true organizational boundaries supplied, dictionary learned from repeated training observations only.
  tr=collections.Counter(tuple(x[i:j]) for i,j in truth if j<=.6*n); oracle={k for k,c in tr.items() if c>=5};
  rows.append(dict(seed=seed,mode=mode,accept=bool(accept),recall=hits/len(actual),precision=hits/max(1,len(pred)),val_gain=flat-val,test_gain=ft-te,oracle_vocab_size=len(oracle),oracle_coverage=sum(tuple(x[i:j]) in oracle for i,j in actual)/len(actual)))
(P/'circumpunct_fractal_vocabulary_122_exposure_results.json').write_text(json.dumps(rows,indent=2))
for mode in ['fixed','variable']:
 a=[z for z in rows if z['mode']==mode];print(mode,{k:float(np.mean([z[k] for z in a])) for k in ['accept','recall','precision','oracle_vocab_size','oracle_coverage']})
