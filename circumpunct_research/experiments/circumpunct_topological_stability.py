import numpy as np
from scipy.optimize import minimize
from scipy.integrate import quad
from scipy.special import comb
import json
from pathlib import Path

# Dimension-independent dilation test. All coefficients positive.
def scale_test(d, terms):
    exponents=np.array([d-k for k in terms],float)
    if not (exponents.min()<0<exponents.max()):
        return {'finite_strict_minimum':False,'exponents':exponents.tolist()}
    f=lambda x: np.sum(exponents*np.exp(exponents*x))
    from scipy.optimize import brentq
    x=brentq(f,-20,20)
    return {'finite_strict_minimum':True,'exponents':exponents.tolist(),'R':float(np.exp(x)),'energy':float(np.exp(exponents*x).sum()),'log_scale_second_derivative':float(np.sum(exponents**2*np.exp(exponents*x)))}

# Radial degree-one ansatz for a map compactified R^d -> S^d.
# E2 and E4 use elementary symmetric polynomials of squared singular values.
# Omit area of unit S^(d-1), common factor. Potential 1-cos(f) for d=2 control.
def optimize_radial(d, n, outer, potential=0.):
    r=np.linspace(0,outer,n+1); h=outer/n; m=(r[1:]+r[:-1])/2
    w2=m**(d-1); w4=w2
    c=d-1; c2=float(comb(c,2))
    def func(x, parts=False):
        f=np.r_[np.pi,x,0.]; u=(f[:-1]+f[1:])/2; v=np.diff(f)/h
        s=np.sin(u); s2=s*s/m**2; ds=np.sin(2*u)/m**2
        e2=w2*(v*v+c*s2); e4=w4*(c*v*v*s2+c2*s2*s2); e0=w2*potential*(1-np.cos(u))
        if parts:return [float(h*np.sum(z)) for z in (e2,e4,e0)]
        du=w2*c*ds+w4*(c*v*v+2*c2*s2)*ds+w2*potential*s
        dv=2*v*(w2+w4*c*s2)
        grad=np.zeros_like(f);grad[:-1]+=h*du/2-dv;grad[1:]+=h*du/2+dv
        return float(h*np.sum(e2+e4+e0)),grad[1:-1]
    init=2*np.arctan(1/np.maximum(r[1:-1],1e-12)**2)
    opt=minimize(func,init,jac=True,method='L-BFGS-B',bounds=[(0,np.pi)]*(n-1),options={'maxiter':25000,'ftol':1e-13,'gtol':1e-8,'maxcor':20})
    f=np.r_[np.pi,opt.x,0.]; es=func(opt.x,True)
    charge=sum(quad(lambda z: np.sin(z)**(d-1),f[i+1],f[i],epsabs=1e-12)[0] for i in range(n))/quad(lambda z: np.sin(z)**(d-1),0,np.pi)[0]
    virial=(d-2)*es[0]+(d-4)*es[1]+d*es[2]
    radius=float(np.interp(np.pi/2,f[::-1],r[::-1]))
    return {'dimension':d,'n':n,'outer':outer,'potential':potential,'success':bool(opt.success),'iterations':int(opt.nit),'E2':es[0],'E4':es[1],'E0':es[2],'energy':sum(es),'radius':radius,'degree':float(charge),'relative_virial_residual':float(abs(virial)/sum(es)),'gradient_max':float(np.max(np.abs(func(opt.x)[1]))),'profile':[[float(a),float(b)] for a,b in zip(r[::max(1,n//100)],f[::max(1,n//100)])]}

if __name__=='__main__':
    res={'scaling':{str(d):{name:scale_test(d,terms) for name,terms in [('E2_E4',[2,4]),('E0_E2_E4',[0,2,4]),('E2_E6',[2,6])]} for d in range(1,8)},'radial':[]}
    for d,n,outer,pot in [(3,400,20,0),(3,800,20,0),(3,1200,30,0),(2,400,20,1),(2,800,20,1)]:
        result=optimize_radial(d,n,outer,pot);res['radial'].append(result);print({k:v for k,v in result.items() if k!='profile'},flush=True)
    p=Path(__file__).with_name('circumpunct_topological_stability_results.json');p.write_text(json.dumps(res,indent=2))
