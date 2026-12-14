import numpy as np,json
from pathlib import Path
from circumpunct_euler_95 import N,G,GA,GB,K,BETA,band
OUT=Path(__file__).parent
R=6; S=16; DT=.2; TH=np.arange(N)*2*np.pi/N
W=np.array([-.8,-.47,-.13,.19,.52,.91]); COUP=.65

def mode(x):
 f=np.fft.fft(x[:,:,0],axis=-1)/N
 return np.where(abs(f[:,:,1])>=abs(f[:,:,-1]),1,-1)
def proj(x,s): return np.mean(x[:,:,0]*np.exp(-1j*s[...,None]*TH),axis=-1)
def step(x,t,w,s,e,kind,dt):
 def rhs(q,time):
  a,b=q[:,:,0],q[:,:,1]
  y=-np.fft.ifft(np.fft.fft(q,axis=-1)*band,axis=-1)+1j*w[None,:,None,None]*q
  y[:,:,0]+=(G-GA-BETA*abs(a)**2)*a-1j*K*b
  y[:,:,1]+=-GB*b-1j*K*a
  if kind!='isolated':
   sp=s if kind in ('spatial','full','wrong') else 0*s
   fr=e if kind in ('temporal','full','wrong') else 0*e
   basis=np.exp(1j*(sp[...,None]*TH+fr[...,None]*time))[:,:,None,:]
   v=q/basis; y+=COUP*(v.mean(axis=1,keepdims=True)-v)*basis
  return y
 p=rhs(x,t); q=rhs(x+dt*p/2,t+dt/2); r=rhs(x+dt*q/2,t+dt/2); u=rhs(x+dt*r,t+dt)
 return x+dt*(p+2*q+2*r+u)/6

def prepare(seed,dt):
 rng=np.random.default_rng(seed); x=.035*(rng.normal(size=(S,R,2,N))+1j*rng.normal(size=(S,R,2,N)))
 s=np.ones((S,R)); e=np.zeros((S,R)); t=0.
 for _ in range(round(110/dt)):
  x=step(x,t,W,s,e,'isolated',dt); t+=dt
 s=mode(x); prev=proj(x,s); increments=[]
 for _ in range(round(5/dt)):
  x=step(x,t,W,s,e,'isolated',dt); t+=dt; now=proj(x,s); increments.append(np.angle(now*prev.conj())/dt); prev=now
 return x,s,np.mean(increments,axis=0)
def measure(x,t,s,w):
 f=np.fft.fft(x[:,:,0],axis=-1)/N; total=np.sum(abs(f)**2,axis=-1); a=proj(x,s)
 purity=abs(a)**2/np.maximum(total,1e-15)
 phase=a/np.maximum(abs(a),1e-15)*np.exp(-1j*w[None,:]*t)
 raw=x[:,:,0]/np.maximum(abs(x[:,:,0]),1e-15)
 return np.stack([purity.mean(axis=1),abs(phase.mean(axis=1)),abs(raw.mean(axis=1)).mean(axis=1),np.mean(mode(x)==s,axis=1),total.mean(axis=1)],axis=-1)
def simulate(x0,s,e,kind,dt,w=W):
 x=x0.copy(); t=0.; trace=[]; stats=[]; rates=[]; prev=proj(x,s)
 if kind=='wrong': e=e[:,::-1]
 for n in range(round(65/dt)):
  x=step(x,t,w,s,e,kind,dt); t+=dt
  a=proj(x,s); rate=np.angle(a*prev.conj())/dt; prev=a
  if n%round(1/dt)==0: trace.append([t,*measure(x,t,s,w).mean(axis=0).tolist()])
  if t>50: stats.append(measure(x,t,s,w)); rates.append(rate)
 # Perturb a single source and compare with an unperturbed matched twin.
 pert=x.copy(); pert[:,0]*=np.exp(1j*.9); base=x.copy(); responses=[]
 for n in range(round(18/dt)):
  pert=step(pert,t,w,s,e,kind,dt); base=step(base,t,w,s,e,kind,dt); t+=dt
  delta=np.angle(proj(pert,s)*proj(base,s).conj())
  if n%round(1/dt)==0: responses.append([n*dt+dt,float(delta[:,0].mean()),float(delta[:,1:].mean())])
 stats=np.mean(stats,axis=0); rates=np.mean(rates,axis=0); err=np.abs(rates-w[None,:]).mean(axis=1)
 return {'per_seed':stats.tolist(),'mean':stats.mean(axis=0).tolist(),'frequency_mae':float(err.mean()),'response':responses,'trace':trace,'final_other_phase_shift':float(delta[:,1:].mean()),'final_sender_phase_shift':float(delta[:,0].mean())}
def main():
 results={}; kinds=['isolated','raw','spatial','temporal','full','wrong']
 for label,seed,dt in [('primary',10701,DT),('replication',10702,DT)]:
  x,s,e=prepare(seed,dt); results[label]={'calibration_mae':float(abs(e-W).mean()),'initial_purity':float(measure(x,0,s,W)[:,0].mean()),'mixed_chirality':int(np.sum(abs(s.sum(axis=1))<R)),'conditions':{}}
  for kind in kinds:
   a=simulate(x,s,e,kind,dt); results[label]['conditions'][kind]=a; print(label,kind,np.round(a['mean'],4),round(a['frequency_mae'],4),round(a['final_other_phase_shift'],4),flush=True)
  # Test stale calibration after a frequency change, then recalibrated interface.
  w=W+np.array([.36,-.28,.24,-.32,.19,-.41]);
  for name,ee in [('stale',e),('recalibrated',e+w-W)]:
   a=simulate(x,s,ee,'full',dt,w); results[label]['conditions'][name]=a; print(label,name,np.round(a['mean'],4),round(a['frequency_mae'],4),flush=True)
 (OUT/'circumpunct_fractal_coherence_107_results.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__': main()
