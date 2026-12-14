"""Experiment 7: detected groups with reciprocal phase feedback. Run with OPENBLAS_NUM_THREADS=1.
Groups are fixed after discovery. Dimensionless oscillator model, not a physical field theory."""
import numpy as np,json
from pathlib import Path
from scipy.cluster.hierarchy import linkage,fcluster
from scipy.spatial.distance import squareform
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
N=64; dt=.05; K=1.6; UP=2.; DOWN=1.5; K2=1.2
MODES=('readout','recursive','shuffled','flat')
def base(th,w,om):
 c=np.cos(th);s=np.sin(th);target=.5*(1+np.outer(c,c)+np.outer(s,s));np.fill_diagonal(target,0);target*=.5*N*(N-1)/target.sum();w+=dt/4*(target-w)
 return om+K/N*(c*(w@s)-s*(w@c))
def stats(ph):
 ph=np.array(ph);z=np.exp(1j*ph);return abs(z.T@z.conj()/len(z)),(ph[-1]-ph[0])/((len(ph)-1)*4*dt)
def discover(seed):
 rng=np.random.default_rng(seed);om=rng.uniform(-1,1,N);th=rng.uniform(-np.pi,np.pi,N);w=np.full((N,N),.5);np.fill_diagonal(w,0);a=[];b=[]
 for step in range(3000):
  th+=dt*base(th,w,om)
  if step%4==0:
   if 1800<=step<2400:a.append(th.copy())
   if 2400<=step:b.append(th.copy())
 ca,fa=stats(a);cb,fb=stats(b)
 d=np.maximum.reduce([(1-ca)/.1,(1-cb)/.1,abs(fa[:,None]-fa[None,:])/.025,abs(fb[:,None]-fb[None,:])/.025]);d=(d+d.T)/2;np.fill_diagonal(d,0)
 lab=fcluster(linkage(squareform(d,checks=False),method='complete'),1,criterion='distance');gs=[np.flatnonzero(lab==l) for l in np.unique(lab)];gs=[g for g in gs if len(g)>=3 and np.ptp(om[g])>=.10];gs.sort(key=lambda g:om[g].mean());return th,w,om,gs
def metrics(ph,gs,om):
 ph=np.array(ph);coh,freq=stats(ph);z=np.exp(1j*ph);zg=np.stack([z[:,g].mean(1) for g in gs],1);p=np.unwrap(np.angle(zg),axis=0);cg,fg=stats(p);iu=np.triu_indices(len(gs),1);m=np.array([om[g].mean() for g in gs]);eligible=abs(m[:,None]-m[None,:])[iu]>.10;lock=(cg[iu]>=.9)&(abs(fg[:,None]-fg[None,:])[iu]<.025);inside=[]
 for g in gs:
  ii=np.triu_indices(len(g),1);f=freq[g];inside.extend(((coh[np.ix_(g,g)][ii]>=.9)&(abs(f[:,None]-f[None,:])[ii]<.025)).tolist())
 return dict(inner_coherence=float(abs(zg).mean()),inner_locked=float(np.mean(inside)),group_locked=float(lock[eligible].mean()) if eligible.any() else None,group_freq_sd=float(np.std(fg)),group_coherence=float(abs(np.exp(1j*p).mean(1)).mean()),eligible_pairs=int(eligible.sum()))
def run(seed,initial,mode):
 th,w,om,gs=initial;th=th.copy();w=w.copy();rng=np.random.default_rng(seed+10000);selected=np.concatenate(gs);active=gs
 if mode=='shuffled':active=np.split(rng.permutation(selected),np.cumsum([len(g) for g in gs])[:-1])
 M=len(active);freq=np.array([om[g].mean() for g in active]);p=np.angle([np.exp(1j*th[g]).mean() for g in active]);B=np.zeros((M,N));A=np.zeros((M,N))
 for i,g in enumerate(active):B[i,g]=1/len(g);A[i,g]=1
 reset=np.random.default_rng(seed+20000);ix=reset.choice(N,N//4,replace=False);reset_phase=reset.uniform(-np.pi,np.pi,len(ix));samples={'pre':[],'post':[]};trace=[]
 for step in range(3200):
  if step==1600:th[ix]=reset_phase
  z=np.exp(1j*th);Z=B@z;P=np.exp(1j*p);p+=dt*(freq+UP*np.imag(Z*P.conj())+K2*np.imag(P.mean()*P.conj()));v=base(th,w,om)
  if mode in ('recursive','shuffled'):v+=DOWN*(A.T@np.imag(P*Z.conj()))
  elif mode=='flat':v[selected]+=DOWN*np.imag(z[selected].mean()*z[selected].conj())
  th+=dt*v
  if step%4==0:
   if 1000<=step<1600:samples['pre'].append(th.copy())
   if 2600<=step:samples['post'].append(th.copy())
   gz=np.array([np.exp(1j*th[g]).mean() for g in gs]);trace.append([step*dt,float(abs(gz).mean()),float(abs(np.exp(1j*np.angle(gz)).mean())),float(abs(np.exp(1j*th).mean()))])
 return dict(seed=seed,mode=mode,group_sizes=[len(g) for g in gs],**{k:metrics(v,gs,om) for k,v in samples.items()},trace=trace)
def main():
 results=[];discovery=[]
 for seed in range(12):
  init=discover(seed);gs=init[-1];discovery.append(dict(seed=seed,groups=[g.tolist() for g in gs]));print('seed',seed,'sizes',[len(g) for g in gs],flush=True)
  if len(gs)<2:continue
  for mode in MODES:results.append(run(seed,init,mode))
 (OUT/'circumpunct_recursive_results.json').write_text(json.dumps(dict(parameters=dict(N=N,dt=dt,K=K,up=UP,down=DOWN,K2=K2),discovery=discovery,results=results),indent=1))
 for mode in MODES:
  rr=[r for r in results if r['mode']==mode];print(mode,len(rr),[(win,{k:round(float(np.mean([r[win][k] for r in rr if r[win][k] is not None])),4) for k in ('inner_coherence','inner_locked','group_locked','group_freq_sd','group_coherence')}) for win in ('pre','post')],flush=True)
 if not results:return
 fig,ax=plt.subplots(1,2,figsize=(10,4),constrained_layout=True)
 for mode in MODES:
  rr=[r for r in results if r['mode']==mode];arr=np.array([r['trace'] for r in rr]);t=arr[0,:,0]
  for j,col in enumerate((1,2)):
   val=arr[:,:,col];ax[j].plot(t,val.mean(0),label=mode);ax[j].fill_between(t,val.mean(0)-val.std(0)/np.sqrt(len(rr)),val.mean(0)+val.std(0)/np.sqrt(len(rr)),alpha=.12)
 for j,title in enumerate(('Within discovered groups','Between group phases')):
  ax[j].axvline(80,color='gray',ls='--');ax[j].set(xlabel='Time after discovery',ylabel='Coherence',ylim=(0,1.03),title=title);ax[j].legend(fontsize=8)
 fig.suptitle('Recursive feedback: matched seeds; 25% phase reset at t=80');fig.savefig(OUT/'circumpunct_recursive_test.png',dpi=170)
if __name__=='__main__':main()
