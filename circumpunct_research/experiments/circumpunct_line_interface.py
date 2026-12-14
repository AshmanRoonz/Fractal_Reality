import numpy as np
from scipy.integrate import quad
import json
from pathlib import Path
from itertools import combinations

# Smooth compactly supported degree-one map R^3 -> S^3, radius R.
# f(r)=pi*(1-1.5*r/R+0.5*(r/R)^3) for r<R, zero outside.
def field(x,y,z,R):
    r=np.sqrt(x*x+y*y+z*z); s=np.minimum(r/R,1.)
    f=np.pi*(1-1.5*s+.5*s**3)
    fac=np.divide(np.sin(f),r,out=np.full_like(r,1.5*np.pi/R),where=r>0)
    return np.stack(np.broadcast_arrays(np.cos(f),fac*x,fac*y,fac*z),axis=-1)

def exact(R):
    def integrands(s):
        f=np.pi*(1-1.5*s+.5*s**3); fp=1.5*np.pi*(s*s-1); v=np.sin(f)**2
        return s*s*fp*fp+2*v, 2*fp*fp*v+v*v/s**2, fp*fp*v*v/s**2
    return [4*np.pi*quad(lambda s: integrands(s)[i],0,1,epsabs=1e-11)[0]*R**(1-2*i) for i in range(3)]

def discrete(R,h):
    m=int(np.ceil(R/h))+2
    g=np.arange(-m,m+1)*h
    x,y,z=np.meshgrid(g,g,g,indexing='ij',sparse=True)
    n=field(x,y,z,R)
    c=n[1:-1,1:-1,1:-1]
    a=(n[2:,1:-1,1:-1]-n[:-2,1:-1,1:-1])/(2*h)
    b=(n[1:-1,2:,1:-1]-n[1:-1,:-2,1:-1])/(2*h)
    d=(n[1:-1,1:-1,2:]-n[1:-1,1:-1,:-2])/(2*h)
    dot=lambda u,v: np.einsum('...i,...i->...',u,v)
    aa,bb,dd=dot(a,a),dot(b,b),dot(d,d)
    ab,ad,bd=dot(a,b),dot(a,d),dot(b,d)
    e2=aa+bb+dd
    e4=aa*bb-ab**2+aa*dd-ad**2+bb*dd-bd**2
    e6=aa*bb*dd+2*ab*ad*bd-aa*bd**2-bb*ad**2-dd*ab**2
    # Oriented determinant of columns n, partial_x n, partial_y n, partial_z n.
    det=np.zeros_like(aa)
    for i in range(4):
        j,k,l=[q for q in range(4) if q!=i]
        det+=(-1)**i*c[...,i]*(a[...,j]*(b[...,k]*d[...,l]-b[...,l]*d[...,k])-a[...,k]*(b[...,j]*d[...,l]-b[...,l]*d[...,j])+a[...,l]*(b[...,j]*d[...,k]-b[...,k]*d[...,j]))
    return dict(R=R,h=h,E2=float(e2.sum()*h**3),E4=float(e4.sum()*h**3),E6=float(e6.sum()*h**3),degree=float(-det.sum()*h**3/(2*np.pi**2)),bound_slack=float(np.min(e2+e4-6*np.abs(det))))

def main():
    conv=[discrete(1.,1/n) for n in [8,16,24,32,48]]
    scales=[discrete(R,1/32) for R in [.75,1.,1.5]]
    rng=np.random.default_rng(2026)
    J=rng.normal(size=(10000,4,3)); G=J.transpose(0,2,1)@J
    eig=np.linalg.eigvalsh(G); e1=eig.sum(axis=1); e2=eig[:,0]*eig[:,1]+eig[:,0]*eig[:,2]+eig[:,1]*eig[:,2]; e3=eig.prod(axis=1)
    # Independent ambient orthogonal rotations preserve Gram invariants.
    Q,_=np.linalg.qr(rng.normal(size=(10000,4,4))); J2=Q@J
    err=np.max(np.abs(J2.transpose(0,2,1)@J2-G))
    # Area is squared norm of antisymmetric minors; check 2x2 minors independently.
    minors=sum((J[:,i,a]*J[:,j,b]-J[:,j,a]*J[:,i,b])**2 for i,j in combinations(range(4),2) for a,b in combinations(range(3),2))
    out=dict(exact_R1=exact(1),convergence=conv,scaling=scales,exact_scaling=[dict(R=R,energies=exact(R)) for R in [.75,1.,1.5]],random_tests=dict(n=len(J),gram_rotation_max_error=float(err),area_minor_max_error=float(np.max(np.abs(minors-e2))),min_AMGM_slack=float(np.min(e1+e2-6*np.sqrt(e3)))),R_star=float(np.sqrt(exact(1)[1]/exact(1)[0])))
    p=Path(__file__).with_name('circumpunct_line_interface_results.json'); p.write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
if __name__=='__main__': main()
