import numpy as np, json
from pathlib import Path
from scipy.optimize import root
from scipy.fft import fft,ifft,fftfreq
Q=4*np.sqrt(5); D=4.; domain=96.; T=12.
def stationary(h, shift):
    n=round(32/h); x=(np.arange(n)-n//2-shift)*h
    L=(2*np.eye(n)-np.roll(np.eye(n),1,axis=0)-np.roll(np.eye(n),-1,axis=0))/h**2
    a=np.sqrt(10)/np.cosh(np.sqrt(5)*x);a*=np.sqrt(Q/(h*(a@a)))
    # Enforce reflection symmetry to remove the near-null translation direction.
    mirror=(2*(n//2)+int(2*shift)-np.arange(n))%n
    groups=np.minimum(np.arange(n),mirror); ids,ind=np.unique(groups,return_inverse=True)
    P=np.eye(len(ids))[ind]; weights=P.sum(0); Lr=(P.T@L@P)/weights[:,None]
    def fun(z):
        a,w=z[:-1],z[-1];return np.r_[Lr@a-a**3-w*a,h*np.sum(weights*a*a)-Q]
    def jac(z):
        a,w=z[:-1],z[-1];return np.block([[Lr-np.diag(3*a*a+w),-a[:,None]],[2*h*(weights*a)[None,:],np.zeros((1,1))]])
    for width in [np.sqrt(5),3,4,6,1.5,1]:
        a=1/np.cosh(width*x[ids]);a*=np.sqrt(Q/(h*np.sum(weights*a*a)))
        for omega in [-5.,-8.,-12.,-3.]:
            sol=root(fun,np.r_[a,omega],jac=jac,tol=1e-10);err=np.max(abs(fun(sol.x)))
            if err<1e-8:break
        if err<1e-8:break
    a,w=P@sol.x[:-1],sol.x[-1]
    err=max(err,np.max(abs(L@a-a**3-w*a)));assert err<1e-7,(h,shift,err)
    return a,w,h*(a@L@a-.5*np.sum(a**4)),err

def run(h,mode,sign,dt):
    n=round(domain/h); x=(np.arange(n)-n//2)*h; k=2*np.pi*fftfreq(n,h)
    disp=4*np.sin(k*h/2)**2/h**2 if mode=='lattice' else k*k
    if mode=='lattice':
        a,*_=stationary(h,0); a=np.pad(a,((n-len(a))//2,(n-len(a))//2))
    else:a=np.sqrt(10)/np.cosh(np.sqrt(5)*x)
    m=round(D/2/h); z=(np.roll(a,-m)+sign*np.roll(a,m)).astype(complex);z*=np.sqrt(2*Q/(h*np.sum(abs(z)**2)))
    def energy(z):return h*(np.sum(disp*abs(fft(z))**2)/n-.5*np.sum(abs(z)**4))
    def measure(z,t):
        den=abs(z)**2; half=n//2; im=np.argmax(den[:half]); ip=half+np.argmax(den[half:]);
        def peak(j):
            a,b,c=den[(j-1)%n],den[j],den[(j+1)%n]; off=.5*(a-c)/(a-2*b+c) if abs(a-2*b+c)>1e-14 else 0.;return x[j]+h*np.clip(off,-.5,.5)
        cent=h*np.sum(abs(x)*den)/Q
        return [t,float(peak(ip)-peak(im)),float(cent),float(den.max()),float(h*den[np.abs(x)<.5].sum()/(2*Q))]
    E0=energy(z); phase=np.exp(-1j*dt*disp); rows=[measure(z,0)]; maxE=0.;maxQ=0.; stride=round(.1/dt)
    for i in range(round(T/dt)):
        z*=np.exp(.5j*dt*abs(z)**2);z=ifft(phase*fft(z));z*=np.exp(.5j*dt*abs(z)**2)
        if (i+1)%stride==0:
            rows.append(measure(z,(i+1)*dt));maxE=max(maxE,abs(energy(z)-E0)/max(abs(E0),1));maxQ=max(maxQ,abs(h*np.sum(abs(z)**2)-2*Q)/(2*Q))
    return dict(h=h,mode=mode,sign=sign,dt=dt,initial=rows[0],final=rows[-1],min_peak_distance=min(r[1] for r in rows),max_peak_distance=max(r[1] for r in rows),max_energy_error=maxE,max_norm_error=maxQ,series=rows)

if __name__=='__main__':
    pins=[]; runs=[]
    for h in [1.,.5,.25,.125]:
        a,w,E,r=stationary(h,0);b,v,F,s=stationary(h,.5)
        p=dict(h=h,site_omega=w,bond_omega=v,site_energy=E,bond_energy=F,barrier=F-E,residual=max(r,s));pins.append(p);print(p,flush=True)
        for sign in [1,-1]:
            for dt in [.002,.001]:
                q=run(h,'lattice',sign,dt);runs.append(q);print({k:v for k,v in q.items() if k!='series'},flush=True)
    for h in [.125,.0625]:
        for sign in [1,-1]:
            for dt in [.002,.001]:
                q=run(h,'continuum',sign,dt);runs.append(q);print({k:v for k,v in q.items() if k!='series'},flush=True)
    Path(__file__).with_name('circumpunct_continuum_limit_results.json').write_text(json.dumps(dict(single_norm=Q,pair_norm=2*Q,initial_separation=D,domain=domain,time=T,pinning=pins,runs=runs),indent=2))
