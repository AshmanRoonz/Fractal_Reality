import numpy as np
from scipy.special import jn_zeros, jv
from scipy.integrate import solve_ivp
from numpy.polynomial.legendre import leggauss

# 4 real, cosine, first radial Dirichlet modes on a unit disk.
# Orthogonal projection of u_tt = Laplacian(u) - alpha*u**3.
M=4
k=np.array([jn_zeros(m,1)[0] for m in range(M)])
r,wr=leggauss(64); r=(r+1)/2; wr=wr/2
th=2*np.pi*np.arange(128)/128
weights=(wr*r)[:,None]*np.ones((1,len(th)))*2*np.pi/len(th)
B=np.array([jv(m,k[m]*r[:,None])*np.cos(m*th[None,:]) for m in range(M)])
norm=np.sqrt(np.einsum('mij,ij,mij->m',B,weights,B)); B/=norm[:,None,None]
T=np.einsum('aij,bij,cij,dij,ij->abcd',B,B,B,B,weights,optimize=True)
T[np.abs(T)<1e-12]=0

def run(alpha,seed):
    y0=np.r_[.7,seed,0.,0.,np.zeros(M)]
    def rhs(t,y):
        q,p=y[:M],y[M:]
        return np.r_[p,-k*k*q-alpha*np.einsum('abcd,b,c,d->a',T,q,q,q,optimize=False)]
    t=np.linspace(0,40,4001)
    sol=solve_ivp(rhs,(0,40),y0,t_eval=t,rtol=1e-10,atol=1e-12,method='DOP853')
    q,p=sol.y[:M],sol.y[M:]
    E=.5*(p*p+(k[:,None]*q)**2)
    H=E.sum(axis=0)+alpha/4*np.einsum('abcd,at,bt,ct,dt->t',T,q,q,q,q,optimize=True)
    return q,E,H
if __name__=='__main__':
    results={}
    for a,s in [(0,.12),(3,0),(3,.12),(3,.03),(1,.12),(6,.12)]:
        q,E,H=run(a,s); results[a,s]=q
        print('alpha,seed',a,s,'peak modal q',np.max(abs(q),axis=1),'peak linear energy fractions',np.max(E,axis=1)/H[0],'energy drift',np.max(abs(H/H[0]-1)))
    for a in [3]:
        q=results[a,.12]; q0=results[a,0]; print('center RMS difference q0',np.sqrt(np.mean((q[0]-q0[0])**2)), 'normalized',np.sqrt(np.mean((q[0]-q0[0])**2))/np.sqrt(np.mean(q0[0]**2)))
    print('couplings T0011 T2011 T3111', T[0,0,1,1],T[2,0,1,1],T[3,1,1,1])
