import numpy as np
import matplotlib.pyplot as plt
T=1000; G=5; N=12
modes=['Local','Hierarchical','Robust hierarchy']
def run(seed,mode):
 r=np.random.default_rng(seed); truth=np.zeros((T,G,N)); truth[300:]=1; truth[700:]=-0.7; truth[820:,0]=0.4
 u=truth+r.normal(0,.22,truth.shape); u[120:150]+=2; u[480:540,:3]+=2; u[580:640]=np.nan
 m=np.zeros((G,N)); q=m.copy(); hist=[]
 for t in range(T):
  if t in range(580,640): hist.append(m.copy()); continue
  x=u[t]; e=x-m; q=.98*q+.02*e
  if mode==0: evidence=q
  else:
   group=np.mean(q,axis=1,keepdims=True) if mode==1 else np.median(q,axis=1,keepdims=True)
   root=np.mean(group) if mode==1 else np.median(group)
   evidence=.55*q+.30*group+.15*root
  gate=np.abs(evidence)>.38
  # robust mode requires persistence and retains a local route to correction
  if mode==2: gate=(np.abs(evidence)>.48)|(np.abs(q)>.65)
  rate=np.where(gate,.09,.003)
  m+=rate*np.clip(e,-1.5,1.5); hist.append(m.copy())
 return truth,u,np.array(hist)
windows={'Transient':(120,180),'Global change':(300,400),'Correlated error':(480,570),'Wake':(640,700),'Second change':(700,800),'Local change':(820,920)}
results=np.zeros((3,30,len(windows))); traces=[]
for k in range(3):
 for s in range(30):
  truth,u,h=run(s,k)
  if s==0: traces.append(h)
  for j,(a,b) in enumerate(windows.values()):
   err=np.abs(h[a:b]-truth[a:b]); results[k,s,j]=err[:,0].mean() if j==5 else err.mean()
print(list(windows)); print(results.mean(1).round(3)); print(results.std(1).round(3))
fig,ax=plt.subplots(2,1,figsize=(11,7),layout='constrained')
for k,h in enumerate(traces):
 ax[0].plot(h.mean((1,2)),label=modes[k]); ax[1].plot(h[:,0].mean(1),label=modes[k])
for a,y in zip(ax,[truth.mean((1,2)),truth[:,0].mean(1)]):
 a.plot(y,'k--',label='True state'); a.axvspan(120,150,alpha=.12,color='red'); a.axvspan(480,540,alpha=.12,color='red'); a.axvspan(580,640,alpha=.15,color='gray'); a.legend(ncol=4); a.set_ylabel('Estimated state')
ax[0].set_title('All constituents'); ax[1].set_title('First group (local change at t=820)'); ax[1].set_xlabel('Iteration'); fig.savefig('/mnt/data/circumpunct_experiment16.png',dpi=150)
np.savez('/mnt/data/circumpunct_experiment16.npz',errors=results,modes=modes,windows=list(windows),traces=traces)
