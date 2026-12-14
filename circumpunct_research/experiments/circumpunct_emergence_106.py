"""Experiment 106: field-driven structural inquiry with independent validation.
Run beside circumpunct_decoherence_105.py and circumpunct_euler_95.py.
Classical complex oscillator simulation; phase kicks are engineered residual transduction.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np, json, hashlib
from pathlib import Path
from circumpunct_decoherence_105 import step, order, N
P=Path(__file__).parent
MODES=['single','always_split','evidence','decoherence_only','integrated']
L=240; T=4*L; S=24
MASK=np.cos(2*np.pi*np.arange(N)/N)*np.sqrt(2)

def run(seed,case,pulse=.22,threshold=.025,trace=False):
 rng=np.random.default_rng(seed); M=len(MODES); ii=np.arange(M)[:,None]; jj=np.arange(S)[None,:]
 c=rng.integers(0,2,(T,S)); noise=rng.normal(size=(T,S)); means=np.ones((T,2))*.65
 if case=='change':
  means[L:2*L,1]=-.65; means[2*L:3*L]=-.65; means[3*L:,0]=-.65
 if case=='common_change': means[L:2*L]=-.65; means[3*L:]=-.65
 sd=np.full(T,.25); sd[L:2*L]=1.1 if case=='noise' else .25
 y=means[np.arange(T)[:,None],c]+noise*sd[:,None]
 x=.035*(rng.normal(size=(S,2,N))+1j*rng.normal(size=(S,2,N)))
 for _ in range(1000): x=step(x)
 f=abs(np.fft.fft(x[:,0]))**2; wind=np.where(f[:,1]>=f[:,-1],1,-1)
 x=np.repeat(np.repeat(x[None,:,None],M,axis=0),2,axis=2); w=np.broadcast_to(wind[None,:,None],(M,S,2))
 split=np.zeros((M,S),bool); split[1]=True; root=np.zeros(S); child=np.zeros((S,2)); ev=np.zeros(S); dbar=np.zeros((M,S)); switches=np.zeros((M,S),int); inquiries=np.zeros((M,S),int); history=[]; normerr=0.; records=[]; prev='0'*64
 for t in range(T):
  k=c[t]; obs=y[t]; r=root.copy(); q=child[np.arange(S),k].copy(); true=means[t,k]
  pred=np.where(split,q[None,:],r[None,:]); active=np.where(split,k[None,:],0)
  # Observed residual drives an angular phase kick. Opposite contexts have opposite coupling.
  old=x[ii,jj,active].copy(); kick=np.exp(1j*pulse*np.clip(obs[None,:]-pred,-2.5,2.5)[...,None]*(2*k[None,:,None]-1)*MASK)
  new=old*kick[:,:,None,:]; normerr=max(normerr,float(np.max(abs(np.sum(abs(new)**2,axis=(-1,-2))-np.sum(abs(old)**2,axis=(-1,-2)))))); x[ii,jj,active]=new
  coh=order(new[...,0,:],w[ii,jj,active]); best_coh=np.maximum(coh,order(new[...,0,:],-w[ii,jj,active])); dbar=.95*dbar+.05*(1-coh)
  # Training and independent prequential validation are disjoint time steps.
  if t%2==0:
   root+=.13*(obs-root); child[np.arange(S),k]+=.23*(obs-q)
  else:
   ev=.94*ev+.06*((obs-r)**2-(obs-q)**2)
  for _ in range(2):x=step(x)
  before=split.copy(); inquiry=np.zeros_like(split)
  if (t+1)%16==0 and t>=48:
   inquiry[2]=True; inquiry[3]=dbar[3]>threshold; inquiry[4]=dbar[4]>threshold
   split[2]=np.where(split[2],ev>.025,ev>.10)
   # Coherence-only has no truth gate, with hysteresis to avoid immediate merging.
   split[3]=np.where(split[3],dbar[3]>.006,dbar[3]>threshold)
   split[4]=np.where(split[4],ev>.025,(dbar[4]>threshold)&(ev>.10))
   made=split&~before; merged=before&~split
   # Structural change inherits existing field; no reset to artificially perfect coherence.
   x[:,:,1]=np.where(made[...,None,None],x[:,:,0],x[:,:,1]); x[:,:,0]=np.where(merged[...,None,None],.5*(x[:,:,0]+x[:,:,1]),x[:,:,0]); switches+=before!=split; inquiries+=inquiry
  history.append(np.stack([(pred-true[None,:])**2,(pred-obs[None,:])**2,coh,dbar,1+before.astype(float),before!=split,inquiry,np.broadcast_to(ev,(M,S)),best_coh],axis=-1))
  if trace:
   rec={'t':t,'context':int(k[0]),'observation':float(obs[0]),'prediction':float(pred[4,0]),'coherence':float(coh[4,0]),'decoherence_average':float(dbar[4,0]),'validation_gain':float(ev[0]),'branches':int(1+split[4,0]),'previous':prev}; prev=hashlib.sha256(json.dumps(rec,sort_keys=True,separators=(',',':')).encode()).hexdigest(); rec['hash']=prev; records.append(rec)
 h=np.array(history); keys=['true_mse','observed_mse','coherence','decoherence_average','branches','switch','inquiry','validation_gain','best_winding_coherence']
 def summ(z):return {k:float(z[...,i].mean()) for i,k in enumerate(keys)}
 out={m:{'overall':summ(h[:,i]),'phases':[summ(h[j*L:(j+1)*L,i]) for j in range(4)],'stable_phases':[summ(h[(j+1)*L-80:(j+1)*L,i]) for j in range(4)],'mean_switches':float(switches[i].mean()),'mean_inquiries':float(inquiries[i].mean()),'seed_mse':h[:,i,:,0].mean(0).tolist()} for i,m in enumerate(MODES)}
 return out,normerr,h.mean(2).tolist(),records

def main():
 result={}; maxerr=0
 for label,seed,case,pulse,threshold in [('primary',10601,'change',.22,.025),('replication',10602,'change',.22,.025),('noise',10603,'noise',.22,.025),('common_change',10604,'common_change',.22,.025),('no_phase_coupling',10601,'change',0.,.025),('weak_coupling',10601,'change',.12,.025)]:
  r,e,h,rec=run(seed,case,pulse,threshold,label=='primary'); result[label]=r; maxerr=max(maxerr,e)
  if rec:(P/'circumpunct_emergence_106_trace.json').write_text(json.dumps({'records':rec,'mean_by_cycle':h,'modes':MODES,'columns':['true_mse','observed_mse','coherence','decoherence_average','branches','switch','inquiry','validation_gain','best_winding_coherence']},indent=1))
  print(label,flush=True)
  for m,v in r.items():print(m,round(v['overall']['true_mse'],4),round(v['overall']['coherence'],4),[round(p['branches'],3) for p in v['stable_phases']],round(v['mean_switches'],2),round(v['mean_inquiries'],2),[round(p['decoherence_average'],3) for p in v['stable_phases']],flush=True)
  (P/'circumpunct_emergence_106_results.json').write_text(json.dumps({'seeds_per_case':S,'cycles_per_trajectory':T,'phase_length':L,'max_phase_kick_norm_error':maxerr,'results':result},indent=2))
if __name__=='__main__':main()
