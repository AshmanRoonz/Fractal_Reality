"""Finite-time orbit diagnostic; not an intrinsic center detector."""
import numpy as np,json
from pathlib import Path
from circumpunct_mediated_partitions import solve
P=Path(__file__).parent

def experiment(n,dt,tau):
 L=48.;h=L/n;x=(np.arange(n)-n//2)*h;k=2*np.pi*np.fft.fftfreq(n,h);D=1+16*k*k;om=np.sqrt(D)/tau
 refs=[];rows=[];p=[];m=[]
 for odd,Q in [(False,4.),(True,8.)]:
  info,(_,a,*_)=solve(n,L,1.,1.,4.,Q,odd);ma=np.fft.ifft(np.fft.fft(a*a)/D).real
  refs.append((a,ma,info));assert info['residual']<1e-6,info
  for eps,rep,shift in [(0.,False,0),(0.,False,n//8),(.15,False,0),(.15,True,0),(.75,False,0),(.75,True,0)]:
   rows.append(dict(odd=odd,eps=eps,repeat=rep,shift=shift,Q=Q));p.append(np.roll(a,shift).astype(complex)*np.exp(.63j if shift else 0));m.append(np.fft.fft(np.roll(ma,shift)))
 p=np.array(p);m=np.array(m);w=np.zeros_like(m);q=np.array([r['Q'] for r in rows]);rf=np.array([refs[int(r['odd'])][0] for r in rows]);rm=np.array([refs[int(r['odd'])][1] for r in rows]);normm=h*np.sum(rm**2,axis=1);rfk=np.fft.fft(rf,axis=1);rmk=np.fft.fft(rm,axis=1);kin=np.exp(-.5j*dt*k*k);c=np.cos(om*dt);s=np.sin(om*dt);so=s/om;co=(1-c)/om**2;W=np.exp(-x*x/18)*np.sin(1.1*x);amp=np.array([r['eps'] for r in rows]);rep=np.array([r['repeat'] for r in rows]);ids=np.arange(len(rows))
 def energy():
  rho=abs(p)**2;mm=np.fft.ifft(m,axis=1).real;return h*(np.sum(abs(np.fft.fft(p,axis=1))**2*k*k,axis=1)/n-.5*np.sum(rho*rho,axis=1)-np.sum(mm*rho,axis=1)+.5*np.sum(D*abs(m)**2+tau*tau*abs(w)**2,axis=1)/n)
 def metrics():
  pc=h*np.fft.ifft(np.fft.fft(p,axis=1)*rfk.conj(),axis=1);mc=h*np.fft.ifft(m*rmk.conj(),axis=1).real;mn=h*np.sum(abs(m)**2,axis=1)/n;vn=h*np.sum(abs(w)**2,axis=1)/n
  psi2=np.maximum(0,2-2*abs(pc)/q[:,None]);med2=np.maximum(0,(mn[:,None]+normm[:,None]-2*mc)/normm[:,None]);total=psi2+med2+tau*tau*vn[:,None]/normm[:,None];best=np.argmin(total,axis=1);shift=(best+n//2)%n-n//2
  centroid=np.angle(np.sum(abs(p)**2*np.exp(2j*np.pi*x/L),axis=1))*L/(2*np.pi)
  return np.stack([np.sqrt(total[:,0]),np.sqrt(total[ids,best]),np.sqrt(psi2[ids,best]),np.sqrt(med2[ids,best]),np.sqrt(tau*tau*vn/normm),shift*h,centroid],axis=1),best
 e0=energy();injected=np.zeros(len(rows));tr=[];times=[];nd=0.;ed=0.;density=0.;equiv=0.
 for it in range(round(24/dt)+1):
  if it in (0,round(8/dt),round(16/dt)):
   sel=np.ones(len(rows),bool) if it==0 else rep;old=energy();rho=abs(p)**2;_,best=metrics();p[sel]*=np.exp(1j*amp[sel,None]*np.array([np.roll(W,b) for b in best[sel]]));density=max(density,float(np.max(abs(abs(p)**2-rho))));injected+=energy()-old
  if it%round(.25/dt)==0:
   v,_=metrics();tr.append(v);times.append(it*dt);nd=max(nd,float(max(abs(h*np.sum(abs(p)**2,axis=1)-q))));ed=max(ed,float(max(abs(energy()-e0-injected)/np.maximum(abs(e0+injected),1e-12))));equiv=max(equiv,max(float(np.linalg.norm(p[j+1]-np.roll(p[j],n//8)*np.exp(.63j))/np.linalg.norm(p[j])) for j in [0,6]))
  if it==round(24/dt):break
  p=np.fft.ifft(np.fft.fft(p,axis=1)*kin,axis=1);rho=abs(p)**2;eq=np.fft.fft(rho,axis=1)/D;old=m-eq;integ=eq*dt+old*so+w*co;m=eq+old*c+w*so;w=-old*om*s+w*c;p*=np.exp(1j*(rho*dt+np.fft.ifft(integ,axis=1).real));p=np.fft.ifft(np.fft.fft(p,axis=1)*kin,axis=1)
 tr=np.array(tr);times=np.array(times);late=times>=20
 for i,r in enumerate(rows):r.update(initial=tr[0,i].tolist(),late_mean=tr[late,i].mean(axis=0).tolist(),late_max_orbit=float(tr[late,i,1].max()),injected_energy=float(injected[i]),trace=tr[:,i].tolist())
 return dict(n=n,dt=dt,tau=tau,refs=[r[2] for r in refs],rows=rows,times=times.tolist(),max_norm_drift=nd,max_energy_drift=ed,max_instant_density_change=density,translation_phase_equivariance_error=equiv)

def main():
 out={'metrics':['fixed_pose_distance','registered_orbit_distance','wave_distance','mediator_distance','mediator_velocity_distance','registration_shift','circular_density_centroid'],'runs':[]}
 for n,dt in [(512,.005),(1024,.0025)]:
  for tau in [1.,4.]:
   r=experiment(n,dt,tau);out['runs'].append(r);(P/'circumpunct_intrinsic_invariance_results.json').write_text(json.dumps(out,indent=2));print(n,tau,r['max_energy_drift'],r['translation_phase_equivariance_error'],[(q['odd'],q['eps'],q['repeat'],round(q['late_mean'][0],3),round(q['late_mean'][1],3)) for q in r['rows']],flush=True)
if __name__=='__main__':main()
