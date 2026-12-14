import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
N=24; G=.8; GA=.2; GB=.25; K=.18; BETA=1.; T=150.
OUT=Path(__file__).parent
m=np.fft.fftfreq(N)*N
lap=2-2*np.cos(2*np.pi*m/N)
d=(lap-lap[1])**2
band=.9*d/(d+.006)
ordinary=.9*lap/(lap+.12)

def run(kind, seed, dt=.15, n=32, hop=0.):
 rng=np.random.default_rng(seed)
 x=.035*(rng.normal(size=(n,2,N))+1j*rng.normal(size=(n,2,N)))
 pen={'band':band,'global':band,'diffusive':ordinary,'uncoupled':np.zeros(N),'passive':band}[kind]
 k=0 if kind=='uncoupled' else K
 gain=0 if kind=='passive' else G
 def rhs(x,g):
  a,b=x[:,0],x[:,1]; sat=np.mean(abs(a)**2,axis=1,keepdims=True) if kind=='global' else abs(a)**2
  y=-np.fft.ifft(np.fft.fft(x,axis=-1)*pen,axis=-1)
  y+=1j*hop*(np.roll(x,1,axis=-1)+np.roll(x,-1,axis=-1))
  y[:,0]+=(g-GA-BETA*sat)*a-1j*k*b
  y[:,1]+=-GB*b-1j*k*a
  return y
 def power(x,g):
  a,b=x[:,0],x[:,1]; sat=np.mean(abs(a)**2,axis=1,keepdims=True) if kind=='global' else abs(a)**2
  source=2*g*np.sum(abs(a)**2,axis=1)
  loss=2*(GA*np.sum(abs(a)**2,axis=1)+GB*np.sum(abs(b)**2,axis=1)+BETA*np.sum(sat*abs(a)**2,axis=1)+np.sum(abs(np.fft.fft(x,axis=-1,norm='ortho'))**2*pen,axis=(1,2)))
  return source,loss
 def stats(x):
  a=x[:,0]; f=abs(np.fft.fft(a,axis=-1))**2; tot=f.sum(axis=1); p=f[:,1]; q=f[:,-1]; ch=(p-q)/np.maximum(p+q,1e-30); purity=(p+q)/np.maximum(tot,1e-30)
  energy=np.sum(abs(x)**2,axis=(1,2)); wind=np.rint(np.sum(np.angle(np.roll(a,-1,axis=-1)*a.conj()),axis=1)/(2*np.pi))
  circ=(purity>.9)&(abs(ch)>.9)&(abs(wind)==1)&(energy>1e-5)
  return dict(purity=purity,chirality=ch,energy=energy,winding=wind,circulating=circ)
 def step(x,g):
  p=rhs(x,g); q=rhs(x+dt*p/2,g); r=rhs(x+dt*q/2,g); s=rhs(x+dt*r,g); return x+dt*(p+2*q+2*r+s)/6
 source,loss=power(x,gain); integ=np.zeros((2,n)); E0=np.sum(abs(x)**2,axis=(1,2)); trace=[]
 for t in range(round(T/dt)):
  x=step(x,gain); ns,nl=power(x,gain); integ+=dt*.5*np.array([source+ns,loss+nl]); source,loss=ns,nl
  if (t+1)%round(15/dt)==0:
   s=stats(x); trace.append([(t+1)*dt,float(np.mean(s['energy'])),float(np.mean(s['circulating']))])
 s=stats(x); err=(s['energy']-E0-integ[0]+integ[1])/np.maximum(integ[0]+integ[1],1e-15)
 xx=x.copy(); xx[:,:,:N//4]*=np.exp(1j*rng.uniform(-np.pi,np.pi,size=(n,1,N//4)))
 for _ in range(round(60/dt)): xx=step(xx,gain)
 rec=stats(xx); off=x.copy()
 for _ in range(round(25/dt)): off=step(off,0.)
 current=2*hop*np.imag(x.conj()*np.roll(x,-1,axis=-1)); mean_current=current.mean(axis=(1,2))
 return dict(mean_abs_link_current=float(abs(mean_current).mean()), current_sign_agrees=int(np.sum(s['circulating']&(np.sign(mean_current)==np.sign(s['chirality'])))),n=n,circulation=int(s['circulating'].sum()),plus=int(np.sum(s['circulating']&(s['chirality']>0))),minus=int(np.sum(s['circulating']&(s['chirality']<0))),mean_purity=float(s['purity'].mean()),mean_abs_chirality=float(abs(s['chirality']).mean()),mean_energy=float(s['energy'].mean()),mean_input=float(source.mean()),mean_loss=float(loss.mean()),max_energy_balance_error=float(abs(err).max()),recovery=int(rec['circulating'].sum()),same_direction_recovery=int(np.sum(s['circulating']&rec['circulating']&(np.sign(s['chirality'])==np.sign(rec['chirality'])))),power_off_energy_ratio=float(np.mean(stats(off)['energy']/np.maximum(s['energy'],1e-30))),trace=trace,example_real=x[0,0].real.tolist(),example_imag=x[0,0].imag.tolist(),example_b_real=x[0,1].real.tolist(),example_b_imag=x[0,1].imag.tolist())

def main():
 kinds=['band','global','diffusive','uncoupled','passive']; results={}
 for kind in kinds:
  results[kind]={'primary':run(kind,9513),'replication':run(kind,9514)}
  print(kind,[(v['circulation'],v['plus'],v['minus'],round(v['mean_purity'],3),v['recovery']) for v in results[kind].values()],flush=True)
 results['refinement']=run('band',9513,dt=.075,n=32)
 results['conservative_hopping']={k:run('band',seed,hop=.2) for k,seed in [('primary',9513),('replication',9514)]}
 print('conservative hopping',[(v['circulation'],v['recovery'],v['mean_abs_link_current'],v['current_sign_agrees']) for v in results['conservative_hopping'].values()],flush=True)
 (OUT/'circumpunct_euler_95_results.json').write_text(json.dumps(results,indent=2))
 fig,ax=plt.subplots(2,2,figsize=(11,8),layout='constrained')
 names=['Finite-wave local','Finite-wave global','Ordinary diffusion','Uncoupled','Passive']
 ax[0,0].bar(names,[100*results[k]['primary']['circulation']/32 for k in kinds]); ax[0,0].set_ylabel('Circulating trials (%)'); ax[0,0].tick_params(axis='x',rotation=25)
 for k,l in zip(kinds,names):
  t=np.array(results[k]['primary']['trace']); ax[0,1].plot(t[:,0],t[:,1],label=l)
 ax[0,1].set(xlabel='Time',ylabel='Total squared amplitude'); ax[0,1].legend(fontsize=8)
 s=results['band']['primary']; a=np.array(s['example_real'])+1j*np.array(s['example_imag']); b=np.array(s['example_b_real'])+1j*np.array(s['example_b_imag']); th=np.arange(N)*2*np.pi/N
 ax[1,0].plot(th,a.real,'o-',label='Field A real'); ax[1,0].plot(th,b.real,'o-',label='Field B real'); ax[1,0].set(xlabel='Angle (radians)',ylabel='Amplitude'); ax[1,0].legend()
 ax[1,1].plot(m[np.argsort(m)],band[np.argsort(m)],'o-',label='Finite-wavelength penalty'); ax[1,1].plot(m[np.argsort(m)],ordinary[np.argsort(m)],'o-',label='Diffusion penalty'); ax[1,1].set(xlabel='Angular mode',ylabel='Damping'); ax[1,1].legend(fontsize=8)
 fig.suptitle('Experiment 95: reflection-symmetric driven complex fields'); fig.savefig(OUT/'circumpunct_euler_95.png',dpi=150)
if __name__=='__main__': main()
