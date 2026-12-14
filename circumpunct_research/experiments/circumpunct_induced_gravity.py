"""Spectral test of proper-time induced gravitational terms; known continuum spectra.
Run: python circumpunct_induced_gravity.py
Units hbar=1, curvature convention positive on spheres. No fitted bare curvature action.
"""
import numpy as np, json
from numpy.polynomial.legendre import leggauss
GX,GW=leggauss(96)
from pathlib import Path

def heat(t,geom,xi=0.,n=1600):
    l=np.arange(n+1,dtype=float)
    if geom=='S4':
        r2=3.; R=4.; V=8*np.pi**2*r2**2/3
        tr=np.sum((l+1)*(l+2)*(2*l+3)/6*np.exp(-t*l*(l+3)/r2))
    elif geom=='S2xS2':
        R=4.; V=16*np.pi**2
        tr=np.sum((2*l+1)*np.exp(-t*l*(l+1)))**2
    elif geom=='T4':
        R=0.; side=2*np.pi; V=side**4
        tr=(1+2*np.sum(np.exp(-t*l[1:]**2)))**4
    return (4*np.pi*t)**2*tr/V*np.exp(-xi*R*t)

def a2(geom,xi):
    if geom=='T4': return 0.
    R=4.; ric2=4.; riem2=8/3 if geom=='S4' else 8.
    return (5*R**2-2*ric2+2*riem2)/360-xi*R**2/6+xi**2*R**2/2

def shell(geom,xi,lo,hi,n=1600):
    # remove flat density before integrating: avoids cancellation of quartic term
    # normalized curvature action density = -32pi^2 deltaGamma / V
    mid=(np.log(lo)+np.log(hi))/2; half=np.log(hi/lo)/2
    t=np.exp(mid+half*GX)
    return float(half*np.dot(GW,[(heat(s,geom,xi,n)-heat(s,'T4',0,n))/s**2 for s in t]))

out={'parameters':{'S4_radius':float(np.sqrt(3)), 'S2xS2_radii':[1,1], 'T4_side':float(2*np.pi),'mass':0,'hbar':1,'mode_cutoffs':[400,800,1600], 'log_quadrature_nodes':96},'coefficients':[], 'shells':[], 'additivity':[]}
for geom in ['S4','S2xS2','T4']:
    R=0 if geom=='T4' else 4
    for xi in [0,1/6,1/3]:
        t=np.geomspace(.00025,.004,20)
        z=np.array([heat(s,geom,xi) for s in t]); zz=np.array([heat(s,geom,xi,400) for s in t])
        # constant term fixed by normalization; use dimensionless t scale for numerical conditioning
        coef=np.linalg.lstsq(np.column_stack([t,t**2,t**3]),z-1,rcond=None)[0]
        out['coefficients'].append(dict(geometry=geom,xi=xi,predicted_linear=(1/6-xi)*R,measured_linear=coef[0],predicted_quadratic=a2(geom,xi),measured_quadratic=coef[1],max_coarse_cutoff_difference=float(np.max(abs(z-zz))), max_refined_cutoff_difference=float(np.max(abs(z-np.array([heat(s,geom,xi,800) for s in t])))),max_fit_residual=float(np.max(abs(z-1-np.column_stack([t,t**2,t**3])@coef)))))
for geom in ['S4','S2xS2']:
    for xi in [0,1/6,1/3]:
        for cutoff in [10,20,40,80]:
            lo=1/cutoff**2; hi=4*lo
            measured=shell(geom,xi,lo,hi); predicted=(1/6-xi)*4*(1/lo-1/hi); quadratic=a2(geom,xi)*np.log(hi/lo)
            out['shells'].append(dict(geometry=geom,xi=xi,cutoff=cutoff,measured=measured,predicted_linear=predicted,predicted_quadratic=quadratic,linear_coefficient_estimate=measured/(4*(1/lo-1/hi)),residual_after_quadratic=measured-predicted-quadratic,coarse_cutoff_difference=abs(measured-shell(geom,xi,lo,hi,400)), cutoff_difference=abs(measured-shell(geom,xi,lo,hi,800))))
        a,b,c=1/80**2,1/40**2,1/20**2
        whole=shell(geom,xi,a,c); parts=shell(geom,xi,a,b)+shell(geom,xi,b,c)
        out['additivity'].append(dict(geometry=geom,xi=xi,whole=whole,parts=parts,error=abs(whole-parts)))
Path(__file__).with_name('circumpunct_induced_gravity_results.json').write_text(json.dumps(out,indent=2))
for row in out['coefficients']: print(row)
for row in out['shells']:
    if row['geometry']=='S4':print(row['xi'],row['cutoff'],row['linear_coefficient_estimate'],row['residual_after_quadratic'],row['cutoff_difference'])
print('additivity',max(r['error'] for r in out['additivity']))
