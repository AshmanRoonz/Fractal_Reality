"""Analytical selection diagnostics and coordinate-free oscillator dispersion check.
No network dimensional selection or physical quantization is implemented.
"""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
rng=np.random.default_rng(20261201)
rows=[]
for d in range(1,9):
    a,R=1.,1000.
    integ=quad(lambda r:r**(1-d),a,R,epsabs=1e-11)[0]
    exact=np.log(R/a) if d==2 else (R**(2-d)-a**(2-d))/(2-d)
    rows.append(dict(d=d,exterior_integral=integ,exact=float(exact),finite_infinite_radius=d>2,strict_radial_stability=(2<=d<4),both=(2<d<4),radial_curvature_coefficient=4-d if d>=2 else None,hartree_dilation_curvature_coefficient=(d-2)*(4-d) if d>2 else None))
# Connected random labeled graph (no coordinates); a spanning tree plus random extra edges.
n=48; A=np.zeros((n,n))
for i in range(1,n):
    j=rng.integers(i); A[i,j]=A[j,i]=1
for i in range(n):
    for j in range(i):
        if rng.random()<.08:A[i,j]=A[j,i]=1
L=np.diag(A.sum(axis=1))-A
lam,U=np.linalg.eigh(L); lam=np.maximum(lam,0)
q=rng.normal(size=n); p=rng.normal(size=n); t=.9
checks=[]
for w in [1.,10.,100.]:
    om=np.sqrt(w*w+lam)
    qm=U.T@q; pm=U.T@p
    psi=(np.sqrt(om)*qm+1j*pm/np.sqrt(om))/np.sqrt(2)
    qt=np.cos(om*t)*qm+np.sin(om*t)*pm/om
    pt=-om*np.sin(om*t)*qm+np.cos(om*t)*pm
    actual=(np.sqrt(om)*qt+1j*pt/np.sqrt(om))/np.sqrt(2)
    predicted=np.exp(-1j*om*t)*psi
    residual=lam/(om+w) # numerically stable exact carrier-subtracted frequency
    nr=lam/(2*w)
    err=np.max((nr[1:]-residual[1:])/nr[1:])
    checks.append(dict(carrier=w,max_lambda=float(lam[-1]),max_x=float(lam[-1]/w**2),max_relative_dispersion_error_vs_nr=float(err),oscillator_to_unitary_relative_error=float(np.linalg.norm(actual-predicted)/np.linalg.norm(predicted)),norm_relative_drift=float(abs(np.linalg.norm(actual)-np.linalg.norm(psi))/np.linalg.norm(psi))))
out=dict(scope='conditional continuum dimension test and graph harmonic linear algebra; not emergent spatial geometry or quantum measurement',dimensions=rows,graph=dict(nodes=n,edges=int(A.sum()/2),checks=checks))
Path(__file__).with_name('circumpunct_dimension_bridge_results.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
