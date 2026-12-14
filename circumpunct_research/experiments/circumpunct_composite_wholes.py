import numpy as np
from scipy.integrate import quad
from scipy.optimize import minimize
from pathlib import Path
import json
def field(x,y,z,R):
    r=np.sqrt(x*x+y*y+z*z); s=np.minimum(r/R,1.)
    f=np.pi*(1-1.5*s+.5*s**3)
    fac=np.divide(np.sin(f),r,out=np.full_like(r,1.5*np.pi/R),where=r>0)
    return np.stack(np.broadcast_arrays(np.cos(f),fac*x,fac*y,fac*z),axis=-1)


def radial(B,n,outer):
    def J(t):
        s=(1-t)/(1+t)
        return B*B*s**(B-1)*(1+s)**2/(1+s**B)**2
    I=quad(lambda t:J(t)**2,-1,1)[0]/2
    angular_degree=quad(J,-1,1)[0]/2
    r=np.linspace(0,outer,n+1);h=outer/n;m=(r[:-1]+r[1:])/2
    def fun(x,parts=False):
        f=np.r_[np.pi,x,0.];u=(f[:-1]+f[1:])/2;v=np.diff(f)/h;s=np.sin(u)**2;ds=np.sin(2*u)
        e2=m*m*v*v+2*B*s;e4=2*B*s*v*v+I*s*s/m**2
        if parts:return 4*np.pi*h*np.array([e2.sum(),e4.sum()])
        du=(2*B*(1+v*v)+2*I*s/m**2)*ds;dv=2*v*(m*m+2*B*s)
        g=np.zeros_like(f);g[:-1]+=h*du/2-dv;g[1:]+=h*du/2+dv
        return h*(e2+e4).sum(),g[1:-1]
    init=2*np.arctan((B**.4/r[1:-1])**2)
    opt=minimize(fun,init,jac=True,method='L-BFGS-B',bounds=[(0,np.pi)]*(n-1),options={'maxiter':15000,'ftol':1e-12,'gtol':1e-8,'maxcor':20})
    e2,e4=fun(opt.x,True);f=np.r_[np.pi,opt.x,0.]
    return dict(B=B,n=n,outer=outer,angular_I=I,E2=float(e2),E4=float(e4),energy=float(e2+e4),degree=float(angular_degree),radius=float(np.interp(np.pi/2,f[::-1],r[::-1])),success=bool(opt.success),iterations=int(opt.nit),virial_error=float(abs(e2-e4)/(e2+e4)))

def product(a,b):
    u,v=a[...,1:],b[...,1:];s,t=a[...,0],b[...,0]
    return np.concatenate([(s*t-np.sum(u*v,axis=-1))[...,None],s[...,None]*v+t[...,None]*u+np.cross(u,v)],axis=-1)

def measure(n,h):
    c=n[1:-1,1:-1,1:-1];a=(n[2:,1:-1,1:-1]-n[:-2,1:-1,1:-1])/(2*h);b=(n[1:-1,2:,1:-1]-n[1:-1,:-2,1:-1])/(2*h);d=(n[1:-1,1:-1,2:]-n[1:-1,1:-1,:-2])/(2*h)
    dot=lambda u,v:np.einsum('...i,...i->...',u,v)
    aa,bb,dd=dot(a,a),dot(b,b),dot(d,d);ab,ad,bd=dot(a,b),dot(a,d),dot(b,d)
    e2=aa+bb+dd;e4=aa*bb+aa*dd+bb*dd-ab*ab-ad*ad-bd*bd
    det=np.zeros_like(aa)
    for i in range(4):
        j,k,l=[q for q in range(4) if q!=i];det+=(-1)**i*c[...,i]*(a[...,j]*(b[...,k]*d[...,l]-b[...,l]*d[...,k])-a[...,k]*(b[...,j]*d[...,l]-b[...,l]*d[...,j])+a[...,l]*(b[...,j]*d[...,k]-b[...,k]*d[...,j]))
    return dict(energy=float((e2+e4).sum()*h**3),E2=float(e2.sum()*h**3),E4=float(e4.sum()*h**3),degree=float(-det.sum()*h**3/(2*np.pi**2)))

def pair(sep,h,R):
    m=int(np.ceil((R+sep/2)/h))+2;q=np.arange(-m,m+1)*h;m2=int(np.ceil(R/h))+2;t=np.arange(-m2,m2+1)*h
    x,y,z=np.meshgrid(q,t,t,indexing='ij',sparse=True)
    a=field(x+sep/2,y,z,R);b=field(x-sep/2,y,z,R)
    ref=measure(a,h)['energy']+measure(b,h)['energy'];res=[]
    for channel,signs in {'same':[1,1,1,1],'parallel':[1,1,-1,-1],'perpendicular':[1,-1,1,-1]}.items():
        v=measure(product(a,b*np.array(signs)),h)
        res.append(dict(separation=sep,channel=channel,h=h,R=R,**v,reference=ref,binding_fraction=(ref-v['energy'])/ref))
    return res

if __name__=='__main__':
    R=np.sqrt(199.88158100194252/31.303268404777764)
    out={'radial':[],'pairs':[]}
    for n,outer in [(300,15),(600,20),(900,25)]:
        for B in [1,2,3,4]:
            if B>2 and n!=600:continue
            result=radial(B,n,outer);out['radial'].append(result);print('radial',result,flush=True)
    for h in [.18,.12]:
        for sep in [1,2,3,4,5.5]:
            out['pairs']+=pair(sep,h,R)
    out['pairs']+=pair(3,.08,R)
    Path(__file__).with_name('circumpunct_composite_wholes_results.json').write_text(json.dumps(out,indent=2))
    for r in out['pairs']:print('pair',r['separation'],r['channel'],r['h'],round(r['energy'],4),round(r['binding_fraction'],6),round(r['degree'],5))
