"""Collective translation of the flat-space hedgehog, c=a=b=1.
All extensive quantities divided by 4*pi. Uses prior radial solver.
Boosted energy integrated from transformed derivative Gram matrix;
finite-k form factors are static rigid-source diagnostics, not tidal Love numbers.
"""
import numpy as np
from scipy.integrate import simpson
from numpy.polynomial.legendre import leggauss
from pathlib import Path
import json
from circumpunct_gravitating_wholes import solve

def experiment(outer,tol,eps):
 sol,_=solve(0,outer,tol,eps=eps)
 r=np.geomspace(eps,outer,18001); f,fp=sol.sol(r)[:2]
 x=fp**2;y=(np.sin(f)/r)**2
 e2=x+2*y;e4=2*x*y+y*y
 integ=lambda q: float(simpson(r*r*q,x=r))
 A,B=integ(e2),integ(e4)
 def scale(R):
  a,b=A*R,B/R; rest=a+b; inertia=(2*a+4*b)/3; active=2*b; stress=(b-a)/3
  return dict(R=R,E2=a,E4=b,rest=rest,inertia=inertia,active_mass=active,stress_xx=stress,inertia_ratio=inertia/rest,active_ratio=active/rest)
 rows=[scale(R) for R in [.5,.75,1,1.5,2]]
 mu,w=leggauss(24); mu=mu[None,:]; w=w/2
 # Rest-frame spatial Gram tensor y I +(x-y)n n^T, n=(mu,sqrt(1-mu²),0).
 xx=y[:,None]+(x-y)[:,None]*mu**2
 yy=y[:,None]+(x-y)[:,None]*(1-mu**2)
 zz=y[:,None]+np.zeros_like(mu)
 xy=(x-y)[:,None]*mu*np.sqrt(1-mu**2)
 mx=xx*yy-xy**2+xx*zz; my=yy*zz
 boosts=[]
 for v in [.1,.3,.6,.8,.95]:
  gamma=1/np.sqrt(1-v*v)
  # Lorentz contracted spatial profile: dx'=gamma dx, dt'=-gamma v dx.
  # Hamiltonian density contains positive spatial AND temporal derivative energies.
  lab=gamma**2*(1+v*v)*(xx+mx)+yy+zz+my
  actual=integ(lab@w)/gamma
  predicted=gamma*(A+B+v*v*(B-A)/3)
  rigid=A+B+.5*((2*A+4*B)/3)*v*v
  boosts.append(dict(v=v,integrated=actual,relativistic=gamma*(A+B),stress_corrected=predicted,rigid_quadratic=rigid,relative_error=abs(actual-predicted)/predicted))
 # Static weak gravitational response to a prescribed sinusoidal potential.
 # Active density 2e4; energy density e2+e4.
 radius=float(np.interp(np.pi/2,f[::-1],r[::-1]))
 forms=[]
 for kr in [.05,.1,.25,.5,1,2]:
  k=kr/radius; kernel=np.sinc(k*r/np.pi)
  forms.append(dict(kR=kr,energy=integ((e2+e4)*kernel)/(A+B),active=integ(2*e4*kernel)/(2*B)))
 return dict(outer=outer,eps=eps,E2=A,E4=B,radius=radius,virial_relative=(B-A)/(A+B),scales=rows,boosts=boosts,forms=forms,energy_rms=np.sqrt(integ(r*r*(e2+e4))/(A+B)),active_rms=np.sqrt(integ(r*r*e4)/B))
if __name__=='__main__':
 results=[experiment(40,1e-7,1e-3),experiment(80,1e-8,1e-3)]
 Path(__file__).with_name('circumpunct_collective_inertia_results.json').write_text(json.dumps(results,indent=2))
 for z in results:
  print('SUMMARY', {k:v for k,v in z.items() if k not in ['scales','boosts','forms']})
  print('SCALE',[(q['R'],q['inertia_ratio'],q['active_ratio']) for q in z['scales']]);print('BOOST',z['boosts']);print('FORM',z['forms'])
