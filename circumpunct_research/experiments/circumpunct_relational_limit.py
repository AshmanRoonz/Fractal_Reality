import numpy as np, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
out=Path(__file__).parent
# Periodic graphs, circumference 2pi in each direction, c=1, Omega=.7.
# Dispersion obtained from graph adjacency and checked against explicit operator.
Omega=.7
Ns=np.array([16,32,64,128,256])
ks=np.array([[1,0,0],[1,1,0],[1,1,1],[2,1,0],[2,2,1],[3,0,0],[3,2,1]])
rows=[]
for N in Ns:
 a=2*np.pi/N
 lam=4/a**2*np.sum(np.sin(a*ks/2)**2,axis=1)
 exact=np.sum(ks**2,axis=1)+Omega**2
 w2=lam+Omega**2
 err=np.abs(w2-exact)/exact
 aniso=abs(w2[4]-w2[5])/(9+Omega**2)
 rows.append(dict(N=int(N),a=a,mean_relative_omega_squared_error=float(err.mean()),max_relative_omega_squared_error=float(err.max()),directional_splitting=float(aniso)))
# Independent graph stencil check, no assumed continuum differential operator.
N=32;a=2*np.pi/N
coords=np.arange(N)*a
phase=2*coords[:,None,None]+coords[None,:,None]+3*coords[None,None,:]
u=np.exp(1j*phase)
Lu=sum((2*u-np.roll(u,1,axis=j)-np.roll(u,-1,axis=j))/a**2 for j in range(3))
lam=4/a**2*sum(np.sin(a*np.array([2,1,3])/2)**2)
stencil_res=float(np.linalg.norm(Lu-lam*u)/np.linalg.norm(lam*u))
# Identical nearest-neighbor local law permits multiple dimensions.
# Heat kernel spectral dimension on periodic graphs; use exact graph eigenvalues.
# Unit lattice spacing, N=128, intermediate diffusion times before finite-size saturation.
t=np.geomspace(2,32,40); N=128
l=4*np.sin(np.pi*np.arange(N)/N)**2
p=np.mean(np.exp(-t[:,None]*l),axis=1)
slope=np.polyfit(np.log(t),np.log(p),1)[0]
dims=[dict(graph_dimension=d,estimated_spectral_dimension=float(-2*d*slope)) for d in (1,2,3,4)]
# Promote each bond to independent dynamical variable. H = kinetic + potential.
# w_eq = w0 - (difference)^2/(2*kappa) (conditional static minimum).
# Use dimensionless lattice units a=1, w0=1, kappa=4, bond inertia=1.
N=24;kappa=4.; w0=1.
x=np.arange(N)-N//2
r=np.sqrt(x[:,None,None]**2+x[None,:,None]**2+x[None,None,:]**2)
phi=.5*np.maximum(1-r**2/9,0)**2
D=np.stack([np.roll(phi,-1,axis=j)-phi for j in range(3)])
delta=-D**2/(2*kappa)
# Compare static spatial support with inverse graph Laplacian of a localized positive source,
# zero mode removed for periodic boundary. This is a Newtonian comparator, not part of the model.
source=np.sum(D**2,axis=0);source-=source.mean()
l=4*np.sin(np.pi*np.arange(N)/N)**2
L=l[:,None,None]+l[None,:,None]+l[None,None,:]
L[0,0,0]=1
p_hat=np.fft.fftn(source)/L;p_hat[0,0,0]=0
potential=np.fft.ifftn(p_hat).real
shell=[]
for rr in range(1,11):
 mask=(r>=rr-.5)&(r<rr+.5)
 shell.append(dict(r=rr,bond_response=float(np.mean(np.linalg.norm(delta,axis=0)[mask])),poisson_response=float(np.mean(np.abs(potential[mask])))))
# Check actual coupled evolution and energy with velocity Verlet, small grid.
def integrate(dt):
 n=12;x=np.arange(n)-n//2;r2=x[:,None,None]**2+x[None,:,None]**2+x[None,None,:]**2
 q=.3*np.exp(-r2/4);v=np.zeros_like(q);w=np.ones((3,n,n,n));z=np.zeros_like(w)
 def forces(q,w):
  d=np.stack([np.roll(q,-1,axis=j)-q for j in range(3)])
  f=-Omega**2*q+sum(w[j]*d[j]-np.roll(w[j]*d[j],1,axis=j) for j in range(3))
  g=-kappa*(w-1)-.5*d*d
  return f,g,d
 def energy(q,v,w,z):
  _,_,d=forces(q,w)
  return .5*(np.sum(v*v)+Omega**2*np.sum(q*q)+np.sum(w*d*d)+np.sum(z*z)+kappa*np.sum((w-1)**2))
 E0=energy(q,v,w,z); emax=0.; wmin=1.;f,g,_=forces(q,w)
 for _ in range(round(12/dt)):
  v+=.5*dt*f;z+=.5*dt*g;q+=dt*v;w+=dt*z
  f,g,_=forces(q,w);v+=.5*dt*f;z+=.5*dt*g
  emax=max(emax,abs(energy(q,v,w,z)/E0-1));wmin=min(wmin,w.min())
 return dict(dt=dt,max_relative_energy_error=float(emax),min_weight=float(wmin))
results=dict(dispersion=rows,dispersion_error_order=float(-np.polyfit(np.log(Ns),np.log([v['mean_relative_omega_squared_error'] for v in rows]),1)[0]),anisotropy_order=float(-np.polyfit(np.log(Ns),np.log([v['directional_splitting'] for v in rows]),1)[0]),stencil_residual=stencil_res,graph_dimension=dims,gravity_probe=dict(max_bond_response=float(np.max(np.abs(delta))),max_bond_response_outside_radius5=float(np.max(np.abs(delta[:,r>=5]))),max_poisson_response_outside_radius5=float(np.max(np.abs(potential[r>=5]))),shell=shell,bond_linear_mode_frequency=float(np.sqrt(kappa)),evolution=[integrate(.025),integrate(.0125)]))
(out/'circumpunct_relational_limit_results.json').write_text(json.dumps(results,indent=2))
fig,ax=plt.subplots(figsize=(7,4.4));ax.loglog(Ns,[v['mean_relative_omega_squared_error'] for v in rows],'o-',label='Mean dispersion error');ax.loglog(Ns,[v['directional_splitting'] for v in rows],'s-',label='Equal-|k| direction splitting');ax.loglog(Ns,rows[0]['mean_relative_omega_squared_error']*(Ns[0]/Ns)**2,'--',label=r'$N^{-2}$ reference');ax.set(xlabel='Sites per axis (fixed circumference)',ylabel='Relative error in squared frequency',title='Relational lattice: continuum limit');ax.grid(alpha=.25,which='both');ax.legend();fig.tight_layout();fig.savefig(out/'circumpunct_relational_dispersion.png',dpi=170);plt.close(fig)
fig,ax=plt.subplots(figsize=(7,4.4));rr=[v['r'] for v in shell];b=np.array([v['bond_response'] for v in shell]);p=np.array([v['poisson_response'] for v in shell]);ax.plot(rr,b/b.max(),'o-',label='Local bond response');ax.plot(rr,p/p.max(),'s-',label='Graph Poisson comparator');ax.set(xlabel='Distance from source (lattice sites)',ylabel='Normalized mean absolute response',title='Local adaptation does not generate a long-range field');ax.legend();ax.grid(alpha=.25);fig.tight_layout();fig.savefig(out/'circumpunct_relational_gravity.png',dpi=170);plt.close(fig)
print(json.dumps(results,indent=2))
