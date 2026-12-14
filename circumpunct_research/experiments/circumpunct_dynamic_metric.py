import os
import numpy as np
from scipy.integrate import solve_ivp

N=int(os.environ.get("N",64)); L=2*np.pi; dx=L/N; x=np.arange(N)*dx
T=np.linspace(0,8,321)
# Plane-symmetric discretization of 3+1 metric ds²=-dt²+exp(2q)(dx²+dy²+dz²).
# All energies per unit transverse coordinate area; canonical momentum densities.
def D(u): return (np.roll(u,-1,axis=-1)-u)/dx
def div(f): return (f-np.roll(f,1,axis=-1))/dx
def unpack(z): return z.reshape(6,N)
def energy(z,m):
    u,v,p,s,q,P=unpack(z); fields=np.array([u,v]); mom=np.array([p,s]);
    e=np.exp((q+np.roll(q,-1))/2)
    hf=.5*dx*np.sum(np.exp(-3*q)*mom**2+e*D(fields)**2)
    hg=.5*dx*np.sum(P**2+D(q)**2+m*m*q*q)
    return hf,hg

def rhs(t,z,m,back=True):
    u,v,p,s,q,P=unpack(z); fields=np.array([u,v]); mom=np.array([p,s]);
    e=np.exp((q+np.roll(q,-1))/2); slopes=D(fields)
    rate=np.exp(-3*q)*mom; force=div(e*slopes)
    edge=e*np.sum(slopes**2,axis=0)
    source=1.5*np.exp(-3*q)*np.sum(mom**2,axis=0)-.25*(edge+np.roll(edge,1))
    return np.vstack([rate,force,P,div(D(q))-m*m*q+back*source]).ravel()

def curvature(q):
    # Exact continuum conformal formula evaluated with periodic centered differences.
    dq=(np.roll(q,-1)-np.roll(q,1))/(2*dx)
    return np.exp(-2*q)*(-4*div(D(q))-2*dq*dq)

z0=np.vstack([.18*np.sin(x), .12*np.cos(2*x), .15*np.cos(x), .09*np.sin(2*x), .025*np.cos(x), .02*np.sin(x)]).ravel()
for m,back in [(0.5,True),(2.,True),(.5,False)]:
    sol=solve_ivp(lambda t,z:rhs(t,z,m,back),[T[0],T[-1]],z0,t_eval=T,method='DOP853',rtol=2e-11,atol=2e-13)
    assert sol.success
    energies=np.array([energy(z,m) for z in sol.y.T]); total=energies.sum(axis=1)
    qs=sol.y[4*N:5*N].T
    Rs=np.array([curvature(q) for q in qs]); speeds=np.exp(-qs)
    print(f'm={m} reciprocal={back}: drift={np.max(np.abs(total-total[0]))/total[0]:.9g}, max_q={np.max(np.abs(qs)):.9g}, max_R={np.max(np.abs(Rs)):.9g}, speed_range=[{speeds.min():.9g},{speeds.max():.9g}], max_field_transfer={np.max(np.abs(energies[:,0]-energies[0,0])):.9g}')
    if back and m==.5:
        print('selected time samples (t, field energy, geometry energy, max |R|):')
        for i in [0,40,80,120,160,200,240,280,320]: print(f'{T[i]:g} {energies[i,0]:.9g} {energies[i,1]:.9g} {np.max(np.abs(Rs[i])):.9g}')
        # Instantaneous energy gradient checks on random states (central finite differences).
        rng=np.random.default_rng(4); z=z0+.01*rng.normal(size=z0.size); w=rng.normal(size=z.size); h=1e-6
        fd=(sum(energy(z+h*w,m))-sum(energy(z-h*w,m)))/(2*h)
        deriv=rhs(0,z,m,True).reshape(6,N); grad=np.vstack([-deriv[2:4],deriv[:2],-deriv[5],deriv[4]])*dx
        print('directional gradient error',abs(fd-grad.ravel()@w))
        print('semidiscrete Hamiltonian derivative',grad.ravel()@deriv.ravel())
# Characteristic principal symbol: freeze q and check numerical dispersion for identical fields,
# and a counterexample with the second field gradient coefficient multiplied by beta.
for q in [-.1,0,.1]:
    for beta in [1,1.21]:
        k=1; omega1=np.exp(-q)*2*np.sin(k*dx/2)/dx; omega2=np.sqrt(beta)*omega1
        print(f'q={q:+.1f} beta={beta}: ratio={omega2/omega1:.9g}; low-k c1={np.exp(-q):.9g} c2={np.sqrt(beta)*np.exp(-q):.9g}')
# Flat initial geometry: isolate generation of curvature by the fields.
flat=z0.copy(); flat[4*N:]=0
for back in [True,False]:
    sol=solve_ivp(lambda t,z:rhs(t,z,.5,back),[0,8],flat,t_eval=T,method='DOP853',rtol=2e-11,atol=2e-13)
    assert sol.success
    qs=sol.y[4*N:5*N].T
    energies=np.array([energy(z,.5) for z in sol.y.T]); total=energies.sum(axis=1)
    print(f'flat start reciprocal={back}: max_q={np.max(np.abs(qs)):.9g} max_R={max(np.max(np.abs(curvature(q))) for q in qs):.9g} drift={np.max(np.abs(total-total[0]))/total[0]:.9g} final_geo_energy={energies[-1,1]:.9g}')
