import numpy as np
import matplotlib.pyplot as plt
N,T,S=60,1600,40
names=['Punitive','Concealment advantage','Correction-safe','Correction-safe + challenge reward']
# actions: correct or conceal, challenge or conform; separate learned values
out=np.zeros((4,S,T,3))
for seed in range(S):
 rng=np.random.default_rng(seed)
 truth=rng.integers(0,2,(T,N)); obs=truth^(rng.random((T,N))<.15); evidence=truth^(rng.random((T,N))<.05)
 consensus=np.repeat(rng.integers(0,2,(T,1)),N,axis=1); audit=rng.random((T,N))<.25; check=truth^(rng.random((T,N))<.05)
 u=rng.random((T,N,2))
 for k in range(4):
  q=np.zeros((2,N,2)); idx=np.arange(N)
  for t in range(T):
   # correction opportunity: new evidence contradicts initial honest report
   eligible=obs[t]!=evidence[t]; dissent=evidence[t]!=consensus[t]
   p=1/(1+np.exp(np.clip((q[:,:,0]-q[:,:,1])/.12,-60,60))); p=.04+.92*p
   a=u[t].T<p; correct=a[0]&eligible; challenge=a[1]&dissent
   report=np.where(correct,evidence[t],obs[t]); verified=report==check[t]
   # punitive penalizes admission; concealment pays private reputation benefit; safe rewards verified correction and penalizes detected concealment
   r0=np.where(correct,[-.65,-.2,.25,.25][k], [0,.25,0,0][k])-audit[t]*(~verified)*[.8,.3,.8,.8][k]
   # challenge incurs social cost unless protected; reward only when audit supports dissent
   r1=np.where(challenge,[-.45,-.35,0,.0][k],0.)+challenge*audit[t]*(evidence[t]==check[t])*[0,0,.25,1.2][k]-challenge*audit[t]*(evidence[t]!=check[t])*.3
   for j,(mask,r) in enumerate([(eligible,r0),(dissent,r1)]):
    ix=idx[mask]; act=a[j,mask].astype(int); q[j,ix,act]+=.08*(r[mask]-q[j,ix,act])
   out[k,seed,t]=[correct.sum()/max(1,eligible.sum()),challenge.sum()/max(1,dissent.sum()),(report==truth[t]).mean()]
np.savez('/mnt/data/circumpunct_experiment20.npz',results=out,names=names)
final=out[:,:,-300:].mean(axis=2)
print(final.mean(axis=1)); print(final.std(axis=1,ddof=1)/np.sqrt(S))
fig,axs=plt.subplots(1,3,figsize=(14,4),layout='constrained')
for j,ax in enumerate(axs):
 for k,n in enumerate(names):
  y=out[k,:,:,j].mean(axis=0); ax.plot(np.arange(49,T),np.convolve(y,np.ones(50)/50,'valid'),label=n)
 ax.set(title=['Correction when evidence disagrees','Challenge when evidence disagrees','Final report accuracy'][j],xlabel='Iteration',ylim=(0,1)); ax.grid(alpha=.2)
axs[0].legend(fontsize=8); fig.savefig('/mnt/data/circumpunct_experiment20.png',dpi=150)
