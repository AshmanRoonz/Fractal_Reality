"""Classical phase decoherence as a revision cost. Uses 95 ring equations, not full 104."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,json
from pathlib import Path
from circumpunct_euler_95 import N,G,GA,GB,K,BETA,band
P=Path(__file__).parent
MODES=['truth','metabolic','coherence_gate','integrated','coherence_only']; A=np.array([0.,.15,.5,1.]); S=24; T=900; PH=300; DT=.15

def rhs(x):
 a,b=x[...,0,:],x[...,1,:]; y=-np.fft.ifft(np.fft.fft(x,axis=-1)*band,axis=-1)+.2j*(np.roll(x,1,axis=-1)+np.roll(x,-1,axis=-1)); y[...,0,:]+=(G-GA-BETA*abs(a)**2)*a-1j*K*b; y[...,1,:]+=-GB*b-1j*K*a; return y

def step(x):
 p=rhs(x); q=rhs(x+DT*p/2); r=rhs(x+DT*q/2); s=rhs(x+DT*r); return x+DT*(p+2*q+2*r+s)/6

def order(a,wind):
 theta=2*np.pi*np.arange(N)/N; return abs(np.mean(a/np.maximum(abs(a),1e-12)*np.exp(-1j*wind[...,None]*theta),axis=-1))

def run(seed,case,pulse=4.,lam=.65):
 rng=np.random.default_rng(seed); M=len(MODES); x=.035*(rng.normal(size=(S,2,N))+1j*rng.normal(size=(S,2,N)))
 for _ in range(1000):x=step(x)
 f=abs(np.fft.fft(x[:,0]))**2; wind=np.where(f[:,1]>=f[:,-1],1,-1); x=np.repeat(x[None],M,axis=0); wind=np.repeat(wind[None],M,axis=0)
 ctx=rng.integers(0,4,(T,S)); u=rng.random((T,S)); base=np.array([.15,.85,.15,.85]); target=np.tile(base,(T,S,1))
 if case=='reversal':target[PH:2*PH,:,0:2]=1-base[:2];target[2*PH:,:,0:2]=base[:2]
 noise=np.full(T,.06); noise[PH:2*PH]=.26 if case=='noise' else .06
 truth=target[np.arange(T)[:,None],np.arange(S),ctx]; obs=(u<(truth*(1-2*noise[:,None])+noise[:,None])).astype(float)
 q=np.full((S,4),.5); pred=np.full((M,S,4),.5); idx=np.arange(S); mi=np.arange(M)[:,None]; hist=[]; masks=np.array([np.roll(np.r_[np.ones(6),-np.ones(6),np.zeros(12)],6*i) for i in range(4)]); maxerr=0.
 for t in range(T):
  c=ctx[t]; p=pred[mi,idx,c]; true=truth[t]; q[idx,c]+=.12*(obs[t]-q[idx,c]); goal=q[idx,c][None,:]; delta=(goal-p)[...,None]*A; oldC=order(x[...,0,:],wind)
  rot=np.exp(1j*pulse*delta[...,None]*masks[c][None,:,None,:]); cand=x[:,:,None,0,:]*rot; newC=order(cand,wind[...,None]); d=np.maximum(oldC[...,None]-newC,0); benefit=(p-goal)[...,None]**2-(p[...,None]+delta-goal[...,None])**2; cost=.055*abs(delta)
  scores=np.empty_like(benefit); scores[0]=benefit[0]; scores[1]=benefit[1]-cost[1]; scores[2]=np.where(d[2]<=.025,benefit[2],-np.inf); scores[3]=benefit[3]-cost[3]-lam*d[3]; scores[4]=-d[4]-.000001*A
  a=scores.argmax(-1); change=delta[mi,idx,a]; loss=d[mi,idx,a]; norm=np.sum(abs(x)**2,axis=(-1,-2)); x*=rot[mi,idx,a][:,:,None,:]; maxerr=max(maxerr,float(np.max(abs(np.sum(abs(x)**2,axis=(-1,-2))-norm)))); pred[mi,idx,c]+=change; post=order(x[...,0,:],wind)
  for _ in range(3):x=step(x)
  recovered=order(x[...,0,:],wind); hist.append(np.stack([(p-true)**2,(p-obs[t])**2,((p>=.5)==(true>=.5)),oldC,post,recovered,loss,abs(change),a>0,c[None,:]+np.zeros((M,S)),np.sum(abs(x)**2,axis=(-1,-2))],axis=-1))
 h=np.array(hist); keys=['excess_brier','observed_brier','correct_direction','pre_coherence','post_coherence','recovered_coherence','decoherence_cost','revision','update_fraction','context','intensity']
 def summary(z,mask=None):
  if mask is not None:z=z[mask]
  return {k:float(z[...,i].mean()) for i,k in enumerate(keys) if k!='context'}
 out={}
 for i,m in enumerate(MODES):
  v=h[:,i];out[m]={'overall':summary(v),'phases':[summary(v[j*PH:(j+1)*PH]) for j in range(3)],'affected_early':summary(v[PH:PH+75],v[PH:PH+75,:,9]<2),'affected_late':summary(v[2*PH-75:2*PH],v[2*PH-75:2*PH,:,9]<2),'per_seed_excess_brier':v[...,0].mean(0).tolist()}
 return out,maxerr,h.mean(2).tolist(),keys

def main():
 result={};err=0
 for label,seed,case,pulse,lam in [('primary_reversal',10500,'reversal',4.,.65),('replication_reversal',10501,'reversal',4.,.65),('noise_only',10502,'noise',4.,.65),('strong_coupling',10503,'reversal',8.,.65),('weak_coupling',10503,'reversal',2.,.65),('no_coupling',10503,'reversal',0.,.65)]:
  r,e,h,keys=run(seed,case,pulse,lam); result[label]=r; err=max(err,e)
  if label=='primary_reversal':(P/'circumpunct_decoherence_105_trace.json').write_text(json.dumps(dict(modes=MODES,columns=keys,mean_by_cycle=h)))
  print(label,[(m,round(v['overall']['excess_brier'],4),round(v['overall']['post_coherence'],4),round(v['overall']['decoherence_cost'],5),round(v['affected_late']['correct_direction'],3),round(v['overall']['revision'],4)) for m,v in r.items()],flush=True)
  (P/'circumpunct_decoherence_105_results.json').write_text(json.dumps(dict(seeds_per_condition=S,events_per_trajectory=T,phase_length=PH,actions=A.tolist(),max_phase_pulse_norm_error=err,results=result),indent=2))
if __name__=='__main__':main()
