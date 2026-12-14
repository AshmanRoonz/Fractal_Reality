import numpy as np, json, pathlib, collections
from circumpunct_predictive_boundaries_121 import gen, models, metric
from circumpunct_recursive_perception_120 import motifs,render,perceive,key
P=pathlib.Path(__file__).parent
rows=[]
for i in range(24):
 r=np.random.default_rng(12101+i);l=int(r.integers(3,8))
 for mode in ['structured','iid','ambiguous','bitstream120']:
  if mode=='bitstream120':
   ms=motifs(r);ids=r.integers(0,6,size=900);bits,ns,bs=render(r,ms,ids);notes=np.array(perceive(bits)[0]);l=4;phase=0
  else:notes,ms,phase=gen(r,l,2400,mode)
  if mode not in ['structured','bitstream120']:continue
  chosen,_=models(notes);L=chosen['length'];p=chosen['phase'];a=int(.6*len(notes));b=int(.8*len(notes));truth=set(key(m) for m in ms)
  # vocabulary size not supplied. accept candidates repeated at least 5 times and >= 1% of training segments.
  tr=[key(notes[j:j+L]) for j in range(p,a-L+1,L)]
  ct=collections.Counter(tr);v={k for k,c in ct.items() if c>=max(5,.01*len(tr))}
  # held out phase grid, not ground-truth alignment
  te=[key(notes[j:j+L]) for j in range(p+max(0,(b-p+L-1)//L)*L,len(notes)-L+1,L)]
  rows.append(dict(seed=12101+i,mode=mode,scale=L,phase=p,vocab_size=len(v),recall=len(v&truth)/len(truth),precision=len(v&truth)/max(1,len(v)),test_recognized=sum(k in v for k in te)/max(1,len(te)),test_true_motif=sum(k in truth and k in v for k in te)/max(1,len(te))))
(P/'circumpunct_predictive_boundaries_121_vocab_results.json').write_text(json.dumps(rows,indent=2))
for mode in ['structured','bitstream120']:
 a=[x for x in rows if x['mode']==mode]; print(mode,{k:float(np.mean([x[k] for x in a])) for k in ['vocab_size','recall','precision','test_recognized','test_true_motif']})
