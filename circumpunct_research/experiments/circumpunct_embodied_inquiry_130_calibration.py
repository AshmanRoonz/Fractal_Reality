"""Follow-up: use known clamped component to estimate shared sensory inversion.
Assumes known individual noise and shared inversion model. Calibration has extra cost.
"""
from circumpunct_embodied_inquiry_130 import N,K,X,TRAIN,TEST,likelihood
import numpy as np,json
from pathlib import Path
SEEDS=list(range(13051,13075)); BUDGET=20
POL=['naive','learned_16','learned_128','known_distortion','random_known']
def run(seed,shared):
 r=np.random.default_rng(seed); noise=.08; edges=r.uniform(.07,.25,N-1)
 true=likelihood(edges,noise,shared)
 cal=X[r.choice(K,TRAIN,p=true[N,0])]; corr=(cal[:,:-1]*cal[:,1:]).mean(0)/(1-2*noise)**2
 est=np.clip((1-corr)/2,.015,.49)
 # known clamped bit readout, generated independently of root; marginal error p
 errors=r.random(128)<(noise+(1-2*noise)*shared)
 estimates={k:float(np.clip((errors[:k].mean()-noise)/(1-2*noise),0,.49)) for k in [16,128]}
 models={p:likelihood(est,noise,d) for p,d in [('naive',0),('learned_16',estimates[16]),('learned_128',estimates[128]),('known_distortion',shared),('random_known',shared)]}
 roots=r.integers(N,size=TEST);u=r.random((TEST,BUDGET,N)); obs=np.empty_like(u,dtype=int)
 for a in range(N): obs[:,:,a]=(u[:,:,a,None]>np.cumsum(true[a,roots],axis=-1)[:,None,:]).sum(-1).clip(0,K-1)
 random=r.integers(N,size=(TEST,BUDGET)); out={}
 for policy,L in models.items():
  p=np.full((TEST,N),1/N); hist=[]
  for t in range(BUDGET):
   if policy=='random_known':a=random[:,t]
   else:
    joint=p[:,None,:,None]*L[None,:N,:,:]; mass=joint.sum(2); post=joint/np.maximum(mass[:,:,None,:],1e-300)
    a=(joint*np.log2(np.maximum(post,1e-300))).sum((2,3)).argmax(1)
   y=obs[np.arange(TEST),t,a];p*=L[a,:,y];p/=p.sum(1,keepdims=True);ok=p.argmax(1)==roots
   pred=np.einsum('ir,ark->iak',p,L[:N]); actual=true[:N,roots,:].transpose(1,0,2)
   hist.append(dict(accuracy=float(ok.mean()),confidence=float(p.max(1).mean()),logloss=float(-np.log2(p[np.arange(TEST),roots]).mean()),tv=float(.5*np.abs(pred-actual).sum(-1).mean()),confident_wrong=float(((~ok)&(p.max(1)>=.9)).mean())))
  out[policy]=hist
 return dict(seed=seed,shared=shared,estimates=estimates,metrics=out)
def main():
 rows=[run(s,c) for c in [0.,.28] for s in SEEDS];summ={}
 for c in [0.,.28]:
  rr=[x for x in rows if x['shared']==c];summ[str(c)]={p:[{k:float(np.mean([v['metrics'][p][t][k] for v in rr])) for k in rr[0]['metrics'][p][t]} for t in range(BUDGET)] for p in POL}
  print('shared',c,'estimates', {k:round(np.mean([v['estimates'][k] for v in rr]),4) for k in [16,128]})
  for p in POL:
   h=summ[str(c)][p];print(p,'5,10,20',[(t+1,{k:round(v,4) for k,v in h[t].items()}) for t in [4,9,19]])
 Path(__file__).with_name('circumpunct_embodied_inquiry_130_calibration_results.json').write_text(json.dumps(dict(seeds=SEEDS,runs=rows,summary=summ,budget=BUDGET,calibration_cost=[16,128]),indent=2))
if __name__=='__main__':main()
