import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
out=Path(__file__).parent
# Paired random environments; agents learn action values from realized rewards.
R,N,T=60,60,1800
names=['Private incentives','Audits only','Shared benefit','Combined']
results=[]
for mode in range(4):
 rng=np.random.default_rng(1901)
 q=np.zeros((R,N,2)); hist=[]
 for t in range(T):
  truth=rng.choice([-1,1],size=(R,5,1)); truth=np.broadcast_to(truth,(R,5,12)).reshape(R,N)
  signal=truth*np.where(rng.random((R,N))<.15,-1,1)
  benefit=rng.uniform(.15,.55,(R,N)); audit=rng.random((R,N))<.25
  audit_signal=signal*np.where(rng.random((R,N))<.1,-1,1)
  explore=rng.random((R,N)); random_action=rng.integers(0,2,(R,N)); tie=rng.random((R,N))<.5
  action=np.where(explore<.06,random_action,np.where(q[:,:,0]==q[:,:,1],tie,q[:,:,1]>q[:,:,0])).astype(int)
  report=signal*(1-2*action)
  group_accuracy=(report==truth).reshape(R,5,12).mean(2)
  # shared return paid equally to each group member, not an individual honesty bonus
  reward=benefit*action
  if mode in (1,3): reward=reward-1.8*(audit & (report!=audit_signal))
  if mode in (2,3): reward=reward+4*np.repeat(group_accuracy,12,axis=1)
  # opportunity to correct after an audit: record revised report, no additional penalty
  revised=np.where(audit,audit_signal,report)
  selected=np.take_along_axis(q,action[:,:,None],axis=2)[:,:,0]
  np.put_along_axis(q,action[:,:,None],(selected+.035*(reward-selected))[:,:,None],axis=2)
  hist.append(np.stack([(action==0).mean(1),(report==truth).mean(1),(revised==truth).mean(1),reward.mean(1)],axis=1))
 results.append(np.array(hist))
a=np.array(results); np.savez_compressed(out/'circumpunct_experiment19.npz',results=a,names=names)
for name,x in zip(names,a):
 z=x[-300:].mean(0); print(name, np.round(z.mean(0),4), 'SE',np.round(z.std(0,ddof=1)/np.sqrt(R),4))
fig,ax=plt.subplots(figsize=(10,5));
for name,x in zip(names,a):
 y=x[:,:,0].mean(1); ax.plot(np.arange(49,T),np.convolve(y,np.ones(50)/50,'valid'),label=name)
ax.set(xlabel='Iteration',ylabel='Honest reports (fraction)',ylim=(0,1),title='Experiment 19 | Learned reporting strategies'); ax.legend(); fig.tight_layout(); fig.savefig(out/'circumpunct_experiment19.png',dpi=160)
