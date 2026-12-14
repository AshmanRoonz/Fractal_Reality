"""Scale tests using the previous Einstein-Skyrme solver. Run from this directory.
Units and equations follow circumpunct_gravitating_wholes.py.
Extended-body forces are rigid spherical Newtonian proxies, not a relativistic binary solution.
"""
import numpy as np
from scipy.integrate import cumulative_trapezoid, simpson
from scipy.interpolate import PchipInterpolator
from scipy.special import roots_legendre
from pathlib import Path
import json
from circumpunct_gravitating_wholes import solve, rhs

def profile(sol, alpha, outer):
    r=np.geomspace(1e-3,outer,30001)
    f,v,m,l=sol.sol(r); y=np.sin(f)**2/r**2; N=1-2*alpha*m/r
    e2=N*v*v+2*y; e4=2*N*v*v*y+y*y
    rho=e2+e4; active=2*e4
    return r,rho,active

def cumulative(r,rho):
    mass=cumulative_trapezoid(r*r*rho,r,initial=0)
    mass+=r[0]**3*rho[0]/3
    return mass

def force_ratio(D,r,source,target,n):
    # F/(G M_s M_t / D^2), angular average of radial field over target.
    # Integrate source shell theorem field with target radial density.
    mu,w=roots_legendre(n); cum=cumulative(r,source); total=cum[-1]
    interp=PchipInterpolator(np.r_[0,r],np.r_[0,cum/total])
    s=r[:,None]; rr=np.sqrt((D-s)**2+2*D*s*(1+mu[None,:])) # angle +mu
    rr=np.maximum(rr,1e-15)
    mf=interp(np.minimum(rr,r[-1])); proj=(D+s*mu[None,:])/rr**3
    av=(mf*proj)@w/2
    norm=simpson(r*r*target,x=r)
    return float(D*D*simpson(r*r*target*av,x=r)/norm)

def main():
    outer=60; flat,meta=solve(0,outer,1e-7,eps=1e-3)
    r,rho,active=profile(flat,0,outer); R=meta['radius']; me=cumulative(r,rho); ma=cumulative(r,active)
    print('flat', R, me[-1],ma[-1],flush=True)
    probes=[]; extended=[]
    for q in [1,2,3,5,10,20]:
        D=q*R
        probes.append(dict(R=q,energy=float(np.interp(D,r,me)/me[-1]),active=float(np.interp(D,r,ma)/ma[-1])))
        # fewer radial points for angular quadrature; compare refinement
        rr=r[::12]; er=rho[::12]; ar=active[::12]
        row=dict(R=q,energy=force_ratio(D,rr,er,er,160),active=force_ratio(D,rr,ar,er,160),active_refined=force_ratio(D,r[::6],active[::6],rho[::6],320))
        extended.append(row); print('extended',row,flush=True)
    relativistic=[]; prev=flat
    for a in [.002,.005,.01,.02]:
        prev,met=solve(a,outer,1e-7,prev,eps=1e-3)
        M=met['mass_4pi']; Rg=met['radius']; rows=[]
        for q in [1,2,3,5,10,20]:
            x=q*Rg; f,v,m,l=prev.sol(x); N=1-2*a*m/x; S=np.exp(l)
            mp,lp=rhs(a)(np.array([x]),prev.sol(np.array([x])))[2:,0]
            Np=2*a*(m/x**2-mp/x)
            acc=np.sqrt(N)*(lp+Np/(2*N)) # proper acceleration of static observer
            ref=a*M/(x*x*np.sqrt(1-2*a*M/x)) # Schwarzschild same asymptotic mass
            rows.append(dict(R=q,mass_fraction=float(m/M),acceleration_ratio=float(acc/ref),lapse_ratio=float(S*np.sqrt(N)/np.sqrt(1-2*a*M/x))))
        relativistic.append(dict(alpha=a,mass=M,radius=Rg,rows=rows));print('GR',a,rows,flush=True)
    # two equal point constituents, total mass 1, locations z=+-a with a=1.
    # On axial and equatorial rays compare radial force to a central monopole.
    multipoles=[]
    for q in [2,3,5,10,20,40,80]:
        axis=q*q/2*((q-1)**-2+(q+1)**-2)
        equator=(1+1/q**2)**(-1.5)
        multipoles.append(dict(r_over_a=q,axis_ratio=axis,equator_ratio=equator,axis_scaled=(axis-1)*q*q,equator_scaled=(equator-1)*q*q))
    result=dict(flat_radius=meta['radius'],flat_mass_4pi=float(me[-1]),active_mass_4pi=float(ma[-1]),probes=probes,extended=extended,relativistic=relativistic,multipoles=multipoles)
    Path(__file__).with_name('circumpunct_gravity_scales_results.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':main()
