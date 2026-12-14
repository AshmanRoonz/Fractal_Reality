import numpy as np
from scipy.integrate import quad
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
OUT=Path(__file__).resolve().parent
# Schwarzschild E=1, M=1. Integrate proper time and azimuth in 3.8<r<4.2.
eps=np.logspace(-4,-10,13)
lam=1/np.sqrt(32)
rows=[]
for e in eps:
    row={'delta_L':float(e)}
    for branch,sgn in [('capture',-1),('escape',1)]:
        L=4+sgn*e
        if sgn<0:
            mid=L*L/4; gap=L*L*(16-L*L)/16
            def integrand(r): return r**1.5/np.sqrt(2*((r-mid)**2+gap))
            f=lambda r: L/r**2*integrand(r)
            t=quad(integrand,3.8,4.2,points=[mid],epsabs=1e-9,epsrel=1e-10)[0]
            ang=quad(f,3.8,4.2,points=[mid],epsabs=1e-9,epsrel=1e-10)[0]
        else:
            mid=L*L/4; half=L*np.sqrt((L-4)*(L+4))/4
            rp=mid+half
            def integrand(y): return 2*(rp+y*y)**1.5/np.sqrt(2*(2*half+y*y))
            f=lambda y: L/(rp+y*y)**2*integrand(y)
            end=np.sqrt(4.2-rp)
            t=2*quad(integrand,0,end,epsabs=1e-9,epsrel=1e-10)[0]
            ang=2*quad(f,0,end,epsabs=1e-9,epsrel=1e-10)[0]
        row[branch+'_proper_time']=float(t); row[branch+'_turns']=float(ang/(2*np.pi))
    # deterministic overdamped double well dx/dt=x-x^3: log transform for numerical quadrature
    row['folding_toy_time']=float(quad(lambda y:1/(1-np.exp(2*y)),np.log(e),np.log(.5),epsabs=1e-10)[0])
    rows.append(row)
x=-np.log(eps); fit={}
for key in ['capture_proper_time','escape_proper_time','capture_turns','escape_turns','folding_toy_time']:
    fit[key]=float(np.polyfit(x[-7:],[r[key] for r in rows][-7:],1)[0])
# exact flat spacetime congruences: X(t)=(I+t B0)X0, B=B0(I+t B0)^-1
# identical initial expansion, different shear/vorticity. Units arbitrary.
Bsets={'isotropic_convergence':-np.eye(3)/3,'shear':np.diag([-.8,-.1,-.1]),'rotation':np.array([[-.5,-1,0],[1,-.5,0],[0,0,0]]),'rotation_with_axial_convergence':np.array([[-.25,-1,0],[1,-.25,0],[0,0,-.5]])}
cong={}; maxres=0
for name,B0 in Bsets.items():
    ev=np.linalg.eigvals(B0); times=[float(-1/v.real) for v in ev if abs(v.imag)<1e-12 and v.real<0]; focus=min(times) if times else None
    ts=np.linspace(0,.9*focus if focus else 6,100)
    residual=[]; volumes=[]
    for t in ts:
        J=np.eye(3)+t*B0; B=B0@np.linalg.inv(J); theta=np.trace(B); S=(B+B.T)/2-theta*np.eye(3)/3; W=(B-B.T)/2
        dtheta=-np.trace(B@B); rhs=-theta**2/3-np.sum(S*S)+np.sum(W*W)
        residual.append(abs(dtheta-rhs)); volumes.append(float(np.linalg.det(J)))
    maxres=max(maxres,max(residual)); cong[name]={'initial_expansion':float(np.trace(B0)),'first_caustic_time':focus,'max_identity_error':max(residual),'time':ts.tolist(),'volume':volumes}
# Schwarzschild radial free-fall congruence in vacuum, exact shear and expansion.
r=np.geomspace(2.01,100,128); theta=-1.5*np.sqrt(2/r**3); shear2=3/r**3; derivative=-4.5/r**3
radial_error=float(np.max(np.abs(derivative+theta**2/3+shear2)))
results={'units':'M=G=c=1 for black hole; independent dimensionless toy time for folding and flat congruence','samples':rows,'fit_last_7':fit,'predicted_time_slope':1/lam,'predicted_turns_slope':.25/(2*np.pi*lam),'predicted_toy_slope':1.,'flat_congruences':cong,'max_raychaudhuri_residual':maxres,'schwarzschild_radial_vacuum_residual':radial_error}
(OUT/'circumpunct_focusing_results.json').write_text(json.dumps(results,indent=2))
fig,ax=plt.subplots(1,3,figsize=(14,4.4),layout='constrained')
for branch in ['capture','escape']: ax[0].plot(x,[r[branch+'_proper_time'] for r in rows],'o-',label=branch)
ax[0].set(xlabel='−ln |L−4|',ylabel='Proper time in 3.8 < r < 4.2',title='Schwarzschild critical dwell');ax[0].legend()
ax[1].plot(x,[r['folding_toy_time'] for r in rows],'o-');ax[1].set(xlabel='−ln |initial displacement|',ylabel='Time to |x| = 0.5',title='Deterministic double-well toy')
for name,c in cong.items():ax[2].plot(c['time'],c['volume'],label=name.replace('_',' '))
ax[2].set(xlabel='Time',ylabel='Relative volume',title='Flat-spacetime congruences');ax[2].set_yscale('log');ax[2].legend(fontsize=7)
fig.savefig(OUT/'circumpunct_focusing_test.png',dpi=160)
print(json.dumps({k:v for k,v in results.items() if k not in ['samples','flat_congruences']},indent=2));print([(k,v['first_caustic_time']) for k,v in cong.items()]);print(rows[0],rows[-1])
