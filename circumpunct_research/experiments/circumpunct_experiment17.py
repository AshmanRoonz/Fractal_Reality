import numpy as np
import matplotlib.pyplot as plt
N=60; T=800; seeds=40
modes=['Local','Consensus','Verification','Random verification']
windows=[(150,190),(250,330),(380,440),(500,580),(680,760)]
labels=['Transient noise','Global change','Correlated bias','Local change','Global change 2']
results=np.zeros((seeds,4,T)); queries=np.zeros((seeds,4))
for seed in range(seeds):
 r=np.random.default_rng(seed); truth=np.zeros((T,N)); truth[250:]=1; truth[500:,:12]=2; truth[680:]-=1.5
 obs=truth+r.normal(0,.25,(T,N)); obs[150:190]+=1.5; obs[380:440,:48]+=2
 audit=truth+r.normal(0,.25,(T,N)); order=r.random((T,N))
 for k in range(4):
  m=np.zeros(N); q=np.zeros(N); cache=np.zeros(N); age=np.full(N,1000)
  for t in range(T):
   u=obs[t]; q=.9*q+.1*(u-m); age+=1
   if k==0: m+=.08*(u-m)
   elif k==1: m+=.08*(.3*u+.7*np.repeat(u.reshape(5,12).mean(1),12)*.5+.35*u.mean()-m)
   else:
    # Equal audit budgets; disagreement-directed versus random allocation.
    ids=np.argsort(np.abs(q) if k==2 else order[t])[-6:]; cache[ids]=audit[t,ids]; age[ids]=0; queries[seed,k]+=6
    # Independent verification is local; propagate group evidence only when locally consistent.
    fresh=age<15; group=np.zeros(N)
    for g in range(5):
     sl=slice(g*12,(g+1)*12); v=cache[sl][fresh[sl]]; group[sl]=np.median(v) if len(v) else np.nan
    v=cache[fresh]; global_v=np.median(v) if len(v) else np.nan
    target=m.copy(); target[fresh]=cache[fresh]
    use=(~fresh)&(np.abs(u-group)<.5); target[use]=group[use]
    use2=(~fresh)&(~use)&(np.abs(u-global_v)<.5); target[use2]=global_v
    m+=.15*(target-m)
   results[seed,k,t]=np.abs(m-truth[t]).mean()
means=np.array([results[:,:,a:b].mean((0,2)) for a,b in windows]); print(means); print('overall',results.mean((0,2))); print('queries',queries.mean(0))
np.savez('/mnt/data/circumpunct_experiment17.npz',errors=results,windows=windows,means=means,queries=queries)
fig,ax=plt.subplots(figsize=(11,4.8))
for k,name in enumerate(modes): ax.plot(results[:,k].mean(0),label=name)
for (a,b),label in zip(windows,labels): ax.axvspan(a,b,alpha=.08,color='gray'); ax.text((a+b)/2,1.55,label,rotation=90,ha='center',va='top',fontsize=8)
ax.set(xlabel='Iteration',ylabel='Mean absolute error',title='Experiment 17 | Fractal truth resolution',ylim=(0,1.65)); ax.legend(loc='upper left',ncol=2); fig.tight_layout(); fig.savefig('/mnt/data/circumpunct_experiment17.png',dpi=160)
