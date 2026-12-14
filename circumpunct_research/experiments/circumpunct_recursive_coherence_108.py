import numpy as np,json
from pathlib import Path
from circumpunct_euler_95 import N,G,GA,GB,K,BETA,band
OUT=Path(__file__).parent; TH=np.arange(N)*2*np.pi/N
NG=3; NL=4; R=12; S=8
W=np.array([-.83,-.38,.17,.65,-.71,-.21,.32,.93,-.92,-.49,.09,.54])
def proj(x,m): return np.mean(x[:,:,0]*np.exp(-1j*m[...,None]*TH),axis=-1)
def modes(x):
 f=np.fft.fft(x[:,:,0],axis=-1); return np.where(abs(f[:,:,1])>=abs(f[:,:,-1]),1,-1)
def avg(x,mask,axis): return (x*mask).sum(axis=axis,keepdims=True)/np.maximum(mask.sum(axis=axis,keepdims=True),1)
def step(x,t,w,m,e,kind,mask,dt):
 def rhs(q,time):
  a,b=q[:,:,0],q[:,:,1]; y=-np.fft.ifft(np.fft.fft(q,axis=-1)*band,axis=-1)+1j*w[None,:,None,None]*q
  y[:,:,0]+=(G-GA-BETA*abs(a)**2)*a-1j*K*b; y[:,:,1]+=-GB*b-1j*K*a
  if kind=='isolated': return y
  active=mask[None,:,None,None]
  basis=1 if kind=='raw' else np.exp(1j*(m[...,None]*TH+e[...,None]*time))[:,:,None,:]; v=q/basis
  if kind=='flat': delta=.65*(avg(v,active,1)-v)*active
  else:
   vv=v.reshape(S,NG,NL,2,N); mm=active.reshape(1,NG,NL,1,1); group=avg(vv,mm,2); root=group.mean(axis=1,keepdims=True)
   delta=((.53*(group-vv)+.12*(root-group))*mm).reshape(q.shape)
  return y+delta*basis
 p=rhs(x,t); q=rhs(x+dt*p/2,t+dt/2); r=rhs(x+dt*q/2,t+dt/2); s=rhs(x+dt*r,t+dt)
 return x+dt*(p+2*q+2*r+s)/6
def measure(x,t,m,w,mask):
 a=proj(x,m); f=np.fft.fft(x[:,:,0],axis=-1)/N; inten=np.sum(abs(f)**2,axis=-1); purity=abs(a)**2/np.maximum(inten,1e-15)
 z=a/np.maximum(abs(a),1e-15)*np.exp(-1j*w[None,:]*t); groups=avg(z.reshape(S,NG,NL),mask.reshape(1,NG,NL),2).squeeze(2); root=groups/np.maximum(abs(groups),1e-15)
 return np.stack([purity[:,mask].mean(1),abs(groups).mean(1),abs(root.mean(1)),abs(z[:,mask].mean(1)),inten[:,mask].mean(1),np.mean(modes(x)[:,mask]==m[:,mask],axis=1)],axis=1)
def evolve(x,t,duration,w,m,e,kind,mask,dt):
 for i in range(round(duration/dt)): x=step(x,t,w,m,e,kind,mask,dt); t+=dt
 return x,t
def prep(seed,dt):
 rng=np.random.default_rng(seed); x=.035*(rng.normal(size=(S,R,2,N))+1j*rng.normal(size=(S,R,2,N))); mask=np.ones(R,bool)
 x,t=evolve(x,0,100,W,np.ones((S,R)),np.zeros((S,R)),'isolated',mask,dt); m=modes(x); prev=proj(x,m); rates=[]
 for i in range(round(5/dt)):
  x=step(x,t,W,m,np.zeros_like(m),'isolated',mask,dt); t+=dt; now=proj(x,m); rates.append(np.angle(now*prev.conj())/dt); prev=now
 return x,m,np.mean(rates,axis=0)
def trial(x0,m,e,kind,dt):
 mask=np.ones(R,bool); x,t=evolve(x0.copy(),0,100,W,m,e,kind,mask,dt); scores=measure(x,t,m,W,mask); p=x.copy(); p[:,0]*=np.exp(.9j); b=x.copy(); response={}
 for i in range(round(40/dt)):
  p=step(p,t,W,m,e,kind,mask,dt); b=step(b,t,W,m,e,kind,mask,dt); t+=dt
  if any(abs((i+1)*dt-v)<dt/3 for v in [1,5,15,40]):
   d=np.angle(proj(p,m)*proj(b,m).conj()); response[str(round((i+1)*dt))]=[float(abs(d[:,0]).mean()),float(abs(d[:,1:NL]).mean()),float(abs(d[:,NL:]).mean())]
 return {'mean':scores.mean(0).tolist(),'per_seed':scores.tolist(),'response':response}
def join(x0,m,e,dt,wrong=False):
 mask=np.ones(R,bool); mask[-1]=False; x,t=evolve(x0.copy(),0,100,W,m,e,'hierarchy',mask,dt); before=measure(x,t,m,W,mask).mean(0); mask[-1]=True; ee=e.copy(); mm=m.copy()
 if wrong: ee[:,-1]+=.8; mm[:,-1]*=-1
 trace={}
 for i in range(round(60/dt)):
  x=step(x,t,W,mm,ee,'hierarchy',mask,dt); t+=dt
  if any(abs((i+1)*dt-v)<dt/3 for v in [1,5,15,30,60]): trace[str(round((i+1)*dt))]=measure(x,t,m,W,mask).mean(0).tolist()
 mask[-1]=False; x,t=evolve(x,t,35,W,mm,ee,'hierarchy',mask,dt); mm[:,-1]=modes(x)[:,-1]; rates=[]; prev=proj(x,mm)
 for i in range(round(5/dt)):
  x=step(x,t,W,mm,ee,'hierarchy',mask,dt); t+=dt; now=proj(x,mm); rates.append(np.angle(now*prev.conj())/dt); prev=now
 ee[:,-1]=np.mean(rates,axis=0)[:,-1]; mask[-1]=True; x,t=evolve(x,t,65,W,mm,ee,'hierarchy',mask,dt)
 return {'before':before.tolist(),'trace':trace,'after_calibration':measure(x,t,mm,W,mask).mean(0).tolist(),'frequency_calibration_mae':float(abs(ee[:,-1]-W[-1]).mean()),'newcomer_original_mode_fraction':float(np.mean(mm[:,-1]==m[:,-1]))}
def main():
 result={'metric_order':['local_mode_purity','within_group_coherence','between_group_coherence','global_leaf_coherence','mean_intensity','original_mode_fraction'],'response_order':['sender','same_group_other','other_groups'],'runs':{}}
 for label,seed,dt in [('primary',10801,.2),('replication',10802,.2),('refinement',10801,.1)]:
  x,m,e=prep(seed,dt); print(label,'calibration',abs(e-W).mean(),flush=True); a={}
  for k in ['isolated','raw','flat','hierarchy']:
   a[k]=trial(x,m,e,k,dt); print(label,k,np.round(a[k]['mean'],5),a[k]['response'],flush=True)
  if label!='refinement':
   for k in ['correct','wrong']:
    a['join_'+k]=join(x,m,e,dt,k=='wrong'); print(label,'join',k,a['join_'+k],flush=True)
  result['runs'][label]=a
  (OUT/'circumpunct_recursive_coherence_108_results.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__': main()
