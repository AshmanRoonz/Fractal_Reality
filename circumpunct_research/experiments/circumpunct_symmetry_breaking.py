"""Modulational instability of coupled NLS and mediator; periodic Fourier Strang splitting."""
import numpy as np, json
from pathlib import Path
from scipy.signal import find_peaks
from scipy.optimize import linear_sum_assignment
L=128.; rho0=.25; ell=4.
def growth(k,g,a,tau):
 p=np.asarray(k)**2; D=1+ell**2*p; A=p*(p-2*g*rho0); B=2*a*rho0*p
 y=B/D-A if tau==0 else (-(D+tau*tau*A)+np.sqrt((D-tau*tau*A)**2+4*tau*tau*B))/(2*tau*tau)
 return np.sqrt(np.maximum(y,0)),y

def run(g,a,tau,seed=0,N=512,dt=.02,T=120,kind='noise',mode=None):
 x=np.arange(N)*L/N; dx=L/N; k=2*np.pi*np.fft.fftfreq(N,dx); D=1+ell**2*k*k
 fft=np.fft.fft; ifft=np.fft.ifft; kin=np.exp(-.5j*dt*k*k)
 if tau:
  om=np.sqrt(D)/tau; c=np.cos(om*dt); s=np.sin(om*dt); so=s/om; co=(1-c)/om**2
 rng=np.random.default_rng(seed); u=np.zeros(N); v=np.zeros(N)
 if kind=='noise':
  for j in range(1,25):
   u+=rng.normal()*np.cos(2*np.pi*j*x/L)+rng.normal()*np.sin(2*np.pi*j*x/L)
   v+=rng.normal()*np.cos(2*np.pi*j*x/L)+rng.normal()*np.sin(2*np.pi*j*x/L)
  scale=1e-3/np.sqrt(np.mean(u*u+v*v)); u*=scale;v*=scale
 if kind=='mode':
  p=(2*np.pi*mode/L)**2; lam=float(growth(np.sqrt(p),g,a,tau)[0]); u=1e-6*np.cos(2*np.pi*mode*x/L); v=lam/p*u
 psi=np.sqrt(rho0)+u+1j*v; r=abs(psi)**2; m=a*fft(r)/D; w=np.zeros(N,complex)
 if kind=='mode' and tau:
  m=fft(np.full(N,a*rho0)+2*a*np.sqrt(rho0)*u/(1+ell**2*p+tau*tau*lam*lam)); w=lam*(m-fft(np.full(N,a*rho0)))
 def energy():
  r=abs(psi)**2; h=np.sum(abs(ifft(1j*k*fft(psi)))**2-g/2*r*r)*dx
  if a:h+=dx*np.sum(-ifft(m).real*r)+dx/(2*a*N)*np.sum(D*abs(m)**2+tau*tau*abs(w)**2)
  return float(h)
 e0=energy(); n0=float(dx*np.sum(abs(psi)**2)); edrift=ndrift=0.; samples=[]; profiles=[]; every=round(1/dt); total=round(T/dt)
 for step in range(total+1):
  if step%every==0 or step==total:
   t=step*dt;r=abs(psi)**2;spec=abs(fft(r-r.mean()))/N
   pp,_=find_peaks(np.tile(r,3),height=2*rho0,prominence=rho0,distance=max(1,round(2/dx)));pp=pp[(pp>=N)&(pp<2*N)]-N
   edrift=max(edrift,abs(energy()-e0)/max(abs(e0),1e-12));ndrift=max(ndrift,abs(dx*r.sum()-n0)/n0)
   samples.append(dict(t=t,contrast=float(r.std()/r.mean()),peak_count=len(pp),positions=x[pp].tolist(),heights=r[pp].tolist(),dominant_mode=int(np.argmax(spec[1:N//2])+1),mode_amplitude=float(spec[mode]) if mode else None,low_density_fraction=float(np.mean(r<rho0*.25))))
   if kind=='noise' and (step%(every*max(1,round(T/8)))==0 or step==total):profiles.append(dict(t=t,x=x[::4].tolist(),density=r[::4].tolist()))
  if step==total:break
  psi=ifft(fft(psi)*kin);r=abs(psi)**2;eq=a*fft(r)/D
  if tau:
   old=m-eq;integral=eq*dt+old*so+w*co;m=eq+old*c+w*so;w=-old*om*s+w*c
  else:m=eq;integral=eq*dt
  psi*=np.exp(1j*(g*r*dt+ifft(integral).real));psi=ifft(fft(psi)*kin)
  if not tau:m=a*fft(abs(psi)**2)/D
 rates,ys=growth(2*np.pi*np.arange(1,N//2)/L,g,a,tau)
 out=dict(g=g,alpha=a,tau=tau,N=N,dt=dt,T=T,kind=kind,seed=seed,mode=mode,predicted_max_rate=float(rates.max()),predicted_max_mode=int(rates.argmax()+1),unstable_modes=int(sum(ys>1e-12)),norm_drift=float(ndrift),energy_drift=float(edrift),samples=samples)
 if kind=='mode':
  out['measured_rate']=float(np.polyfit([s['t'] for s in samples],np.log([s['mode_amplitude'] for s in samples]),1)[0]);out['predicted_rate']=lam
 if kind=='noise':
  late=[s for s in samples if s['t']>=T*.6];tracks={};completed=[];last=np.array([]);ids=[];nxt=0
  for s in late:
   p=np.array(s['positions']);newids=[None]*len(p)
   if len(last) and len(p):
    dist=abs(last[:,None]-p[None,:]);dist=np.minimum(dist,L-dist);ii,jj=linear_sum_assignment(dist)
    for i,j in zip(ii,jj):
     if dist[i,j]<=2.:newids[j]=ids[i]
   for ident in ids:
    if ident not in newids:completed.append(tracks.pop(ident))
   for j,ident in enumerate(newids):
    if ident is None:ident=nxt;nxt+=1;newids[j]=ident;tracks[ident]=[s['t'],s['t']]
    else:tracks[ident][1]=s['t']
   last=p;ids=newids
  completed+=list(tracks.values());duration=[b-a for a,b in completed]
  out['late']=dict(mean_peaks=float(np.mean([s['peak_count'] for s in late])),min_peaks=min(s['peak_count'] for s in late),max_peaks=max(s['peak_count'] for s in late),mean_contrast=float(np.mean([s['contrast'] for s in late])),mean_low_density_fraction=float(np.mean([s['low_density_fraction'] for s in late])),longest_peak_track=max(duration,default=0),tracks_ge20=sum(d>=20 for d in duration),late_start=T*.6,late_end=T);out['profiles']=profiles
 return out
if __name__=='__main__':
 out=[]
 for g,a,tau in [(1,1,0),(1,1,1),(1,1,4),(1,0,0),(-.5,1,0),(-.5,1,4),(-1.1,1,4),(-.5,0,0)]:
  rates,_=growth(2*np.pi*np.arange(1,64)/L,g,a,tau)
  if rates.max()>0:
   r=run(g,a,tau,T=round(min(100,5/rates.max())),kind='mode',mode=int(rates.argmax()+1));out.append(r);print('mode',g,a,tau,r['predicted_rate'],r['measured_rate'],flush=True)
  for seed in (0,1):
   r=run(g,a,tau,seed=seed,T=240 if g<0 else 120);out.append(r);print('noise',g,a,tau,seed,r['late'],r['energy_drift'],flush=True)
 for g,a,tau in [(1,1,4),(-.5,1,4)]:
  r=run(g,a,tau,N=1024,dt=.01,T=240 if g<0 else 120);out.append(r);print('refinement',g,r['late'],r['energy_drift'],flush=True)
 r=run(1,1,4,kind='uniform',T=120);out.append(r);print('uniform',r['samples'][-1]['contrast'],flush=True)
 Path(__file__).with_name('circumpunct_symmetry_breaking_results.json').write_text(json.dumps(out,indent=2))
# Further runs: timestep controls for high-frequency splitting artifacts.
if __name__=='__main__':
 for seed in (0,1):
  r=run(-1.1,1,4,seed=seed,N=512,dt=.005,T=240);out.append(r);print('stable refined',seed,r['late'],r['energy_drift'],flush=True)
 Path(__file__).with_name('circumpunct_symmetry_breaking_results.json').write_text(json.dumps(out,indent=2))
