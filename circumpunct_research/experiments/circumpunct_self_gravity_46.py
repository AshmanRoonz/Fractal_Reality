"""Experiment 46: periodic dimensionless Schrödinger-Poisson with fixed regularized central source.
Run: python circumpunct_self_gravity_46.py [N] [case]; python ... plot
"""
import numpy as np, json, sys, pathlib
from scipy.fft import fftn,ifftn,fftfreq
P=pathlib.Path(__file__).parent
L=24.; alpha=.8; sigma=.65
cases={'fixed_ground':(0.,0),'self_ground':(1.,0),'fixed_vortex':(0.,1),'self_vortex':(1.,1)}
def run(N,name):
 g,m=cases[name]; dx=L/N; dv=dx**3
 x=(np.arange(N)-N//2)*dx; X,Y,Z=np.meshgrid(x,x,x,indexing='ij'); r2=X*X+Y*Y+Z*Z; r=np.sqrt(r2)
 k=2*np.pi*fftfreq(N,dx); kx,ky,kz=np.meshgrid(k,k,k,indexing='ij'); k2=kx*kx+ky*ky+kz*kz
 inv=np.zeros_like(k2); np.divide(-4*np.pi,k2,out=inv,where=k2>0)
 def fft(q):return fftn(q,workers=2)
 def ifft(q):return ifftn(q,workers=2)
 def pot(rho):return ifft(fft(rho)*inv).real
 def norm(q):return q/np.sqrt(np.sum(abs(q)**2)*dv)
 src=np.exp(-r2/(2*sigma**2));src/=src.sum()*dv; V0=alpha*pot(src)
 def V(q):return V0+g*pot(abs(q)**2) if g else V0
 def stats(q):
  rho=abs(q)**2; f=fft(q); K=float(.5*np.sum(k2*abs(f)**2)*dv/N**3); W0=float(np.sum(V0*rho)*dv); Ws=float(.5*g*np.sum(rho*pot(rho))*dv) if g else 0.
  Lz=float(np.sum(np.conj(q)*(-1j)*(X*ifft(1j*ky*f)-Y*ifft(1j*kx*f))).real*dv)
  # phase winding on square loop at z=0, radius 2 grid units
  a=N//2; b=max(2,round(1.8/dx)); ids=[(i,a-b) for i in range(a-b,a+b)]+[(a+b,j) for j in range(a-b,a+b)]+[(i,a+b) for i in range(a+b,a-b,-1)]+[(a-b,j) for j in range(a+b,a-b,-1)]; z=np.array([q[i,j,a] for i,j in ids]); winding=float(np.sum(np.angle(np.roll(z,-1)*np.conj(z)))/(2*np.pi))
  return {'norm':float(rho.sum()*dv),'energy':K+W0+Ws,'kinetic':K,'central_energy':W0,'self_energy':Ws,'r_rms':float(np.sqrt(np.sum(r2*rho)*dv)),'inside_3':float(rho[r<=3].sum()*dv),'Lz':Lz,'winding':winding,'edge_probability':float(rho[r>10].sum()*dv)}
 q=norm(np.exp(-r2/(2*(2.6 if m==0 else 4.)**2))*(X+1j*Y if m else 1)).astype(complex)
 dt=.10; prop=np.exp(-dt*k2/2); prev=stats(q)['energy']; relax=[]
 for i in range(400):
  q=q*np.exp(-dt*V(q)/2); q=ifft(fft(q)*prop); q=norm(q*np.exp(-dt*V(q)/2));
  if (i+1)%100==0: relax.append({'step':i+1,**stats(q)})
 # asymmetric amplitude + radial phase perturbation, then free conservative evolution
 ref=q.copy(); base=stats(q); q=norm(q*(1+.12*X*np.exp(-r2/32))*np.exp(1j*.10*r2*np.exp(-r2/25)))
 dt=.04; prop=np.exp(-1j*dt*k2/2); trace=[]
 for i in range(501):
  if i%25==0: trace.append({'t':i*dt,**stats(q),'overlap':float(abs(np.vdot(ref,q)*dv)**2)})
  if i==500:break
  q=q*np.exp(-1j*dt*V(q)/2);q=ifft(fft(q)*prop);q=q*np.exp(-1j*dt*V(q)/2)
 out={'N':N,'L':L,'alpha':alpha,'softening_sigma':sigma,'g':g,'m_seed':m,'relax':relax,'base':base,'trace':trace,'max_norm_error':max(abs(s['norm']-1) for s in trace),'max_energy_drift':max(abs(s['energy']-trace[0]['energy']) for s in trace)}
 (P/f'exp46_{name}_{N}.json').write_text(json.dumps(out,indent=2)); np.savez_compressed(P/f'exp46_{name}_{N}.npz',x=x,density=abs(ref[:,:,N//2])**2,final=abs(q[:,:,N//2])**2)
 print(name,N,base,'final',trace[-1], 'drift',out['max_energy_drift'],flush=True)
def plot():
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 data={name:json.loads((P/f'exp46_{name}_40.json').read_text()) for name in cases}; checks={f.stem:json.loads(f.read_text()) for f in P.glob('exp46_*_48.json')}; (P/'circumpunct_self_gravity_46_results.json').write_text(json.dumps({'cases':data,'resolution_checks':checks},indent=2))
 fig,ax=plt.subplots(2,2,figsize=(11,8)); labels={'fixed_ground':'Fixed center, ground','self_ground':'Self-gravity, ground','fixed_vortex':'Fixed center, vortex','self_vortex':'Self-gravity, vortex'}
 for name,d in data.items():
  tr=d['trace'];t=[s['t'] for s in tr];ax[0,0].plot(t,[s['r_rms'] for s in tr],label=labels[name]);ax[0,1].plot(t,[s['overlap'] for s in tr],label=labels[name]);
  if d['m_seed']:ax[1,0].plot(t,[s['Lz'] for s in tr],label=labels[name])
 ax[0,0].set(ylabel='RMS radius',xlabel='Time');ax[0,1].set(ylabel='Squared overlap with relaxed state',xlabel='Time');ax[1,0].set(ylabel='Mean angular momentum Lz',xlabel='Time');
 for a in [ax[0,0],ax[0,1],ax[1,0]]:a.legend(fontsize=8);a.grid(alpha=.2)
 for name in ('fixed_ground','self_ground','fixed_vortex','self_vortex'):
  z=np.load(P/f'exp46_{name}_40.npz');ax[1,1].plot(z['x'],z['density'][:,20],label=labels[name]);
 ax[1,1].set(xlabel='Position (equatorial slice)',ylabel='Relaxed density');ax[1,1].legend(fontsize=8);ax[1,1].grid(alpha=.2);fig.suptitle('Experiment 46 | Fixed center and self-consistent wave field');fig.tight_layout();fig.savefig(P/'circumpunct_self_gravity_46.png',dpi=170)
if __name__=='__main__':
 if sys.argv[1]=='plot':plot()
 else:run(int(sys.argv[1]),sys.argv[2])
