"""Fixed-profile, spherical semiclassical charge model of the B=1 Skyrme hedgehog.
Requires circumpunct_gravitating_wholes.py. No physical calibration. Electrostatic
Maxwell field and optional radial rotor susceptibility only; not full gauged Skyrme.
"""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import simpson, cumulative_trapezoid
from scipy.sparse import diags, bmat, csr_matrix
from scipy.sparse.linalg import spsolve
from circumpunct_gravitating_wholes import solve

def calc(R):
    sol,_=solve(0,R,1e-7,eps=1e-3)
    r=np.geomspace(.001,R,30001); f,fp=sol.sol(r)[:2]; s=np.sin(f)**2
    b=-2/np.pi*s*fp
    w=16*np.pi/3*r*r*s*(1+fp*fp+s/r**2)
    # raw truncation diagnostics; normalize separately on numerical domain
    B=simpson(b,x=r); I=simpson(w,x=r); b/=B; w/=I
    out=dict(R=R,B_raw=B,I_raw=I,mean_square_b=simpson(r*r*b,x=r),mean_square_i=simpson(r*r*w,x=r))
    out['mean_square_neutral']=(out['mean_square_b']-out['mean_square_i'])/2
    profiles={}
    for name,m in [('charged',.5),('neutral',-.5)]:
        q=b/2+m*w; Q=cumulative_trapezoid(q,r,initial=0); qtot=simpson(q,x=r)
        # rationalized units, e=1. exterior tail assumes density cut off at R.
        E=Q/(4*np.pi*r*r); energy=simpson(Q*Q/(8*np.pi*r*r),x=r)+qtot*qtot/(8*np.pi*R)
        pot=Q[-1]/(4*np.pi*R)+(-cumulative_trapezoid(E[::-1],r[::-1],initial=0))[::-1]
        ks=[0,.025,.05,.1,.25,.5,1,2,4]
        F=[float(simpson(q*np.sinc(k*r/np.pi),x=r)) for k in ks]
        imax=np.argmax(Q)
        profiles[name]=dict(total=qtot,coulomb_energy=energy,max_enclosed=float(Q[imax]),r_at_max=float(r[imax]),central_potential=float(pot[0]),form_factors=dict(zip(map(str,ks),F)),enclosed={str(x):float(np.interp(x,r,Q)) for x in [.25,.5,1,2,3,5,10,20] if x<=R})
    out['charges']=profiles
    return out

# Finite-volume spherical Maxwell solve, fixed normalized radial densities and
# local isorotation susceptibility. At fixed I3, omega is a Lagrange multiplier.
# Maxwell: -div grad V = e(b/2 + w*(omega-e V))/(4pi r^2), with int w*(omega-e V)=m.
# Here w is normalized to 1; coupling eta=e^2*I is varied in rescaled V/e units.
def feedback(R,n,eta,m):
    sol,_=solve(0,R,1e-7,eps=1e-3)
    h=R/n; r=(np.arange(n)+.5)*h; f,fp=sol.sol(np.maximum(r,.001))[:2]; s=np.sin(f)**2
    b=-2/np.pi*s*fp*h; b/=b.sum()
    w=16*np.pi/3*r*r*s*(1+fp*fp+s/r**2)*h; w/=w.sum()
    # conductance at cell faces; boundary condition matches 1/r exterior at R.
    c=4*np.pi*(np.arange(1,n)*h)**2/h
    diag=np.r_[0,c]+np.r_[c,0]; diag[-1]+=4*np.pi*R*R/(R+h/2)
    K=diags([-c,diag,-c],[-1,0,1],format='csr')
    # V/e=u; dimensionless local isospin density w*(z-eta*u), z=I*omega
    mat=bmat([[K+diags(eta*w),csr_matrix(-w[:,None])],[csr_matrix(-eta*w[None,:]),csr_matrix([[1.]])]],format='csr')
    ans=spsolve(mat,np.r_[b/2,m]); u,z=ans[:-1],ans[-1]; q=b/2+w*(z-eta*u); Q=np.cumsum(q)
    flux=np.r_[c*(u[:-1]-u[1:]),4*np.pi*R*R/(R+h/2)*u[-1]]
    return dict(R=R,n=n,eta=eta,m=m,total=float(q.sum()),flux_error=float(np.max(abs(Q-flux))),field_energy=float(.5*u@(K@u)),max_enclosed=float(Q.max()),z=float(z),central_potential=float(u[0]),mean_square=float(q@(r*r)))

if __name__=='__main__':
    results=dict(profiles=[calc(R) for R in [20,40,80]],feedback=[feedback(40,n,eta,m) for n in [2000,4000] for eta in [0,1,10] for m in [.5,-.5]])
    Path(__file__).with_name('circumpunct_collective_charge_results.json').write_text(json.dumps(results,indent=2))
    print(json.dumps(results,indent=2))
