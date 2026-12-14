"""Reciprocal graph-wave scanning; not full electromagnetism. Requires exp93 and exp91 example."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,json
from pathlib import Path
from circumpunct_rotation_93 import ring,graph
O=Path(__file__).parent
K=8;M=40;F=32;P=4;T=8
ang=np.arange(K)*2*np.pi/K

def beam(a,m=0):
 b=np.exp(1.5*np.cos(ang-a))*np.exp(1j*m*ang);return b/np.linalg.norm(b)
def measure(U,beams):
 A=np.concatenate([(U@b)*(U@b.conj()) for b in beams]);B=np.concatenate([A.real,A.imag]);W=np.linalg.solve(B.T@B+.015*np.mean(np.sum(B*B,axis=0))*np.eye(M),B.T);return B,W
def data(rng,p,n,noise):
 ids=rng.integers(M,size=n);mask=np.argsort(rng.random((n,F)),axis=1)[:,:8];cue=np.take_along_axis(p[ids],mask,axis=1)*np.where(rng.random((n,8))<noise,-1,1);s=np.mean(p[:,mask].transpose(1,0,2)*cue[:,None,:],axis=2);return ids,s,np.exp(4*(s-1)).T
def hit(bw,g,ids,eps,noise):
 B,W=bw;return np.argmax(W@(B@g+noise*eps),axis=0)==ids

def main():
 rows=[];order=ring();fam=np.tile(np.arange(K),5)
 for seed in range(24):
  rng=np.random.default_rng(94000+seed);H,src,tip,_=graph(order,0,0,.12,95000+seed);d,Q=np.linalg.eigh(H);U=np.einsum('sk,tk,ok->tso',Q[src],np.exp(-1j*np.outer(np.linspace(2,10,T),d)),Q[tip].conj(),optimize=True)
  base=rng.choice([-1,1],(K,F));p=base[fam]*np.where(rng.random((M,F))<.24,-1,1)
  cfg={'uniform':[np.ones(K)/np.sqrt(K)]*P,'fixed':[beam(0)]*P,'scan':[beam(a) for a in ang[::2]],'reverse_scan':[beam(-a) for a in ang[::2]],'helical':[beam(a,1) for a in ang[::2]],'random_phase':[np.exp(1j*rng.uniform(0,2*np.pi,K))/np.sqrt(K) for _ in range(P)]}
  for m in (0,1,-1):
   for k in range(2):cfg[f'candidate_{m}_{k}']=[beam(ang[(k+2*j)%K],m) for j in range(P)]
  mats={k:measure(U,v) for k,v in cfg.items()};ref=np.sqrt(np.mean(mats['scan'][0]**2));names=[k for k in cfg if k.startswith('candidate')]
  # Coarse context from separate 8 family prototypes (grouping supplied).
  cent=np.sign(np.array([p[fam==k].sum(0) for k in range(K)]))
  # Here group uses aggregate similarity scores, an idealized side channel.
  def group(s):return np.argmax(np.stack([s[:,fam==k].mean(1) for k in range(K)],axis=1),axis=1)
  ids,s,g=data(rng,p,400,.1);eps=rng.normal(size=(2*P*T,len(ids)));grp=group(s);train=np.stack([hit(mats[k],g,ids,eps,ref) for k in names]);best=int(np.argmax(train.mean(1)));chosen=np.array([np.argmax(train[:,grp==k].mean(1)) if np.any(grp==k) else best for k in range(K)])
  for n in (0,.1,.25):
   ids,s,g=data(rng,p,600,n);eps=rng.normal(size=(2*P*T,len(ids)));grp=group(s)
   for q in (.25,1.,3.):
    scores={k:float(hit(mats[k],g,ids,eps,ref*q).mean()) for k in cfg if not k.startswith('candidate')};cand=np.stack([hit(mats[k],g,ids,eps,ref*q) for k in names]);scores.update(global_learned=float(cand[best].mean()),context_learned=float(cand[chosen[grp],np.arange(len(ids))].mean()),direct=float((np.argmax(s,axis=1)==ids).mean()));rows.append(dict(seed=seed,cue_noise=n,receiver_noise=q,**scores))
  if seed in (0,7,15,23):print('completed seed',seed,flush=True)
 def agg(rr):return [dict(cue_noise=n,receiver_noise=q,**{k:float(np.mean([r[k] for r in rr if r['cue_noise']==n and r['receiver_noise']==q])) for k in rr[0] if k not in ('seed','cue_noise','receiver_noise')}) for n in (0,.1,.25) for q in (.25,1.,3.)]
 result={'primary':agg(rows[:144]),'replication':agg(rows[144:]),'trials':rows,'notes':'40 memories; 8 visible features of 32; four equal-energy probes with eight time samples; fixed geometry, content-dependent scattering, calibrated receiver, supplied family grouping, ideal side channel for context policy. Absolute receiver noise shared across strategies.'}
 (O/'circumpunct_rotating_attention_94_results.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='trials'},indent=2))
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 fig,ax=plt.subplots(1,2,figsize=(12,4.8));keys=['uniform','fixed','scan','helical','random_phase','global_learned','context_learned','direct'];labels=['Uniform','Fixed beam','Rotating scan','Phase scan','Random phase','Learned global','Learned context','Direct similarity'];r=result['primary'][4];ax[0].barh(labels,[100*r[k] for k in keys]);ax[0].invert_yaxis();ax[0].set(xlabel='Correct memory (%)',title='10% cue corruption, nominal receiver noise',xlim=(0,100))
 for k,label in zip(['scan','helical','context_learned','direct'],['Rotating scan','Phase scan','Learned context','Direct similarity']):ax[1].plot([0,10,25],[100*r[k] for r in result['primary'] if r['receiver_noise']==1.],marker='o',label=label)
 ax[1].set(xlabel='Cue corruption (%)',ylabel='Correct memory (%)',title='Content retrieval under imperfect cues',ylim=(0,100));ax[1].legend();fig.suptitle('Experiment 94 | Content-gated reciprocal wave scanning');fig.tight_layout();fig.savefig(O/'circumpunct_rotating_attention_94.png',dpi=160)
if __name__=='__main__':main()
