import numpy as np
import matplotlib.pyplot as plt
# 60 constituents, 5 groups, 9 verification sources, 40 paired trials
T=600; N=60; S=9; trials=40
modes=['Consensus','Equal verification','Adaptive trust','Adaptive + incentives']
errors=np.zeros((4,trials,T)); trustlog=np.zeros((4,trials,T,S)); lies=np.zeros((4,trials,T))
for seed in range(trials):
 r=np.random.default_rng(seed); truth=np.zeros((T,N)); truth[150:]=1; truth[400:]=-.5; truth[300:400,:12]+=1
 noise=r.normal(0,.2,(T,N)); vn=r.normal(0,.25,(T,N,S)); auditnoise=r.normal(0,.15,(T,N)); audits=r.random((T,N))<.08; choices=r.random((T,N)); draws=r.random((T,N,S)); bias=np.zeros((T,N)); bias[80:120]=1.5; bias[230:290,:48]=1.5
 for k in range(4):
  m=np.zeros(N); w=np.ones(S); reward=np.zeros(N)
  for t in range(T):
   # Strategic reporters choose whether to lie based on expected payoff.
   # External gain .4; expected audit penalty .08*8=.64 in incentive arm.
   deceptive=(np.arange(N)%5==0)&(choices[t]<(.8 if k!=3 else .1))
   u=truth[t]+noise[t]+bias[t]+1.5*deceptive
   v=truth[t,:,None]+vn[t]; v[:,:3]+=1.5; v[:,3:5]+=1.5*(230<=t<290); v[:,5]+=1.5*(t>=400)
   if k==0:
    target=.65*u+.25*np.repeat(u.reshape(5,12).mean(1),12)+.1*u.mean()
   else:
    # Equal budget: 6 sites, 3 source observations per site. All verification arms get same audits.
    idx=np.argsort(abs(u-m))[-6:]; src=np.argsort(draws[t,idx],axis=1)[:,:3]; obs=np.take_along_axis(v[idx],src,axis=1)
    target=u.copy(); weights=w[src] if k>=2 else np.ones_like(obs); target[idx]=(obs*weights).sum(1)/weights.sum(1)
    # Audit is delayed independent noisy reference, available only for audited selected sites.
    for j,i in enumerate(idx):
     if audits[t,i]:
      ref=truth[t,i]+auditnoise[t,i]; target[i]=ref
      if k>=2:
       for s,o in zip(src[j],obs[j]): w[s]=max(.03,.98*w[s]+.02*np.exp(-((o-ref)/.5)**2))
   m=.8*m+.2*target; errors[k,seed,t]=np.mean(abs(m-truth[t])); trustlog[k,seed,t]=w; lies[k,seed,t]=deceptive.mean()
np.savez('/mnt/data/circumpunct_experiment18.npz',errors=errors,trust=trustlog,lies=lies,modes=modes)
for k,name in enumerate(modes): print(name, np.round([errors[k].mean(),errors[k,:,80:120].mean(),errors[k,:,230:290].mean(),errors[k,:,300:400].mean(),errors[k,:,400:].mean(),lies[k].mean()],4))
print('trust',trustlog[2:,:,-1].mean((0,1)))
fig,ax=plt.subplots(2,1,figsize=(11,7));
for k,name in enumerate(modes): ax[0].plot(errors[k].mean(0),label=name)
ax[0].legend(); ax[0].set_ylabel('Mean absolute error'); ax[0].axvspan(230,290,alpha=.12); ax[0].set_title('Experiment 18: paired synthetic trials')
for s in range(S): ax[1].plot(trustlog[2,:,:,s].mean(0),label=f'Source {s+1}')
ax[1].legend(ncol=3); ax[1].set_ylabel('Learned reliability weight'); ax[1].set_xlabel('Iteration'); fig.tight_layout(); fig.savefig('/mnt/data/circumpunct_experiment18.png',dpi=150)
