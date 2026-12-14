"""Symmetric collision experiment: material lineage versus wave-pattern lineage."""
import numpy as np,json
from pathlib import Path
from circumpunct_mediated_partitions import solve
P=Path(__file__).parent

def run(n,dt,A,v,p,a):
 L=64.;h=L/n;x=(np.arange(n)-n/2+.5)*h;k=2*np.pi*np.fft.fftfreq(n,h);D=1+16*k*k;om=np.sqrt(D);T=24/v
 shift=lambda a,s:np.fft.ifft(np.fft.fft(a)*np.exp(-1j*k*s)).real
 left=shift(a,-8);right=left[::-1];u=left*np.exp(1j*v*x/2)+p*right*np.exp(-1j*v*x/2);u*=np.sqrt(8/(h*np.sum(abs(u)**2)))
 ml=A*np.fft.ifft(np.fft.fft(left**2)/D).real;mr=ml[::-1];m=np.fft.fft(ml+mr);w=-v*1j*k*np.fft.fft(ml-mr)
 kin=np.exp(-.5j*dt*k*k);c=np.cos(om*dt);s=np.sin(om*dt);so=s/om;co=(1-c)/om**2;mask=x<0;ref=a*a;rk=np.fft.fft(ref);rn=h*np.sum(ref**2)
 def E():
  rho=abs(u)**2;e=h*(np.sum(k*k*abs(np.fft.fft(u))**2)/n-.5*np.sum(rho*rho))
  if A:e+=h*(-np.dot(np.fft.ifft(m).real,rho)+.5*np.sum(D*abs(m)**2+abs(w)**2)/n/A)
  return float(e)
 e0=E();trace=[];nd=ed=pe=jc=0.;phase=np.exp(1j*k*(L/2-h/2))
 for it in range(round(T/dt)+1):
  if it%round(.1/dt)==0 or it==round(T/dt):
   rho=abs(u)**2;uk=np.fft.fft(u);ux=np.fft.ifft(1j*k*uk);j=2*np.imag(u.conj()*ux);q=h*np.sum(rho[mask]);vel=h*np.sum(j[mask])/q;mid=np.dot(uk,phase)/n;midx=np.dot(1j*k*uk,phase)/n;f0=abs(2*np.imag(mid.conjugate()*midx));jc=max(jc,float(f0));pe=max(pe,float(np.linalg.norm(u-p*u[::-1])/np.linalg.norm(u)));nd=max(nd,float(abs(h*np.sum(rho)-8)));ed=max(ed,abs(E()-e0)/max(1,abs(e0)));local=np.where(mask,rho,0);corr=h*np.fft.ifft(np.fft.fft(local)*rk.conj()).real;shape=max(corr)/np.sqrt(rn*h*np.sum(local**2));peak=x[np.argmax(local)];trace.append([it*dt,float(q),float(vel),float(peak),float(shape),float(abs(mid)**2),float(f0)])
  if it==round(T/dt):break
  u=np.fft.ifft(np.fft.fft(u)*kin);rho=abs(u)**2
  if A:
   eq=A*np.fft.fft(rho)/D;old=m-eq;integ=eq*dt+old*so+w*co;m=eq+old*c+w*so;w=-old*om*s+w*c;u*=np.exp(1j*(rho*dt+np.fft.ifft(integ,axis=0).real))
  else:u*=np.exp(1j*rho*dt)
  u=np.fft.ifft(np.fft.fft(u)*kin)
 return dict(n=n,dt=dt,alpha=A,v=v,parity=p,T=T,trace=trace,max_norm_drift=nd,max_relative_energy_drift=ed,max_parity_error=pe,max_center_current=jc)

def main():
 out={'columns':['t','left_norm','left_mean_velocity','left_peak_x','left_density_template_overlap','midpoint_density','absolute_midpoint_current'],'runs':[],'references':[]}
 for n,dt in [(512,.004),(1024,.002)]:
  x=(np.arange(n)-n/2+.5)*64/n;k=2*np.pi*np.fft.fftfreq(n,64/n)
  for A in [0.,1.]:
   if A:
    info,(_,a,*_)=solve(n,64,1.,A,4.,4.,False);assert info['residual']<1e-6,info;a=np.fft.ifft(np.fft.fft(a)*np.exp(1j*k*32/n)).real;out['references'].append(info)
   else:a=np.sqrt(2)/np.cosh(x)
   for v in [2.,4.]:
    for p in [1,-1]:
     r=run(n,dt,A,v,p,a);out['runs'].append(r);print(n,A,v,p,'initial',r['trace'][0][1:5],'final',r['trace'][-1][1:5],'drift',r['max_relative_energy_drift'], 'parity',r['max_parity_error'],flush=True);(P/'circumpunct_causal_continuity_results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
