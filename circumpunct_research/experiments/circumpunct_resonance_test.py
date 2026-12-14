import numpy as np,json
from scipy.fft import fftn,ifftn,fftfreq
from scipy.ndimage import maximum_filter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
OUT=Path(__file__).parent
N=40; L=28.; dx=L/N; dv=dx**3; dt=.075; steps=400; g=2.
x=(np.arange(N)-N//2)*dx
X,Y,Z=np.meshgrid(x,x,x,indexing='ij',sparse=True); r2=X*X+Y*Y+Z*Z
k=2*np.pi*fftfreq(N,dx); k2=k[:,None,None]**2+k[None,:,None]**2+k[None,None,:]**2
inv=np.zeros_like(k2); np.divide(-4*np.pi,k2,out=inv,where=k2>0)
phase=np.exp(-1j*dt*k2/2)
def norm(p):return float(np.sum(abs(p)**2)*dv)
def normalize(p,m=1.):return p*np.sqrt(m/norm(p))
def potential(p,G):return G*ifftn(inv*fftn(abs(p)**2)).real if G else np.zeros_like(r2)
p=normalize(np.exp(-r2/(2*2.3**2))); damp=np.exp(-.08*k2/2)
for j in range(400):
 p*=np.exp(-.04*potential(p,g)); p=ifftn(damp*fftn(p)); p*=np.exp(-.04*potential(p,g)); p=normalize(p)
base=p
def packet(a,vy):return ifftn(fftn(base)*np.exp(-1j*k[:,None,None]*a))*np.exp(1j*vy*Y)
def diag(p,G):
 rho=abs(p)**2;m=norm(p); V=potential(p,G)
 idx=np.argwhere((rho==maximum_filter(rho,size=5,mode='wrap')) & (rho>=.2*rho.max()))
 idx=sorted(idx,key=lambda q:rho[tuple(q)],reverse=True); chosen=[]
 for q in idx:
  if all(np.linalg.norm((q-z+N/2)%N-N/2)*dx>=2.8 for z in chosen):chosen.append(q)
 sep=balance=None
 if len(chosen)>1:sep=float(np.linalg.norm((chosen[0]-chosen[1]+N/2)%N-N/2)*dx); balance=float(rho[tuple(chosen[1])]/rho[tuple(chosen[0])])
 energy=.5*np.sum(k2*abs(fftn(p))**2)*dv/N**3+.5*np.sum(V*rho)*dv
 return dict(norm=m,energy=float(energy),rms=float(np.sqrt(np.sum(r2*rho)*dv/m)),group_mass=float(np.sum(rho[r2<=9**2])*dv/m),peaks=len(chosen),separation=sep,peak_balance=balance)
def run(p,G):
 p=normalize(p,2.);V=potential(p,G);rec=[];snaps=[]
 for j in range(steps+1):
  if j%10==0:rec.append(dict(t=j*dt,**diag(p,G)))
  if j in [0,steps//2,steps]:snaps.append(abs(p[:,:,N//2])**2)
  if j==steps:break
  p*=np.exp(-.5j*dt*V);p=ifftn(phase*fftn(p));V=potential(p,G);p*=np.exp(-.5j*dt*V)
 return rec,snaps
sep=8.4;v=np.sqrt(g/(2*sep));left=packet(-sep/2,0);right=packet(sep/2,0);orb=packet(-sep/2,-v)+packet(sep/2,v)
cases=[('Collision: phase 0',left+right,g),('Collision: phase pi/2',left+1j*right,g),('Collision: phase pi',left-right,g),('Orbit: gravity',orb,g),('Orbit: free control',orb,0)]
results={};images={};summary={}
for name,p,G in cases:
 rec,snaps=run(p,G);results[name]=rec;images[name]=snaps;tail=[q for q in rec if q['t']>=15]
 summary[name]=dict(initial=rec[0],final=rec[-1],tail_two_resolved_fraction=float(np.mean([q['peaks']==2 and q['separation']>=4 and q['peak_balance']>=.5 for q in tail])),norm_error=max(abs(q['norm']-2) for q in rec),energy_error=max(abs(q['energy']-rec[0]['energy']) for q in rec));print(name,summary[name],flush=True)
# Separate phenomenological phase model, not derived from Schrödinger–Newton.
def phase_run(K,delta=.4,init=2.,h=.01,T=60):
 q=init;rec=[]
 for j in range(round(T/h)+1):
  if j%50==0:rec.append([j*h,q,delta-2*K*np.sin(q)])
  f=lambda z:delta-2*K*np.sin(z)
  a=f(q);b=f(q+h*a/2);c=f(q+h*b/2);d=f(q+h*c);q+=h*(a+2*b+2*c+d)/6
 return rec
phases={str(K):phase_run(K) for K in [0,.1,.3,.6]}
with open(OUT/'circumpunct_resonance_results.json','w') as f:json.dump(dict(settings=dict(N=N,L=L,dt=dt,steps=steps,g=g,initial_separation=sep,orbital_speed=v,group_radius=9),summary=summary,runs=results,phase_model=phases),f,indent=2)
fig,axs=plt.subplots(len(cases),4,figsize=(12,12),layout='constrained')
for i,(name,_,_) in enumerate(cases):
 vmax=max(a.max() for a in images[name])
 for j,a in enumerate(images[name]):
  axs[i,j].imshow(a.T,origin='lower',extent=[-L/2,L/2]*2,vmin=0,vmax=vmax,cmap='magma');axs[i,j].set_title(f't={j*steps*dt/2:g}');axs[i,j].set_xticks([]);axs[i,j].set_yticks([])
 axs[i,0].set_ylabel(name,fontsize=10);rec=results[name];axs[i,3].plot([a['t'] for a in rec],[a['group_mass'] for a in rec]);axs[i,3].set_ylim(0,1.05);axs[i,3].set_ylabel('Group mass fraction');axs[i,3].grid(alpha=.25)
fig.suptitle('Phase-sensitive wave interactions: Schrödinger–Newton model');fig.savefig(OUT/'circumpunct_resonance_test.png',dpi=140)
fig,ax=plt.subplots(figsize=(8,4),layout='constrained')
for K,r in phases.items():ax.plot([q[0] for q in r],[q[2] for q in r],label=f'K = {K}')
ax.axhline(0,color='gray',lw=.8);ax.set(xlabel='Time',ylabel='Relative phase velocity',title='Reduced phase model: frequency mismatch = 0.4');ax.legend();fig.savefig(OUT/'circumpunct_phase_lock.png',dpi=140)
