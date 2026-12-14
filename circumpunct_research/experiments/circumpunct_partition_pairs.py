import numpy as np, json
from pathlib import Path
from scipy.optimize import root, brentq
from scipy.linalg import eigvals
from circumpunct_one_field_action import H, integrate
N=96; w=-5.; J=1.; g=1.
L=2*np.eye(N)-np.roll(np.eye(N),1,axis=0)-np.roll(np.eye(N),-1,axis=0)
def solve(sites, signs, omega=w):
 a=np.zeros(N); a[sites]=np.sqrt(-omega)*np.array(signs)
 for j in np.linspace(0,1,21):
  sol=root(lambda a:j*L@a-a**3-omega*a,a,jac=lambda a:j*L-np.diag(3*a*a+omega),tol=1e-11); a=sol.x
  assert np.max(abs(j*L@a-a**3-omega*a))<1e-8
 return a

def single_norm(n):
 om=brentq(lambda o:np.sum(solve([N//2],[1],o)**2)-n,-20,-2,xtol=1e-11)
 a=solve([N//2],[1],om);return H(a,1)

def spectrum(a):
 A=L-np.diag(a*a+w);B=L-np.diag(3*a*a+w);Z=np.zeros_like(A)
 return eigvals(np.block([[Z,A],[-B,Z]]))
rows=[]; profiles={}
for d in [1,2,3,4,6,10]:
 for sign in [1,-1]:
  sites=[N//2-d//2,N//2-d//2+d];a=solve(sites,[1,sign]);ev=spectrum(a);norm=a@a; E=H(a,1); de=E-2*single_norm(norm/2)
  small=sorted([abs(z) for z in ev if abs(z)>1e-5]);r=dict(d=d,sign=sign,norm=float(norm),energy=E,delta_energy=de,max_growth=float(ev.real.max()),relative_mode=float(small[0]),residual=float(max(abs(L@a-a**3-w*a))),sites=sites)
  rows.append(r);profiles[(d,sign)]=a
  print(r,flush=True)
runs=[]
for d in [1,2,4,6]:
 for sign in [1,-1]:
  a=profiles[d,sign]; i=N//2-d//2; j=i+d
  for dt in [.01,.005]:
   rng=np.random.default_rng(151); z=a+.001*(rng.normal(size=N)+1j*rng.normal(size=N)); _,ts,ds,ee,nn=integrate(z,1,dt,100,sample=.25)
   p=ds[:,[i,j]]/ds.sum(axis=1)[:,None]
   r=dict(d=d,sign=sign,dt=dt,min_each=float(p.min()),min_sum=float(p.sum(1).min()),final_each=p[-1].tolist(),energy_error=ee,norm_error=nn,imbalance_max=float(np.max(abs(p[:,0]-p[:,1]))),series=np.c_[ts[:,0],p].tolist());runs.append(r);print({k:v for k,v in r.items() if k!='series'},flush=True)
single=solve([N//2],[1]); n=single@single; phase=[]
for d in [2,4,6]:
 a=np.roll(single,-(d//2));b=np.roll(a,d)
 for theta in np.linspace(0,np.pi,13):
  z=a+np.exp(1j*theta)*b;z*=np.sqrt(2*n/np.sum(abs(z)**2));phase.append(dict(d=d,theta=float(theta),delta_energy=H(z,1)-2*H(single,1)))
res=dict(N=N,omega=w,J=J,g=g,stationary=rows,dynamics=runs,phase_scan=phase)
Path(__file__).with_name('circumpunct_partition_pairs_results.json').write_text(json.dumps(res,indent=2))
