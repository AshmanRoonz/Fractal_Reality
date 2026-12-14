import numpy as np
import matplotlib.pyplot as plt
# Reduced interface model: 64 boundary sites, internal field, external useful signal + noise.
# Boundary geometry is prescribed, not emergent. All modes receive identical inputs.
T=900; N=64; modes=['Open','Fixed','Adaptive']; results=[]
for seed in range(20):
 rng=np.random.default_rng(seed); theta=np.arange(N)*2*np.pi/N
 target=0.6+0.25*np.cos(3*theta); noise=rng.normal(0,.15,(T,N)); noise[250:450]+=rng.normal(0,.9,(200,N)); noise[650:]+=rng.normal(0,.35,(250,N))
 for mode in modes:
  x=np.zeros(N); memory=np.zeros(N); p=np.ones(N); hist=[]
  for t in range(T):
   awake=not 450<=t<650; u=target*awake+noise[t]*awake
   if t==250:x[:16]=0
   if mode=='Open':p[:]=1
   elif mode=='Fixed':p[:]=.25
   else:
    # Predict external signal from slow internal structural state; reject large innovations.
    desired=.08+.92*np.exp(-((u-memory)/.35)**2)
    p+=.15*(desired-p)
   x+=.12*(p*(u-x)+.35*(memory-x)-.08*x) if awake else -.12*x
   if awake:memory+=.015*(x-memory)
   else:memory*=.9998
   hist.append([np.sqrt(np.mean((x-target)**2)),np.mean(p),np.linalg.norm(memory),np.mean(x)])
  results.append((seed,mode,np.array(hist)))
a=np.array([[h for s,m,h in results if m==mode] for mode in modes]); np.savez('/mnt/data/circumpunct_experiment14.npz',data=a,modes=modes)
for mode,h in zip(modes,a):
 print(mode,'baseline RMSE',h[:,200:250,0].mean(),'disturbance RMSE',h[:,300:450,0].mean(),'wake RMSE',h[:,800:900,0].mean(),'memory retention',np.mean(h[:,649,2]/h[:,449,2]),'disturbance permeability',h[:,300:450,1].mean())
fig,ax=plt.subplots(3,1,figsize=(10,8),sharex=True)
for mode,h in zip(modes,a):
 for k,j in enumerate([0,1,2]):ax[k].plot(h[:,:,j].mean(0),label=mode)
for axis,label in zip(ax,['Field error (RMSE)','Mean permeability','Structural memory norm']):
 axis.axvspan(250,450,alpha=.1,color='red');axis.axvspan(450,650,alpha=.1,color='gray');axis.set_ylabel(label);axis.legend(loc='best')
ax[-1].set_xlabel('Iteration');fig.suptitle('Experiment 14 | Selective permeability (20 seeds)');fig.tight_layout();fig.savefig('/mnt/data/circumpunct_experiment14.png',dpi=160)
