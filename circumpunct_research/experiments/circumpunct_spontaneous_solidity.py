"""2D periodic conserved scalar field, uniform coefficients, spectral gradient flow.
No preassigned interface or lattice sites; rectangular periodic cell is prescribed.
Shear is area-preserving y'=y+gamma*x, relaxed on same periodic cell (elastic branch).
"""
import numpy as np, json
from pathlib import Path
Lx,Ly=4*np.pi,4*np.pi/np.sqrt(3)
models={'phase_separation':(-1.,.5,1.),'crystal':(.5,-2.,1.),'uniform':(.5,1.,1.)}
mean=-.3

def grids(n,gamma=0.):
 kx=2*np.pi*np.fft.fftfreq(n,d=Lx/n)[:,None]; ky=2*np.pi*np.fft.fftfreq(n,d=Ly/n)[None,:]
 return (kx-gamma*ky)**2+ky**2

def relax(z,coeff,gamma=0.,steps=3000,dt=.7):
 a,c,d=coeff; k2=grids(z.shape[0],gamma); lin=a+c*k2+d*k2*k2; N=z.size; f=np.fft.fft2(z); m=f[0,0]; den=1+dt*k2*(lin+2)
 def energy(f,z):return float(.5*np.sum(lin*abs(f)**2)/N**2+np.mean(z**4)/4)
 hist=[energy(f,z)]
 for i in range(steps):
  f=(f-dt*k2*np.fft.fft2(z**3-2*z))/den; f[0,0]=m; z=np.fft.ifft2(f).real
  if i%100==99:
   hist.append(energy(f,z)); mu=lin*f+np.fft.fft2(z**3);mu[0,0]=0
   if np.linalg.norm(mu)/N<2e-9:break
 mu=lin*f+np.fft.fft2(z**3);mu[0,0]=0
 return z,dict(energy=energy(f,z),std=float(z.std()),mean=float(z.mean()),residual=float(np.linalg.norm(mu)/N),steps=i+1,energy_increase=max([0]+list(np.diff(hist))),history=hist)

def modes(z):
 f=abs(np.fft.fft2(z))/z.size;f[0,0]=0; inds=np.unravel_index(np.argsort(f.ravel())[-6:][::-1],f.shape); n=z.shape[0]; return [[int(i if i<n/2 else i-n),int(j if j<n/2 else j-n),float(f[i,j])] for i,j in zip(*inds)]

out={}
for n in [32,64]:
 for model,co in models.items():
  trials=[]; fields=[]
  for seed in [11,22,33]:
   rng=np.random.default_rng(seed);z=mean+.02*rng.standard_normal((n,n));z+=mean-z.mean();z,r=relax(z,co);r['modes']=modes(z);r['seed']=seed; trials.append(r); fields.append(z)
  b=int(np.argmin([t['energy'] for t in trials]));z=fields[b];f0=trials[b]['energy'];shear=[]
  for g in [.005,.01,.02,.04]:
   vals=[]
   for sign in [-1,1]:
    zz,r=relax(z.copy(),co,sign*g,steps=3000);vals.append(r)
   shear.append(dict(gamma=g,modulus=(vals[0]['energy']+vals[1]['energy']-2*f0)/g**2,plus=vals[1]['energy'],minus=vals[0]['energy'],residual=max(v['residual'] for v in vals)))
  out[f'{n}_{model}']=dict(trials=trials,best=b,shear=shear,field=z[::max(1,n//32),::max(1,n//32)].tolist())
  print(n,model,[(round(t['energy'],8),round(t['std'],5),t['residual'],t['modes'][:3]) for t in trials], 'shear', [(s['gamma'],s['modulus'],s['residual']) for s in shear],flush=True)
  Path(__file__).with_name('circumpunct_spontaneous_solidity_results.json').write_text(json.dumps(out,indent=2))
