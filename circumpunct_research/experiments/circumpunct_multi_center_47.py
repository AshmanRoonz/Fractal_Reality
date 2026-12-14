"""Experiment 47: reciprocal periodic Schrödinger-Poisson + mobile softened masses.
Run: python circumpunct_multi_center_47.py [N] [mode] ; plot via --plot.
Units hbar=m=G=1, wave norm 1, source wave mass W=2 or 0 (test field).
"""
import numpy as np, json, sys, pathlib
from scipy.fft import fftn, ifftn, fftfreq
from scipy.ndimage import map_coordinates, label
P=pathlib.Path(__file__).parent

def simulate(N,mode):
 L=28.; dx=L/N; dv=dx**3; dt=.04; steps=900; relax=350; M=5.; sig=.85; W=0. if mode=='passive' else 2.
 grid=np.meshgrid(*([np.arange(N)*dx-L/2]*3),indexing='ij',sparse=True)
 k=2*np.pi*fftfreq(N,dx); k2=k[:,None,None]**2+k[None,:,None]**2+k[None,None,:]**2
 green=np.zeros_like(k2); np.divide(-4*np.pi,k2,out=green,where=k2>0)
 kin=np.exp(-.5j*dt*k2); imag=np.exp(-.5*.04*k2)
 p=np.array([[-3.5,0.,0.],[3.5,0.,0.]])
 def offset(p): return [(x-q+L/2)%L-L/2 for x,q in zip(grid,p)]
 def norm(psi): return psi/np.sqrt(np.sum(abs(psi)**2)*dv)
 def field(psi,p):
  gs=[]; offs=[]
  for pp in p:
   d=offset(pp); a=np.exp(-sum(x*x for x in d)/(2*sig**2)); a/=a.sum()*dv; gs.append(a); offs.append(d)
  rho=M*(gs[0]+gs[1])+W*abs(psi)**2
  V=ifftn(green*fftn(rho)).real
  acc=np.array([[-dv*np.sum((V-np.sum(V*a)*dv)*a*x)/sig**2 for x in d] for a,d in zip(gs,offs)])
  return V,acc,rho
 psi=norm(sum(np.exp(-sum(x*x for x in offset(pp))/(2*1.4**2)) for pp in p)).astype(complex)
 for _ in range(relax):
  V,_,_=field(psi,p); psi=norm(ifftn(imag*fftn(np.exp(-.04*V)*psi)))
 V,a,_=field(psi,p)
 vc=np.sqrt(max(0,a[0,0]*3.5))
 if mode=='bound':
  # Estimate co-moving dressed masses by monopoles rather than initial local force.
  vc=np.sqrt((M+W/2)/(2*7.))
 v=np.array([[0.,-vc,0.],[0.,vc,0.]])
 if mode=='radial': v*=0
 # Assign smooth opposite orbital phase gradients near each source, not a globally exact boosted eigenstate.
 if mode!='radial':
  x,y,z=grid; psi*=np.exp(1j*vc*y*np.tanh(x/1.4))
 V,a,rho=field(psi,p)
 def metrics(t):
  den=abs(psi)**2; d0=sum(x*x for x in offset(p[0])); d1=sum(x*x for x in offset(p[1])); sep=np.linalg.norm((p[1]-p[0]+L/2)%L-L/2)
  peak=[float(np.max(den[d<2.**2])) if np.any(d<4) else 0 for d in [d0,d1]]
  pts=p[0][None,:]+np.linspace(0,1,101)[:,None]*(p[1]-p[0])[None,:]
  along=map_coordinates(den,((pts+L/2)/dx).T,order=1,mode='grid-wrap'); ratio=float(np.min(along[25:76])/max(min(peak),1e-30))
  # connected components above chosen fraction of weaker near-source peak, no wrap needed for central trajectories
  comps=[]
  for f in [.25,.5,.75]:
   lab,n=label(den>=f*min(peak)); i0=np.unravel_index(np.argmax(np.where(d0<4,den,-1)),den.shape); i1=np.unravel_index(np.argmax(np.where(d1<4,den,-1)),den.shape)
   comps.append(bool(lab[i0]!=0 and lab[i1]!=0 and lab[i0]!=lab[i1]))
  waveK=.5*dv*np.sum(abs(fftn(psi))**2*k2)/N**3
  energy=M/2*np.sum(v*v)+W*waveK+.5*dv*np.sum(rho*V)
  return dict(t=t,sep=sep,local=float(dv*np.sum(den[np.minimum(d0,d1)<4])),local3=float(dv*np.sum(den[np.minimum(d0,d1)<9])),ratio=ratio,split=comps,energy=float(energy),norm=float(dv*np.sum(den)),positions=p.tolist())
 rows=[metrics(0)]; initial=abs(psi[:,:,N//2])**2
 for step in range(steps):
  psi*=np.exp(-.5j*dt*V); v+=.5*dt*a
  psi=ifftn(kin*fftn(psi)); p+=dt*v
  V,a,rho=field(psi,p); psi*=np.exp(-.5j*dt*V); v+=.5*dt*a
  if (step+1)%15==0: rows.append(metrics((step+1)*dt))
 out=dict(N=N,mode=mode,dt=dt,steps=steps,relax=relax,box=L,source_mass=M,sigma=sig,wave_mass=W,initial_speed=vc if mode!='radial' else 0,rows=rows)
 (P/f'exp47_{mode}_{N}.json').write_text(json.dumps(out)); np.savez_compressed(P/f'exp47_{mode}_{N}.npz',initial=initial,final=abs(psi[:,:,N//2])**2)
 print(mode,N, 'sep',min(r['sep'] for r in rows),max(r['sep'] for r in rows),'local3',rows[0]['local3'],rows[-1]['local3'],'split',np.mean([r['split'] for r in rows],axis=0),'norm',max(abs(r['norm']-1) for r in rows),'energy',max(abs(r['energy']-rows[0]['energy']) for r in rows))

def plot():
 import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
 runs=[json.loads(p.read_text()) for p in sorted(P.glob('exp47_*.json'))]; (P/'circumpunct_multi_center_47_results.json').write_text(json.dumps(runs,indent=2))
 fig,ax=plt.subplots(1,3,figsize=(13,4))
 for run in runs:
  r=run['rows']; name=f"{run['mode']} N={run['N']}"; t=[x['t'] for x in r]; ax[0].plot(t,[x['sep'] for x in r],label=name); ax[1].plot(t,[x['local3'] for x in r],label=name); ax[2].plot(t,[x['ratio'] for x in r],label=name)
 for a,title,y in zip(ax,['Center separation','Wave probability near either center','Intercenter density / weaker peak'],['Distance','Within radius 3','Density ratio']): a.set(title=title,xlabel='Time (normalized)',ylabel=y); a.grid(alpha=.2)
 ax[0].legend(fontsize=8); fig.tight_layout(); fig.savefig(P/'circumpunct_multi_center_47.png',dpi=160)
if __name__=='__main__':
 if sys.argv[1]=='--plot': plot()
 else: simulate(int(sys.argv[1]),sys.argv[2])
