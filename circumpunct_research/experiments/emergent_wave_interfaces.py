import numpy as np, csv
N=32; T=40.; seeds=range(6)
ks=2*np.pi*np.fft.fftfreq(N); E=4-2*np.cos(ks[:,None])-2*np.cos(ks[None,:])
def mass(z): return np.sum(abs(z)**2)
def energy(z,g): return sum(np.sum(abs(z-np.roll(z,1,axis=a))**2) for a in (0,1))-.5*g*np.sum(abs(z)**4)
def run(g,seed,dt=.02):
 rng=np.random.default_rng(seed); z=1+.01*(rng.normal(size=(N,N))+1j*rng.normal(size=(N,N))); z*=N/np.sqrt(mass(z)); m0=mass(z); h0=energy(z,g); L=np.exp(-1j*E*dt); hist=[]; tt=[]
 for k in range(round(T/dt)+1):
  if k%round(.2/dt)==0: hist.append(abs(z)**2); tt.append(k*dt)
  if k==round(T/dt): break
  z*=np.exp(.5j*g*abs(z)**2*dt); z=np.fft.ifft2(L*np.fft.fft2(z)); z*=np.exp(.5j*g*abs(z)**2*dt)
 h=np.array(hist); tt=np.array(tt); early=h[(tt>=20)&(tt<30)].mean(0); late=h[tt>=30].mean(0); p=np.unravel_index(np.argmax(early),early.shape); mask=np.zeros((N,N),bool)
 for a in (-1,0,1):
  for b in (-1,0,1): mask[(p[0]+a)%N,(p[1]+b)%N]=1
 shell=np.ones((N,N),bool)
 for a in (-1,0,1):
  for b in (-1,0,1):
   if a or b: shell &= (np.roll(late,(a,b),(0,1))>2)
 shell &= late<1
 def probe(mode):
  w=np.zeros((N,N),complex); w[p]=1; d=.02; lp=np.exp(-1j*E*d); vals=[]
  for j in range(50):
   V=2*h[np.searchsorted(tt,30)+j] if mode=='live' else np.ones((N,N))*2
   v=np.exp(-.5j*V*d)
   for k in range(10): w=v*w; w=np.fft.ifft2(lp*np.fft.fft2(w)); w=v*w
   vals.append(np.sum(abs(w[mask])**2))
  return np.mean(vals[-25:]), vals[-1]
 live,lf=probe('live'); uniform,uf=probe('uniform')
 row=dict(g=g,seed=seed,dt=dt,peak_train=early[p],peak_test=late[p],peak_final=h[-1][p],participation_final=m0*m0/np.sum(h[-1]**2),fraction_peak_ge4=np.mean(h[tt>=30][:,p[0],p[1]]>=4),hollow_shells=int(shell.sum()),probe_live=live,probe_uniform=uniform,probe_live_final=lf,probe_uniform_final=uf,norm_error=abs(mass(z)-m0)/m0,energy_error=abs(energy(z,g)-h0)/max(1,abs(h0)))
 return row,h,tt,p
if __name__=='__main__':
 rows=[]
 for g in (0,1,2,4):
  for s in seeds:
   r,h,t,p=run(g,s); rows.append(r); print(g,s,round(r['peak_test'],2),round(r['probe_live'],3),round(r['energy_error'],5),flush=True)
   if g==2 and s==0: np.savez('/mnt/data/emergent_wave_example.npz',h=h,t=t,p=p)
 for g in (1,2,4):
  r,*_=run(g,0,.01); rows.append(r)
 with open('/mnt/data/emergent_wave_interfaces.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
