import numpy as np
from scipy.special import jn_zeros, jv
from scipy.integrate import simpson

# Scalar wave in a circular cylinder, radius and wave speed set to 1.
# Dirichlet wall. Source is a smooth displaced Gaussian at z=0.
# Each propagating eigenmode is counted with its angular degeneracy.
R=1.; c=1.; sigma=.13
r=np.linspace(0,1,501); theta=np.linspace(0,2*np.pi,512,endpoint=False)
modes=[]
for m in range(35):
    for n,a in enumerate(jn_zeros(m,15),1):
        if a<=32:
            modes.append((m,n,a))

def coefficients(offset):
    source=np.exp(-(r[:,None]**2+offset**2-2*r[:,None]*offset*np.cos(theta))/(2*sigma**2))
    angular=np.fft.rfft(source,axis=1)/len(theta)
    out=[]
    for m,n,a in modes:
        # real cosine coefficient in orthonormal eigenbasis (sine zero by symmetry)
        norm=np.sqrt(np.pi*(1 if m==0 else .5))*abs(jv(m+1,a))
        proj=2*np.pi*simpson(r*jv(m,a*r)*angular[:,m].real,x=r)/norm
        out.append(proj)
    return np.array(out)

for base in [2.8,3.2,4.0]:
    print('base',base)
    for h in range(1,9):
        k=h*base
        active=np.array([a<k for m,n,a in modes]); ms=np.array([m for m,n,a in modes])
        deg=sum(1 if m==0 else 2 for m,n,a in modes if a<k)
        print(h,deg,max(ms[active],default=-1))

ms=np.array([m for m,n,a in modes]); alphas=np.array([a for m,n,a in modes]);
print('offset,h, nonaxisymmetric percent, strongest angular order, highest available order')
for offset in [0,.03,.15,.35]:
    co=coefficients(offset)
    for h in range(1,9):
        active=alphas<3.2*h
        energy=co**2*active
        by=np.bincount(ms,weights=energy)
        non=100*by[1:].sum()/by.sum()
        print(offset,h,round(non,4),np.argmax(by),max(ms[active]))

# A center amplitude can vary with z due to interference of m=0 radial modes.
print('central amplitude min/max over z=0..30 for centered source')
co=coefficients(0)
z=np.linspace(0,30,6001)
for h in range(1,9):
    k=3.2*h; ids=np.where((ms==0)&(alphas<k))[0]
    v=np.array([co[i]/(np.sqrt(np.pi)*abs(jv(1,alphas[i]))) for i in ids])
    a=np.abs(v@np.exp(1j*np.sqrt(k*k-alphas[ids]**2)[:,None]*z))
    print(h,len(ids),round(a.min()/a.max(),4))
print('group speeds for first radial modes, c=1')
for h in [2,4,8]:
 k=3.2*h
 print(h, [(m,round(np.sqrt(1-(a/k)**2),4)) for m,n,a in modes if n==1 and m<=3 and a<k])
print('relative phase winding lengths for angular order 1..3 at h=2,4,8')
for h in [2,4,8]:
 k=3.2*h; a0=jn_zeros(0,1)[0]; k0=np.sqrt(k*k-a0*a0)
 print(h,[(m,round(2*np.pi/(k0-np.sqrt(k*k-a*a)),3)) for m,n,a in modes if n==1 and 1<=m<=3 and a<k])
