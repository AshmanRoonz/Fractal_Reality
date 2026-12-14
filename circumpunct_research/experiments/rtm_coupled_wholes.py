import numpy as np
from scipy.fft import fftn, ifftn, fftfreq
from pathlib import Path
import csv
OUT=Path(__file__).parent
G=.004; g=1.; h=.2; M=100.
class Field:
 def __init__(self,n,L,mu,G=G):
  self.n=n; self.L=L; self.dx=L/n; self.dv=self.dx**3; self.G=G
  self.x=(np.arange(n)-n//2)*self.dx; self.X=self.x[:,None,None]; self.r2=self.X**2+self.x[None,:,None]**2+self.x[None,None,:]**2
  k=2*np.pi*fftfreq(n,self.dx); self.k2=k[:,None,None]**2+k[None,:,None]**2+k[None,None,:]**2
  den=self.k2+mu**2; self.kernel=np.divide(4*np.pi,den,out=np.zeros_like(den),where=den!=0); self.kernel[0,0,0]=0
 def fft(self,a):return fftn(a,workers=2)
 def ifft(self,a):return ifftn(a,workers=2)
 def phi(self,rho):return self.ifft(self.fft(rho)*self.kernel).real if self.G else 0.
 def pot(self,rho):return -g*rho+h*rho*rho-self.G*self.phi(rho)
 def mass(self,p):return np.sum(abs(p)**2)*self.dv
 def norm(self,p,m):return p*np.sqrt(m/self.mass(p))
 def energy(self,p):
  r=abs(p)**2; T=.5*np.sum(self.k2*abs(self.fft(p))**2)*self.dv/self.n**3
  return T+np.sum(-g/2*r*r+h/3*r**3-self.G/2*r*self.phi(r))*self.dv
 def ground(self,steps=220,dt=.045):
  p=self.norm(np.exp(-self.r2/4),M); K=np.exp(-dt*self.k2/2)
  for i in range(steps):
   p=p*np.exp(-dt/2*self.pot(abs(p)**2)); p=self.ifft(self.fft(p)*K).real; p=p*np.exp(-dt/2*self.pot(abs(p)**2)); p=self.norm(p,M)
  return p
 def shift(self,p,d):
  k=2*np.pi*fftfreq(self.n,self.dx); return self.ifft(self.fft(p)*np.exp(-1j*k[:,None,None]*d)).real
 def measure(self,p,pair):
  if not pair:return np.sqrt(np.sum(self.r2*abs(p)**2)*self.dv/self.mass(p))
  line=np.sum(abs(p)**2,axis=(1,2)); a=self.x<0; b=self.x>0
  return np.sum(self.x[b]*line[b])/sum(line[b])-np.sum(self.x[a]*line[a])/sum(line[a])
 def evolve(self,p,T=.6,dt=.04,pair=True):
  nsteps=round(T/dt); K=np.exp(-1j*dt*self.k2/2); ts=[]; ys=[]; m0=self.mass(p); e0=self.energy(p)
  for j in range(nsteps+1):
   ts.append(j*dt); ys.append(self.measure(p,pair))
   if j==nsteps:break
   p=p*np.exp(-1j*dt/2*self.pot(abs(p)**2));p=self.ifft(self.fft(p)*K);p=p*np.exp(-1j*dt/2*self.pot(abs(p)**2))
  a=2*np.linalg.lstsq(np.array(ts)[:,None]**2,np.array(ys)-ys[0],rcond=None)[0][0] if pair else 0.
  return dict(initial=ys[0],final=ys[-1],acceleration=a,mass_error=abs(self.mass(p)/m0-1),energy_error=abs((self.energy(p)-e0)/max(abs(e0),1e-12)))
def run():
 rows=[]
 for n,L,mu,Gval,distances in [(48,24,0,G,[5,7,9]),(64,24,0,G,[5,7,9]),(48,24,.5,G,[5,7,9]),(48,24,0,0,[5,7,9])]:
  f=Field(n,L,mu,Gval); p=f.ground(); print('ground',n,L,mu,Gval,f.measure(p,False),f.energy(p),flush=True)
  result=f.evolve(p.astype(complex),T=1.2,dt=.04,pair=False); rows.append(dict(n=n,L=L,mu=mu,G=Gval,distance=0,phase=0,kind='single',**result)); print('single',result,flush=True)
  for d in distances:
   a=f.shift(p,-d/2); b=f.shift(p,d/2)
   for phase in [0,np.pi]:
    pair=f.norm(a+np.exp(1j*phase)*b,2*M); result=f.evolve(pair,dt=.04)
    rows.append(dict(n=n,L=L,mu=mu,G=Gval,distance=d,phase=round(phase,5),kind='pair',**result)); print('pair',n,mu,Gval,d,phase,result,flush=True)
  with open(OUT/'rtm_coupled_wholes_results.csv','w') as fp:
   w=csv.DictWriter(fp,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
if __name__=='__main__':run()
