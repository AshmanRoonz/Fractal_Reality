import numpy as np
from scipy.ndimage import zoom, binary_fill_holes, label
import matplotlib.pyplot as plt

def run(n,scale):
 h=32/n; dt=min(1,h*h); y,x=np.indices((n,n)); r2=((x+.5-n/2)*h)**2+((y+.5-n/2)*h)**2
 S=.13*np.exp(-r2/1.5); u=np.ones((n,n)); v=.001*(1+np.cos(x*h)*np.cos(y*h)); phi=np.zeros_like(v); p=phi.copy()
 def lap(z): return (sum(np.roll(z,k,axis=j) for j in (0,1) for k in (-1,1))-4*z)/h**2
 # physical diffusivity scales as L^2, wave speed as L; normalized coordinates cancel scale
 for k in range(round(1600/dt)):
  t=k*dt; drive=not 1050<=t<1300
  if k==round(700/dt): v[r2<16]*=.05
  p+=dt*(.18*lap(phi)-(.08+.2*v)*p+.04*S*np.sin(t*.22)*drive); phi+=dt*p
  reaction=u*v*v; inj=S*u*drive
  u+=dt*(.16*lap(u)-reaction+.035*(1-u)-inj)
  v+=dt*(.08*lap(v)+reaction-(.095+.02*np.tanh((phi/.015)**2))*v+inj)
  if k==round(700/dt)-1: base=v.copy()
  if k==round(1300/dt)-1: sleep=v.copy()
 return base,sleep,v,phi

def metrics(b,s,v,p):
 m=b>.12; z=v>.12; union=(m|z).sum(); return [m.mean(),(m&z).sum()/max(1,union),np.linalg.norm(v-b)/np.linalg.norm(b),label(binary_fill_holes(m)&~m)[1],np.sqrt(np.mean(p*p))]
if __name__=='__main__':
 fig,ax=plt.subplots(3,3,figsize=(9,9)); results=[]; fields=[]
 for i,n in enumerate([32,64,96]):
  b,s,v,p=run(n,1); fields.append(v); a=metrics(b,s,v,p); results.append(a); print(n,a,flush=True)
  for j,z in enumerate([b,s,v]): ax[i,j].imshow(z,vmin=0,vmax=.5);ax[i,j].set_title(f'{n}² | '+['Baseline','Drive off','Restart'][j]);ax[i,j].axis('off')
 for n,v in zip([32,64],fields):
  q=zoom(v,96/n,order=1);print('relative difference vs 96',n,np.linalg.norm(q-fields[-1])/np.linalg.norm(fields[-1]))
 fig.tight_layout();fig.savefig('/mnt/data/circumpunct_experiment10.png',dpi=150);np.savez('/mnt/data/circumpunct_experiment10_results.npz',metrics=results,grid=[32,64,96],**{f'field_{n}':v for n,v in zip([32,64,96],fields)})
