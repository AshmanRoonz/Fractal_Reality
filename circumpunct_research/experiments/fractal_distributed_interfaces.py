"""Bounded-degree Cartesian-product networks, grounded Green functions, and orbit test.
Run with Python 3, numpy, scipy. All units dimensionless.
The lattice is a supplied model, not an emergent geometry.
"""
from pathlib import Path
import csv
import numpy as np
from scipy.integrate import quad, solve_ivp
from scipy.special import i0e
from scipy.sparse import diags, eye, kron
from scipy.sparse.linalg import spsolve
OUT=Path(__file__).parent

def center_resistance(d,n):
    # n odd interior sites per factor; Dirichlet at 0 and n+1.
    j=np.arange(1,n+1,2,dtype=float)
    eig=4*np.sin(np.pi*j/(2*(n+1)))**2
    # center eigenvector weight 2/(n+1) for odd j, zero for even j.
    def integrand(t):
        return (2*np.exp(-t*eig).sum()/(n+1))**d
    # total incident conductance normalized to one: edge w=1/(2d).
    # Integrate in log time to resolve both short and long time scales.
    val,err=quad(lambda z: integrand(np.expm1(z))*np.exp(z),0,np.log1p(40/eig[0]),epsabs=1e-11,epsrel=1e-11,limit=250)
    return 2*d*val,2*d*err

def infinite_resistance(d):
    if d<=2: return np.inf
    # free heat kernel at origin is exp(-2t) I_0(2t).
    v,e=quad(lambda t: i0e(2*t)**d,0,np.inf,epsabs=1e-10,epsrel=1e-10,limit=500)
    return 2*d*v

def sparse_check(d,n):
    A=diags([-np.ones(n-1),2*np.ones(n),-np.ones(n-1)],[-1,0,1],format='csr')
    L=A
    for _ in range(d-1): L=kron(L,eye(n),format='csr')+kron(eye(L.shape[0]),A,format='csr')
    src=np.zeros(n**d);src[(n**d-1)//2]=1
    return spsolve(L/(2*d),src)[(n**d-1)//2]

rows=[]
for d in range(1,6):
    inf=infinite_resistance(d)
    for n in [3,7,15,31,63,127]:
        R,err=center_resistance(d,n)
        # face-to-face conductance in open n^d product graph; side walls insulated
        # all nodes on each of the two opposite faces held at fixed potentials
        G=n**(d-1)/(2*d*(n-1))
        rows.append(dict(dimension=d,side_sites=n,vertices=n**d,max_degree=2*d,edge_conductance=1/(2*d),interface_channels=n**(d-1),face_conductance=G,center_resistance=R,return_before_exit=1-1/R,infinite_center_resistance=inf,infinite_return=1-1/inf,quad_error=err))
    print(d,'R3',rows[-6]['center_resistance'],'R127',R,'Rinf',inf,'Pinf',1-1/inf,'G127',G)
with open(OUT/'fractal_distributed_interfaces.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
print('sparse checks',[(d,abs(center_resistance(d,7)[0]-sparse_check(d,7))) for d in range(1,5)])
# radial motion in a unit Gauss-law point-source force, m=k=L=1.
# r=1 is circular equilibrium. Compare two integration tolerances.
# integrate only to r=.25 or r=4 to avoid singularity/irrelevant large radius.
def radial(d,tol):
    def fun(t,y):r,v=y;return [v,r**-3-r**(1-d)]
    def low(t,y):return y[0]-.25
    def high(t,y):return y[0]-4
    low.terminal=True;low.direction=-1;high.terminal=True;high.direction=1
    sol=solve_ivp(fun,(0,20),[1.01,0],rtol=tol,atol=tol*.01,max_step=.05,events=[low,high],dense_output=True)
    tt=np.linspace(0,sol.t[-1],2001);r,v=sol.sol(tt)
    U=np.log(r) if d==2 else -r**(2-d)/(d-2)
    E=.5*v*v+.5/r**2+U
    return dict(dimension=d,tolerance=tol,radial_curvature=4-d,min_radius=r.min(),max_radius=r.max(),final_radius=r[-1],final_time=tt[-1],max_absolute_energy_error=np.max(abs(E-E[0])))
orb=[radial(d,tol) for d in [2,3,4,5,6] for tol in [1e-9,1e-12]]
with open(OUT/'fractal_distributed_orbits.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=orb[0]);w.writeheader();w.writerows(orb)
for r in orb[1::2]:print(r)
