import numpy as np, json
from scipy.fft import fftn, ifftn, fftfreq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
OUT=Path(__file__).parent
N=40; L=24.; dx=L/N; dv=dx**3; g=2.; dt=.06
x=(np.arange(N)-N//2)*dx
X,Y,Z=np.meshgrid(x,x,x,indexing='ij',sparse=True); r2=X*X+Y*Y+Z*Z
k=2*np.pi*fftfreq(N,dx); k2=k[:,None,None]**2+k[None,:,None]**2+k[None,None,:]**2
inv=np.zeros_like(k2); np.divide(-4*np.pi,k2,out=inv,where=k2>0)
def F(a): return fftn(a)
def I(a): return ifftn(a)
def norm(p): return np.sum(abs(p)**2)*dv
def normalize(p): return p/np.sqrt(norm(p))
def potential(p,G): return G*I(inv*F(abs(p)**2)).real if G else np.zeros_like(r2)
def gaussian(s,offset=0): return np.exp(-((X-offset)**2+Y*Y+Z*Z)/(2*s*s))
def diagnostics(p,G):
    rho=abs(p)**2; m=norm(p); V=potential(p,G)
    kinetic=.5*np.sum(k2*abs(F(p))**2)*dv/N**3
    grav=.5*np.sum(V*rho)*dv
    return dict(norm=float(m),rms=float(np.sqrt(np.sum(r2*rho)*dv/m)),core_mass=float(np.sum(rho[r2<=9])*dv/m),peak=float(rho.max()),energy=float(kinetic+grav),kinetic=float(kinetic),gravity=float(grav))
# Imaginary-time preparation, not real-time formation.
p=normalize(gaussian(2.)); imdt=.08; damp=np.exp(-imdt*k2/2)
for j in range(350):
    p*=np.exp(-imdt*potential(p,g)/2); p=I(damp*F(p)); p*=np.exp(-imdt*potential(p,g)/2); p=normalize(p)
base=p.copy(); perturb=normalize(gaussian(3.0)*np.exp(0.04j*r2)); two=normalize(gaussian(2.1,-4)+gaussian(2.1,4))
phase=np.exp(-1j*dt*k2/2)
def run(name,p,G,steps=200):
    p=p.astype(complex).copy(); v=potential(p,G); rec=[]; snaps={0:abs(p[:,:,N//2])**2}
    for j in range(steps+1):
        if j%10==0: rec.append(dict(t=j*dt,**diagnostics(p,G)))
        if j in [steps//2,steps]: snaps[j]=abs(p[:,:,N//2])**2
        if j==steps: break
        p*=np.exp(-.5j*dt*v); p=I(phase*F(p)); v=potential(p,G); p*=np.exp(-.5j*dt*v)
    print(name,rec[0],rec[-1],flush=True)
    return rec,snaps
cases=[('Relaxed bound state',base,g),('Free wave, same initial state',base,0),('Expanded outward-moving wave',perturb,g),('Expanded free control',perturb,0),('Two initially separate lobes',two,g)]
results={}; images={}
for name,p,G in cases: results[name],images[name]=run(name,p,G)
with open(OUT/'circumpunct_wave_results.json','w') as f: json.dump({'settings':dict(N=N,L=L,g=g,dt=dt,steps=200,imaginary_steps=350,imaginary_dt=imdt),'runs':results},f,indent=2)
fig,axs=plt.subplots(len(cases),4,figsize=(12,13),layout='constrained')
for i,(name,p,G) in enumerate(cases):
    vmax=max(a.max() for a in images[name].values())
    for j,(step,a) in enumerate(images[name].items()):
        axs[i,j].imshow(a.T,origin='lower',extent=[-L/2,L/2]*2,vmin=0,vmax=vmax,cmap='magma'); axs[i,j].set_title(f't={step*dt:g}'); axs[i,j].set_xticks([]); axs[i,j].set_yticks([])
    axs[i,0].set_ylabel(name,fontsize=9)
    d=results[name]; axs[i,3].plot([a['t'] for a in d],[a['rms'] for a in d]); axs[i,3].set_ylabel('RMS radius'); axs[i,3].set_xlabel('Time'); axs[i,3].grid(alpha=.25)
fig.suptitle('Schrodinger-Newton: localization and dispersion (periodic 3D box)',fontsize=15)
fig.savefig(OUT/'circumpunct_wave_test.png',dpi=140)
