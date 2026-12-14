import numpy as np, json, pathlib, collections
from circumpunct_recursive_perception_120 import render, perceive, motifs, key
P=pathlib.Path(__file__).parent
# Predictive phase models over quantized intervals. Each candidate has the same context order.
# A record is one uninterrupted stream; no motif alignment is supplied to the predictor.
ALPH=31; SHIFT=15; ORDER=2; ALPHA=.15

def models(notes, lengths=range(1,13)):
 d=np.clip(np.diff(notes),-SHIFT,SHIFT)+SHIFT
 y=d[ORDER:]; t=np.arange(ORDER+1,len(notes)) # position of next note
 c=d[1:-1]*ALPH+d[:-2] # two previous intervals, newest first
 n=len(y); a=int(.6*n); b=int(.8*n)
 out=[]
 for l in lengths:
  idx=((t%l)*ALPH**ORDER+c)*ALPH+y
  counts=np.bincount(idx[:a],minlength=l*ALPH**(ORDER+1)).reshape(l,ALPH**ORDER,ALPH)
  # hierarchical backoff to phase-specific unigrams, then pooled uniform prior
  uni=counts.sum(axis=1)+ALPHA; uni=uni/uni.sum(axis=1,keepdims=True)
  probs=(counts+2*uni[:,None,:])/(counts.sum(axis=2,keepdims=True)+2)
  loss=-np.log2(np.maximum(probs[t%l,c,y],1e-20)); marginal=-np.log2(uni[t%l,y]);
  # boundary candidate: least context prediction gain; also record highest conditional surprise
  gain=np.array([(marginal[a:b]-loss[a:b])[t[a:b]%l==j].mean() for j in range(l)])
  surprise=np.array([loss[a:b][t[a:b]%l==j].mean() for j in range(l)])
  out.append(dict(length=l,val=float(loss[a:b].mean()),test=float(loss[b:].mean()),phase=int(np.argmax(surprise)),gain_phase=int(np.argmin(gain)),gain= gain.tolist(),surprise=surprise.tolist()))
 # select on validation only; prefer simplest model within 0.025 bits/note
 best=min(x['val'] for x in out); chosen=next(x for x in out if x['val']<=best+.025)
 # test independent of chosen length; use 1-phase model as flat baseline
 return chosen,out

def gen(r,l,n,mode):
 # motifs have shared pitch alphabet; random transposition per motif.
 # independently drawn identities; no explicit boundary token.
 if mode=='iid':return r.integers(0,8,size=n*l),[],0
 if mode=='ambiguous':
  # observed stream is periodic at scale 2; arbitrary larger grouping is not identifiable
  seq=np.tile([0,3],n*l//2+1)[:n*l];return seq,[],0
 ms=[]
 while len(ms)<6:
  m=r.choice(np.arange(0,8),size=l,replace=False); k=key(m)
  if k not in [key(x) for x in ms]:ms.append(m)
 ids=r.integers(0,len(ms),size=n); notes=[]
 for i in ids:
  m=ms[i]; s=int(r.integers(0,7));notes.extend(m+s)
 cut=int(r.integers(0,l));return np.array(notes[cut:]),ms,(-cut)%l

def metric(chosen,rows,l,phase):
 return {'length':chosen['length'],'phase':chosen['phase'],'gain_phase':chosen['gain_phase'],'true_length':l,'true_phase':phase,'scale_correct':int(chosen['length']==l),'boundary_correct':int(chosen['length']==l and chosen['phase']==phase),'gain_boundary_correct':int(chosen['length']==l and chosen['gain_phase']==phase),'test_bits_per_interval':chosen['test'],'flat_test_bits_per_interval':rows[0]['test'],'candidates':rows}

def run():
 allrows=[]
 for i in range(24):
  r=np.random.default_rng(12101+i); l=int(r.integers(3,8));
  for mode in ['structured','iid','ambiguous']:
   notes,ms,phase=gen(r,l,2400,mode); chosen,rows=models(notes); x=metric(chosen,rows,l,phase); x.update(seed=12101+i,mode=mode,notes=len(notes));allrows.append(x)
  # original experiment 120 synthetic bitstream, four-note scale not supplied to estimator
  ms=motifs(r); ids=r.integers(0,6,size=900); bits,notes,b=render(r,ms,ids); obs,bb=perceive(bits); obs=np.array(obs); ch,rs=models(obs); x=metric(ch,rs,4,0);x.update(seed=12101+i,mode='bitstream120',notes=len(obs),bits=len(bits),exact_note_count=bool(len(obs)==len(notes)));allrows.append(x)
  print(i,l,[(x['mode'],x['length'],x['phase'],x['true_phase']) for x in allrows[-4:]],flush=True)
  (P/'circumpunct_predictive_boundaries_121_results.json').write_text(json.dumps(allrows,indent=2))
 return allrows
if __name__=='__main__':run()
