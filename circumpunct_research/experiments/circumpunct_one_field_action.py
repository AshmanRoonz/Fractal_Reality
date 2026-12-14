import numpy as np, json
from pathlib import Path
from scipy.linalg import eigh
from scipy.optimize import root

def tree_test(depth):
    n=2**depth-1; L=np.zeros((n,n))
    for i in range(1,n):
        j=(i-1)//2; L[i,i]+=1;L[j,j]+=1;L[i,j]-=1;L[j,i]-=1
    g=.4; I=np.eye(n); K=np.block([[L+g*I,-g*I],[-g*I,g*I]])
    lam,V=eigh(K); w=np.sqrt(np.maximum(lam,0)); w[lam<1e-12]=0
    rng=np.random.default_rng(depth); q0=rng.normal(size=2*n); p0=rng.normal(size=2*n); a=V.T@q0;b=V.T@p0
    def flow(t,a,b):
        c=np.cos(w*t); s=np.sin(w*t); sw=t*np.sinc(w*t/np.pi)
        return c*a+sw*b,-w*s*a+c*b
    H0=.5*(p0@p0+q0@K@q0); P0=p0.sum(); errors=[];mom=[]
    for t in np.linspace(0,40,101):
        q,p=flow(t,a,b);q=V@q;p=V@p
        errors.append(abs(.5*(p@p+q@K@q)-H0)/H0);mom.append(abs(p.sum()-P0))
    a1,b1=flow(40,a,b);a2,b2=flow(-40,a1,b1)
    return dict(nodes=n,energy_error=max(errors),momentum_error=max(mom),reverse_error=float(np.linalg.norm(np.r_[a2-a,b2-b])/np.linalg.norm(np.r_[a,b])))

def H(z,g):return float(np.sum(abs(np.roll(z,-1)-z)**2-g/2*abs(z)**4))
def measure(z):
    d=abs(z)**2;return float(d.mean()**2/(d*d).mean()),float(d.max()/d.mean())
def integrate(z,g,dt,T,sample=.5):
    n=len(z); eps=4*np.sin(np.pi*np.fft.fftfreq(n))**2; phase=np.exp(-1j*dt*eps); z=z.copy(); E0=H(z,g);N0=np.sum(abs(z)**2); out=[];dens=[]; ee=nn=0.
    every=round(sample/abs(dt)); steps=round(T/abs(dt))
    for i in range(steps+1):
        if i%every==0 or i==steps:
            p,m=measure(z);out.append([i*abs(dt),p,m]);dens.append(abs(z)**2);ee=max(ee,abs(H(z,g)-E0)/max(1,abs(E0)));nn=max(nn,abs(np.sum(abs(z)**2)-N0)/N0)
        if i==steps:break
        z*=np.exp(.5j*dt*g*abs(z)**2);z=np.fft.ifft(phase*np.fft.fft(z));z*=np.exp(.5j*dt*g*abs(z)**2)
    return z,np.array(out),np.array(dens),ee,nn

def run(n,g,seed,dt):
    rng=np.random.default_rng(seed); z=1+.01*(rng.normal(size=n)+1j*rng.normal(size=n));z*=np.sqrt(n/np.sum(abs(z)**2))
    f,out,d,ee,nn=integrate(z,g,dt,100); late=out[:,0]>=50
    # Persistent localized occupancy, not a tracked object or a stability theorem.
    occ=(d[late]>3).mean(0)
    return dict(n=n,g=g,seed=seed,dt=dt,late_participation=float(out[late,1].mean()),late_peak=float(out[late,2].mean()),sites_above_three_over_half_late=int(np.sum(occ>.5)),max_occupancy=float(occ.max()),energy_error=ee,norm_error=nn,series=out.tolist())

def breather(n=128,omega=-5.):
    def lap(a):return 2*a-np.roll(a,1)-np.roll(a,-1)
    init=np.zeros(n);init[0]=np.sqrt(2-omega)
    sol=root(lambda a:lap(a)-a**3-omega*a,init,tol=1e-11);a=sol.x
    L=2*np.eye(n)-np.roll(np.eye(n),1,axis=0)-np.roll(np.eye(n),-1,axis=0)
    A=L-omega*np.eye(n)-np.diag(a*a);B=L-omega*np.eye(n)-np.diag(3*a*a)
    eig=np.linalg.eigvals(np.block([[np.zeros_like(A),A],[-B,np.zeros_like(A)]]))
    rng=np.random.default_rng(900);z=a.astype(complex)+.001*(rng.normal(size=n)+1j*rng.normal(size=n));f,out,d,ee,nn=integrate(z,1,.01,100)
    return dict(root_success=bool(sol.success),residual=float(np.max(abs(lap(a)-a**3-omega*a))),omega=omega,central_norm_fraction=float(a[0]**2/(a@a)),max_real_linear_eigenvalue=float(eig.real.max()),minimum_center_fraction=float(np.min(d[:,0]/d.sum(1))),energy_error=ee,norm_error=nn,profile=a[:10].tolist())

def flux_test():
    rng=np.random.default_rng(12); z=rng.normal(size=64)+1j*rng.normal(size=64); g=1
    dz=-1j*(2*z-np.roll(z,1)-np.roll(z,-1)-g*abs(z)**2*z);dr=2*np.real(np.conj(z)*dz);j=2*np.imag(np.conj(z)*np.roll(z,-1)); errs=[]
    for size in [1,2,4,8,16,32,64]:
        for i in range(0,64,size):errs.append(abs(dr[i:i+size].sum()-(j[(i-1)%64]-j[(i+size-1)%64])))
    return max(errs)
if __name__=='__main__':
    result={'tree':[tree_test(d) for d in (3,5,7)],'rings':[run(n,g,s,dt) for n in (128,256) for g in (1,-1) for s in (1,2,3) for dt in (.02,.01)],'breather':breather(),'nested_flux_max_error':flux_test()}
    Path(__file__).with_name('circumpunct_one_field_action_results.json').write_text(json.dumps(result,indent=2))
    print('TREE',result['tree']);print('BREATHER',result['breather']);print('FLUX',result['nested_flux_max_error'])
    for g in (1,-1):
        r=[x for x in result['rings'] if x['g']==g];print(g,[(x['n'],x['dt'],round(x['late_participation'],4),round(x['late_peak'],3),x['sites_above_three_over_half_late'],round(x['energy_error'],5)) for x in r]);print('means',np.mean([x['late_participation'] for x in r]),np.mean([x['late_peak'] for x in r]),'errors',max(x['energy_error'] for x in r),max(x['norm_error'] for x in r))
