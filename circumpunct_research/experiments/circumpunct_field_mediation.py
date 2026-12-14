import numpy as np
from scipy.special import spherical_jn,spherical_yn
from scipy.linalg import solve
from numpy.polynomial.legendre import leggauss
import json
from pathlib import Path

a,R=.2,1.
# Fluxes integrated against normalized angular harmonics: (-a^2 f'(a), R^2 f'(R)).
def exact(l,k):
    r=np.array([a,R]);
    if k==0:
        V=np.column_stack([r**l,r**(-l-1)])
        dV=np.column_stack([l*r**(l-1),(-l-1)*r**(-l-2)])
    else:
        V=np.column_stack([spherical_jn(l,k*r),spherical_yn(l,k*r)])
        dV=k*np.column_stack([spherical_jn(l,k*r,True),spherical_yn(l,k*r,True)])
    return np.diag([-a*a,R*R])@dV@np.linalg.inv(V)

def fem(l,k,n):
    from scipy.sparse import diags
    from scipy.sparse.linalg import spsolve
    r=np.linspace(a,R,n+1); h=r[1]-r[0]; K=np.zeros((n,2,2))
    xs,ws=leggauss(3)
    for x,w in zip(xs,ws):
        N=np.array([(1-x)/2,(1+x)/2]); D=np.array([-1,1])/h
        rr=r[:-1]+h*(1+x)/2
        K+=w*h/2*(rr[:,None,None]**2*np.outer(D,D)+(l*(l+1)-k*k*rr[:,None,None]**2)*np.outer(N,N))
    diag=np.r_[K[0,0,0],K[:-1,1,1]+K[1:,0,0],K[-1,1,1]]; off=K[:,0,1]
    A=diags([off,diag,off],[-1,0,1],format='csc'); p=[0,n]; q=np.arange(1,n)
    B=A[q,:][:,p].toarray(); return A[p,:][:,p].toarray()-B.T@spsolve(A[q,:][:,q],B)

rows=[]
for k in [0,1,2.5,4]:
    for l in range(5):
        d=exact(l,k); errors=[float(np.max(abs(fem(l,k,n)-d))) for n in [100,200,400]]
        rows.append(dict(k=k,l=l,DtN=d.tolist(),fem_max_errors=errors,reciprocity_error=float(abs(d[0,1]-d[1,0]))))
# Boundary quartic interaction: average over the unit sphere, normalized surface measure.
x,w=leggauss(32); ph=np.arange(64)*2*np.pi/64
nx=np.sqrt(1-x*x)[:,None]*np.cos(ph); ny=np.sqrt(1-x*x)[:,None]*np.sin(ph); nz=np.broadcast_to(x[:,None],nx.shape)
n=np.stack([nx,ny,nz],axis=-1); wt=w[:,None]/(2*len(ph))
def quartic(z): return float(np.sum(wt*abs(n@z)**4))
def analytic(z): return float((2*np.vdot(z,z).real**2+abs(z@z)**2)/15)
rng=np.random.default_rng(42); errs=[]; rot=[]; unitary=[]
for i in range(100):
    z=rng.normal(size=3)+1j*rng.normal(size=3);z/=np.linalg.norm(z)
    Q,_=np.linalg.qr(rng.normal(size=(3,3))); Q[:,0]*=np.linalg.det(Q)
    U,_=np.linalg.qr(rng.normal(size=(3,3))+1j*rng.normal(size=(3,3))); U[:,0]/=np.linalg.det(U)
    errs.append(abs(quartic(z)-analytic(z))); rot.append(abs(quartic(Q@z)-quartic(z)));unitary.append(abs(quartic(U@z)-quartic(z)))
z0=np.array([1,0,0]);z1=np.array([1,1j,0])/np.sqrt(2)
out=dict(a=a,R=R,response=rows,quartic=dict(linear=quartic(z0),circular=quartic(z1),max_formula_error=max(errs),max_rotation_error=max(rot),max_SU3_change=max(unitary),median_SU3_change=float(np.median(unitary))))
p=Path(__file__).with_name('circumpunct_field_mediation_results.json');p.write_text(json.dumps(out,indent=2))
print('k l  cross flux   FEM error(400)')
for d in rows: print(d['k'],d['l'],round(d['DtN'][0][1],8),f"{d['fem_max_errors'][-1]:.3g}")
print('max reciprocity error',max(d['reciprocity_error'] for d in rows));print(out['quartic'])
