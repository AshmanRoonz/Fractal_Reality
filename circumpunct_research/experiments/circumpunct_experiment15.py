import numpy as np
import matplotlib.pyplot as plt
N=100; T=900
rng=np.random.default_rng(15)
truth=np.zeros(T); truth[350:]=1; truth[700:]=-.5
u=truth[:,None]+rng.normal(0,.12,(T,N)); u[150:180]+=1.5; u[500:530]-=1.5
awake=np.ones(T,bool); awake[600:660]=False
names=['Open','Fixed','Selective','Corrigible']; results=[]
for mode in names:
 m=np.zeros(N); x=m.copy(); evidence=m.copy(); out=[]
 for t in range(T):
  if awake[t]:
   r=u[t]-m; evidence=.96*evidence+.04*r
   if mode=='Open': p=np.ones(N); rate=.12
   elif mode=='Fixed': p=.25; rate=.025
   else:
    p=.05+.95*np.exp(-(r/.4)**2); rate=.08*p
    if mode=='Corrigible':
     gate=np.abs(evidence)>.45; p=np.where(gate,.8,p); rate=np.where(gate,.10,rate)
   m+=rate*r; x+=.25*(p*(u[t]-x)+.3*(m-x))
  else: x*=.96; m*=.9999; evidence*=.96
  out.append(np.stack([x.copy(),m.copy()]))
 results.append(out)
a=np.array(results); err=np.abs(a[:,:,0,:]-truth[None,:,None]); windows=[(150,180),(350,450),(500,530),(660,700),(700,800)]
for i,n in enumerate(names): print(n,[round(err[i,l:r].mean(),3) for l,r in windows],round(np.abs(a[i,659,1]-a[i,599,1]).mean(),4))
np.savez('/mnt/data/circumpunct_experiment15.npz',states=a,truth=truth,input=u,awake=awake,names=names)
fig,ax=plt.subplots(figsize=(11,5)); ax.plot(truth,'k--',label='Environmental state');
for i,n in enumerate(names): ax.plot(a[i,:,0,:].mean(1),label=n)
for l,r in [(150,180),(500,530)]: ax.axvspan(l,r,color='red',alpha=.09)
ax.axvspan(600,660,color='gray',alpha=.2); ax.set(xlabel='Iteration',ylabel='Internal field',title='Experiment 15: transient disturbances and persistent changes'); ax.legend(ncol=3); fig.tight_layout(); fig.savefig('/mnt/data/circumpunct_experiment15.png',dpi=150)
