"""Experiment 45: fixed point-source Newtonian Schrödinger model, units hbar=m=1.
Numerical radial eigensolver and norm-preserving Crank-Nicolson evolution.
No self-gravity, relativity, or physical surface is assumed/claimed.
"""
import numpy as np
from scipy.linalg import eigh_tridiagonal, solve_banded
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import json
from pathlib import Path
out=Path(__file__).parent

def operator(g,l,dr,R):
    r=np.arange(1,round(R/dr))*dr
    d=1/dr**2+l*(l+1)/(2*r**2)-g/r
    e=np.full(len(r)-1,-.5/dr**2)
    return r,d,e

def eigen(g,l,dr=.01,R=100):
    r,d,e=operator(g,l,dr,R)
    E,u=eigh_tridiagonal(d,e,select='i',select_range=(0,0))
    p=u[:,0]**2
    n=l+1
    return dict(g=g,l=l,energy=float(E[0]),analytic_energy=-g*g/(2*n*n),mean_radius=float(r@p),analytic_radius=(3*n*n-l*(l+1))/(2*g),r90=float(np.interp(.9,np.cumsum(p),r))),r,p/dr

rows=[]; profiles={}
for g in [.5,1,2,4]:
    for l in [0,1,2]:
        row,r,p=eigen(g,l);rows.append(row)
        if g==1: profiles[l]=(r,p)
resolution=[]
for dr in [.08,.04,.02,.01,.005]:
    row,_,_=eigen(4,0,dr)
    resolution.append(dict(dr=dr,relative_energy_error=abs(row['energy']/row['analytic_energy']-1)))

def evolve(g,dr=.025,dt=.02,T=20,R=100):
    r,d,e=operator(g,0,dr,R)
    u=r*np.exp(-r*r/(2*3**2));u=(u/np.linalg.norm(u)).astype(complex)
    def H(u):
        y=d*u.copy(); y[1:]+=e*u[:-1];y[:-1]+=e*u[1:];return y
    E0=np.vdot(u,H(u)).real
    if g>0:
        vals,vecs=eigh_tridiagonal(d,e,select='v',select_range=(-100,-1e-10))
        bound=float(np.sum(abs(vecs.T@u)**2))
    else: bound=0.
    ab=np.zeros((3,len(r)),complex);ab[1]=1+.5j*dt*d;ab[0,1:]=ab[2,:-1]=.5j*dt*e
    records=[];maxnorm=maxenergy=0.
    for i in range(round(T/dt)+1):
        if i%10==0:
            p=abs(u)**2;En=np.vdot(u,H(u)).real
            maxnorm=max(maxnorm,abs(p.sum()-1));maxenergy=max(maxenergy,abs(En-E0))
            records.append(dict(t=i*dt,mean_r=float(r@p),core=float(p[r<=5].sum()),outer=float(p[r>80].sum())))
        if i<round(T/dt):u=solve_banded((1,1),ab,u-.5j*dt*H(u),check_finite=False)
    return dict(g=g,initial_energy=float(E0),bound_fraction=bound,max_norm_error=maxnorm,max_energy_error=maxenergy,records=records)
trajectories=[evolve(g) for g in [0,.1,1]]
# Pure l=1, m=+1/-1 states have same radial probability and energy.
# On the equator their normalized angular factors are exp(+/-i phi).
# Coherent equal-weight superposition has angular probability 2 cos² phi.
phi=np.linspace(0,2*np.pi,2048,endpoint=False);plus=np.exp(1j*phi);minus=np.exp(-1j*phi);standing=(plus+minus)/np.sqrt(2)
angular=[]
for name,z,L in [('positive circulation',plus,1),('negative circulation',minus,-1),('standing superposition',standing,0)]:
    p=abs(z)**2
    winding=float(np.sum(np.angle(np.roll(z,-1)*z.conj()))/(2*np.pi)) if min(p)>1e-10 else None
    angular.append(dict(state=name,mean_Lz=L,winding=winding,density_contrast=float((p.max()-p.min())/(p.max()+p.min())),mean_equatorial_density=float(p.mean())))
results=dict(eigenstates=rows,resolution=resolution,trajectories=trajectories,angular=angular,assumptions='Fixed attractive 1/r potential, imposed nonrelativistic Schrödinger dynamics, Dirichlet radial box, no self-gravity.')
(out/'circumpunct_convergence_circulation_results.json').write_text(json.dumps(results,indent=2))
fig,axs=plt.subplots(2,2,figsize=(11,8),layout='constrained')
for l,(r,p) in profiles.items(): axs[0,0].plot(r,p,label=f'l = {l}')
axs[0,0].set(xlim=(0,20),xlabel='Radius (normalized)',ylabel='Radial probability density',title='Bound states at equal attraction g = 1');axs[0,0].legend()
for t in trajectories:
    axs[0,1].plot([s['t'] for s in t['records']],[s['mean_r'] for s in t['records']],label=f"g = {t['g']}")
    axs[1,0].plot([s['t'] for s in t['records']],[s['core'] for s in t['records']],label=f"g = {t['g']}")
axs[0,1].set(xlabel='Time',ylabel='Mean radius',title='Same initial packet, different attraction');axs[0,1].legend()
axs[1,0].set(xlabel='Time',ylabel='Probability inside r = 5',title='Localization is not dissipative relaxation');axs[1,0].legend()
axs[1,1].plot(phi,abs(plus)**2,label='Either circulating state');axs[1,1].plot(phi,abs(standing)**2,label='Standing superposition');axs[1,1].set(xlabel='Azimuthal angle (rad)',ylabel='Relative equatorial density',title='Same energy and radial density, different organization');axs[1,1].legend()
fig.suptitle('Experiment 45 | Convergence, circulation and dispersion',fontsize=15);fig.savefig(out/'circumpunct_convergence_circulation.png',dpi=160)
for row in rows: print(row)
print('resolution',resolution)
for t in trajectories: print({k:v for k,v in t.items() if k!='records'}, t['records'][0],t['records'][-1], 'radius range', min(s['mean_r'] for s in t['records']),max(s['mean_r'] for s in t['records']))
print(angular)
