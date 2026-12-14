import numpy as np
from scipy.signal import find_peaks
from pathlib import Path
import json
centers=np.array([1.,10.,100.]); eps=.12; width=.22

def profile(r, scales=centers):
    t=np.log(np.asarray(r)[...,None]/scales)
    g=np.exp(-.5*(t/width)**2)
    p=1+eps*g.sum(axis=-1)
    pt=eps*(-t/width**2*g).sum(axis=-1)
    ptt=eps*((t**2/width**4-1/width**2)*g).sum(axis=-1)
    return p,pt,ptt

# ds²=dr²+f(r)²dtheta², f=r*p. K*r²=-(p_t+p_tt)/p.
results={'parameters':{'scales':centers.tolist(),'amplitude':eps,'log_width':width},'convergence':[]}
for n in (301,1201,4801):
    t=np.linspace(np.log(.1),np.log(1000),n); r=np.exp(t); h=t[1]-t[0]
    p,pt,ptt=profile(r); f=r*p; circ=2*np.pi*f
    obs=circ/(2*np.pi*r)
    dp=(obs[2:]-obs[:-2])/(2*h); ddp=(obs[2:]-2*obs[1:-1]+obs[:-2])/h**2
    rec=-(dp+ddp)/obs[1:-1]; truth=-(pt+ptt)/p
    peaks,_=find_peaks(obs,prominence=.03)
    results['convergence'].append({'n':n,'recovered_scales':r[peaks].tolist(),'max_dimensionless_curvature_error':float(np.max(abs(rec-truth[1:-1]))),'relative_l2_error':float(np.linalg.norm(rec-truth[1:-1])/np.linalg.norm(truth[1:-1]))})
# uniform scaling check
p,pt,ptt=profile(r); scale=7.3
p2,pt2,ptt2=profile(scale*r,scale*centers)
k=-(pt+ptt)/p/r**2; k2=-(pt2+ptt2)/p2/(scale*r)**2
results['rescaling']={'factor':scale,'ratio_max_error':float(np.max(abs(p2-p))),'dimensionless_curvature_max_error':float(np.max(abs((scale*r)**2*k2-r*r*k)))}
# Non-axisymmetric smooth metric with same circumference as flat plane
# f=r*(1+eps*g*cos(3theta)), so K=-f_rr/f may be nonzero.
angles=np.arange(720)*2*np.pi/720
p3,dt,dtt=profile(np.array([1.]),np.array([1.]))
g=p3[0]-1; a=np.cos(3*angles)
f=1+g*a; K=-(dt[0]+dtt[0])*a/f
results['angular_counterexample']={'radius':1,'Pi_over_pi':float(f.mean()),'K_min':float(K.min()),'K_max':float(K.max())}
results['samples']=[{'radius':float(x),'Pi_over_pi':float(profile(x)[0]),'dimensionless_curvature':float(-(profile(x)[1]+profile(x)[2])/profile(x)[0])} for x in [.1,.5,1,2,5,10,20,50,100,200,1000]]
# controls: uniform scaling of a flat metric cannot reveal any scales; one bump only reveals one.
results['controls']={'flat_peak_count':int(len(find_peaks(np.ones_like(r),prominence=.03)[0])),'single_peak_count':int(len(find_peaks(profile(r,np.array([10.]))[0],prominence=.03)[0]))}
Path(__file__).with_name('circumpunct_pi_scale_results.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))
