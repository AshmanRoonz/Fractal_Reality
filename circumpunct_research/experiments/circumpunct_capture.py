import numpy as np,json
from pathlib import Path
from scipy.signal import find_peaks
from circumpunct_mediated_partitions import solve
P=Path(__file__).parent
profile=json.loads((P/'circumpunct_mediated_partitions_results.json').read_text())['profile']; xp=np.array(profile['x']); ap=np.array(profile['a'])
sing,arr=solve(256,48,1,1,4,4,False); xs,aa,_,_=arr
assert sing['residual']<1e-6

def run(kind,phase,v,tau,dt=.01,L=96,T=50,pert=0,resolution=8):
 n=round(L*resolution);h=L/n;x=(np.arange(n)-n//2)*h;k=2*np.pi*np.fft.fftfreq(n,h);k2=k*k;ker=1/(1+16*k2);conv=lambda r:np.fft.ifft(ker*np.fft.fft(r)).real
 xx,a0=(xs,aa) if kind=='single' else (xp,ap);Q=8 if kind=='single' else 16;sep=12 if kind=='single' else 20
 a=np.interp(x+sep/2,xx,a0,left=0,right=0);b=np.interp(x-sep/2,xx,a0,left=0,right=0)
 u=a*np.exp(.5j*v*x)+b*np.exp(-.5j*v*x+1j*phase);u*=np.sqrt(Q/(h*np.sum(abs(u)**2)))
 if pert:
  rng=np.random.default_rng(1);p=np.fft.ifft(np.fft.fft(rng.normal(size=n)+1j*rng.normal(size=n))*np.exp(-k2));u+=pert*np.linalg.norm(u)*p/np.linalg.norm(p);u*=np.sqrt(Q/(h*np.sum(abs(u)**2)))
 m=conv(abs(u)**2);w=np.sqrt(1/ker)/max(tau,.01);co=np.cos(w*dt);si=np.sin(w*dt);mv=np.fft.ifft(1j*k*np.fft.fft(v*(conv(b*b)-conv(a*a)))).real;lin=np.exp(-1j*dt*k2)
 template=np.interp(x,xp,ap,left=0,right=0);ft=np.conj(np.fft.fft(template));tn=np.sum(template**2);samples=[]
 for i in range(round(T/dt)+1):
  if i%round(.5/dt)==0:
   rho=abs(u)**2;mm=m if tau else conv(rho);E=h*(np.sum(abs(np.fft.fft(u))**2*k2)/n-.5*np.dot(rho,rho)-np.dot(mm,rho)+.5*(np.dot(mm,mm)+16*np.sum(abs(np.fft.fft(mm))**2*k2)/n+(tau*tau*np.dot(mv,mv) if tau else 0)))
   pk,_=find_peaks(rho,height=.25,prominence=.2,distance=round(1.2/h));positions=x[pk];gaps=np.diff(positions);overlap=max(abs(np.fft.ifft(np.fft.fft(u)*ft)))**2/(rho.sum()*tn)
   excess=h*.5*(np.dot(mm-conv(rho),mm-conv(rho))+16*np.sum(abs(np.fft.fft(mm-conv(rho)))**2*k2)/n+(tau*tau*np.dot(mv,mv) if tau else 0));samples.append(dict(t=i*dt,mediator_excess=float(excess),Q=float(h*rho.sum()),E=float(E),peaks=positions.tolist(),gaps=gaps.tolist(),overlap=float(overlap),core=float(h*rho[abs(x)<10].sum()/Q)))
  if i==round(T/dt):break
  rho=abs(u)**2
  if tau:
   u*=np.exp(.5j*dt*(rho+m));mv+=.5*dt*rho/tau**2
   u=np.fft.ifft(lin*np.fft.fft(u));mk=np.fft.fft(m);vk=np.fft.fft(mv);m=np.fft.ifft(co*mk+si/w*vk).real;mv=np.fft.ifft(co*vk-w*si*mk).real
   rho=abs(u)**2;u*=np.exp(.5j*dt*(rho+m));mv+=.5*dt*rho/tau**2
  else:
   u*=np.exp(.5j*dt*(rho+conv(rho)));u=np.fft.ifft(lin*np.fft.fft(u));rho=abs(u)**2;u*=np.exp(.5j*dt*(rho+conv(rho)))
 late=[s for s in samples if s['t']>=T-15];two=[s for s in late if len(s['peaks'])==2];four=[s for s in late if len(s['peaks'])==4];cap=all(len(s['peaks'])==2 and s['gaps'][0]<9 and s['overlap']>.75 for s in late);hier=all(len(s['peaks'])==4 and s['gaps'][1]>1.5*max(s['gaps'][0],s['gaps'][2]) and s['gaps'][1]<12 for s in late)
 row=dict(resolution=resolution,kind=kind,phase=phase,v=v,tau=tau,dt=dt,L=L,T=T,pert=pert,capture=cap,hierarchy=hier,late_two=len(two),late_four=len(four),late_min_overlap=min(s['overlap'] for s in late),late_core=min(s['core'] for s in late),late_gap_range=[min(s['gaps'][0] for s in two),max(s['gaps'][0] for s in two)] if two else None,energy_error=max(abs(s['E']-samples[0]['E']) for s in samples)/abs(samples[0]['E']),norm_error=max(abs(s['Q']-Q) for s in samples),samples=samples)
 print({k:v for k,v in row.items() if k!='samples'},flush=True);return row
if __name__=='__main__':
 rows=[]
 for tau in [0,1]:
  for phase in [0,np.pi]:
   for v in [.15,.45]:rows.append(run('single',phase,v,tau))
 for phase in [0,np.pi]:
  for v in [.15,.45]:rows.append(run('pair',phase,v,1))
 for r in [r for r in rows if r['capture']][:2]:rows.append(run('single',r['phase'],r['v'],r['tau'],.005,144,50,.005))
 if not any(r['capture'] for r in rows):rows.append(run('single',np.pi,.15,1,.005,144,50,.005))
 for tau,v in [(0,0),(1,0),(1,.05),(1,.25),(4,.15),(4,.25)]:rows.append(run('single',np.pi,v,tau,T=100,L=144))
 for kind,phase in [('single',np.pi),('pair',0),('pair',np.pi)]:rows.append(run(kind,phase,.15,4,dt=.005,L=192,T=120,pert=.005))
 rows.append(run('single',np.pi,.15,4,dt=.005,L=192,T=120,pert=.005,resolution=16))
 rows.append(run('single',np.pi,.25,4,dt=.005,L=192,T=120,pert=.005,resolution=8))
 rows.append(run('single',np.pi,.15,4,dt=.0025,L=192,T=120,pert=.005,resolution=16))
 (P/'circumpunct_capture_results.json').write_text(json.dumps(dict(single=sing,runs=rows),indent=2))
