import numpy as np
from scipy.integrate import solve_bvp, cumulative_trapezoid, simpson
from scipy.interpolate import PchipInterpolator
from pathlib import Path
import json
# Dimensionless units c=a=b=1, m is mass divided by 4pi, alpha=4pi G.
# N=1-2 alpha m/r, S=exp(l), ds²=-S²N dt²+dr²/N+r²dOmega².
def rhs(alpha):
 def fun(r,y):
  f,v,m,l=y; s=np.sin(f)**2; A=r*r+2*s; B=2*s+s*s/r**2
  N=1-2*alpha*m/r
  mp=A*N*v*v+B
  lp=2*alpha*A*v*v/r
  Np=2*alpha*(m/r**2-mp/r)
  Ap=2*r+2*np.sin(2*f)*v
  vp=(np.sin(2*f)*(N*v*v+1+s/r**2)-(N*Ap+A*Np+A*N*lp)*v)/(A*N)
  return np.array([v,vp,mp,lp])
 return fun

def solve(alpha, outer, tol, prev=None, eps=1e-4):
 r=np.geomspace(eps,outer,700)
 if prev is None:
  f=2*np.arctan(1/r**2); v=-4*r/(1+r**4)
  s=np.sin(f)**2; m=cumulative_trapezoid((r*r+2*s)*v*v+2*s+s*s/r**2,r,initial=0)
  y=np.array([f,v,m,np.zeros_like(r)])
 else: y=prev.sol(r)
 def bc(a,b):
  k=a[1]; return np.array([a[0]-np.pi-eps*k,a[2]-(k*k+k**4)*eps**3,b[1]+2*b[0]/outer,b[3]])
 sol=solve_bvp(rhs(alpha),bc,r,y,tol=tol,max_nodes=30000)
 if not sol.success: raise RuntimeError(sol.message)
 r=np.geomspace(eps,outer,20001); f,v,m,l=sol.sol(r); s=np.sin(f)**2/r**2; N=1-2*alpha*m/r; S=np.exp(l)
 e2=N*v*v+2*s; e4=2*N*v*v*s+s*s; rho=e2+e4
 pr=N*v*v-2*s+2*N*v*v*s-s*s; pt=-N*v*v+s*s
 M=float(m[-1]); radius=float(np.interp(np.pi/2,f[::-1],r[::-1]))
 active=rho+pr+2*pt
 energy_int=float(simpson(r*r*rho,x=r)); komar=float(simpson(S*r*r*active,x=r)); virial=float(simpson(r*r*(pr+2*pt),x=r))
 ma=cumulative_trapezoid(r*r*active,r,initial=0); mr=cumulative_trapezoid(r*r*rho,r,initial=0)
 flat_identity=float(np.max(np.abs(ma-mr-r**3*pr))/M) if alpha==0 else None
 # Komar quasilocal identity using metric derivatives, works in full GR.
 mp,lp=rhs(alpha)(r,sol.sol(r))[2:]; Np=2*alpha*(m/r**2-mp/r)
 if alpha>0:
  km=S*r*r*(Np/2+N*lp)/alpha
  ki=cumulative_trapezoid(S*r*r*active,r,initial=0)
  komar_profile_error=float(np.max(np.abs(km-ki))/M)
 else: komar_profile_error=None
 out=dict(alpha=alpha,outer=outer,tol=tol,nodes=len(sol.x),mass_4pi=M,radius=radius,E2=float(simpson(r*r*e2,x=r)),E4=float(simpson(r*r*e4,x=r)),energy_integral=energy_int,komar_mass_4pi=komar,integrated_pressure_trace=virial,central_lapse=float(S[0]*np.sqrt(N[0])),max_compactness=float(np.max(1-N)),flat_pressure_identity_error=flat_identity,komar_profile_error=komar_profile_error,central_active_over_rho=float(active[0]/rho[0]),profile=[dict(r=float(x),mass_energy=float(np.interp(x,r,m)/M),mass_active_flat=float(np.interp(x,r,ma)/M),radial_pressure=float(np.interp(x,r,pr)),tangential_pressure=float(np.interp(x,r,pt)),lapse=float(np.interp(x,r,S*np.sqrt(N)))) for x in [.1,.25,.5,.75,1,1.5,2,3,5,10]])
 return sol,out
if __name__=='__main__':
 results=[]; prev=None
 for alpha in [0,.002,.005,.01,.02]:
  prev,res=solve(alpha,40,1e-7,prev);results.append(res); print({k:v for k,v in res.items() if k!='profile'},flush=True)
 flat,ref=solve(0,80,1e-8,None,eps=1e-3); results.append(ref);print('refinement', {k:v for k,v in ref.items() if k!='profile'},flush=True)
 for p in results[0]['profile']: print(p)
 Path(__file__).with_name('circumpunct_gravitating_wholes_results.json').write_text(json.dumps(results,indent=2))
