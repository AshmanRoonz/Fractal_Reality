"""Reproducible toy quantum/classical geometry comparison, units hbar=M=omega=1.
Not a theory of gravity. Requires numpy and scipy.
"""
import numpy as np
from scipy.linalg import eigh
from scipy.integrate import solve_ivp
from scipy.special import xlogy

g=0.6
T=np.linspace(0,2*np.pi,401)
sz=np.diag([1.,-1.]); sx=np.array([[0.,1.],[1.,0.]])
plus=np.array([1.,1.])/np.sqrt(2)

def full(n):
    a=np.diag(np.sqrt(np.arange(1,n)),1)
    Q=(a+a.T)/np.sqrt(2)
    Hg=np.diag(np.arange(n)+.5)
    H=np.kron(np.eye(2),Hg)+g*np.kron(sz,Q)
    psi0=np.kron(plus,np.eye(n)[0]); ev,U=eigh(H)
    state=U@(np.exp(-1j*ev[:,None]*T)*(U.T@psi0)[:,None])
    m=state.reshape(2,n,-1)
    rho=np.einsum('int,jnt->tij',m,m.conj())
    coh=2*np.abs(rho[:,0,1]); entropy=-np.sum(xlogy(np.clip(np.linalg.eigvalsh(rho),0,1),np.clip(np.linalg.eigvalsh(rho),0,1)),axis=1)/np.log(2)
    q=np.real(np.einsum('int,nm,imt->t',m.conj(),Q,m)); q2=np.real(np.einsum('int,nm,imt->t',m.conj(),Q@Q,m))
    energy=np.real(np.sum(state.conj()*(H@state),axis=0))
    norm=np.sum(abs(state)**2,axis=0)
    return coh,entropy,q,q2,energy,norm,rho

def hybrid(bloch):
    def rhs(t,z):
        q,p,x,y,zz=z
        return [p,-q-g*zz,-2*g*q*y,2*g*q*x,0.]
    sol=solve_ivp(rhs,(T[0],T[-1]),[0,0,*bloch],t_eval=T,rtol=1e-12,atol=1e-13)
    q,p,x,y,z=sol.y
    return sol.y, .5*(q*q+p*p)+g*q*z

exact=np.exp(-2*g*g*(1-np.cos(T)))
for n in [8,16,32,64]:
    c,s,q,q2,e,norm,rho=full(n)
    print('cutoff',n,'coh_error',np.max(abs(c-exact)),'energy_drift',np.max(abs(e-e[0])),'norm_drift',np.max(abs(norm-1)))
h,eh=hybrid([1.,0.,0.]); print('hybrid max q',np.max(abs(h[0])),'energy_drift',np.max(abs(eh-eh[0])))
for i in [0,50,100,150,200,250,300,350,400]:
    print('sample',T[i]/np.pi,c[i],s[i],q[i],q2[i])
# Two decompositions of the same maximally mixed qubit. Evolve each
# member with its own mean-field trajectory; compare the recombined states.
v=np.array([1.,0.,1.])/np.sqrt(2)
a,ea=hybrid(v); b,eb=hybrid(-v)
xp,_=hybrid([1.,0.,0.]); xm,_=hybrid([-1.,0.,0.])
mean1=(a[2:]+b[2:])/2; mean2=(xp[2:]+xm[2:])/2
D=.5*np.linalg.norm(mean1-mean2,axis=0)
print('ensemble at pi',mean1[:,200],mean2[:,200], 'trace distance',D[200], 'max',np.max(D))
print('ensemble energy drift', max(np.max(abs(ea-ea[0])),np.max(abs(eb-eb[0]))))
# In the fully quantum model linearity gives identical outputs for both decompositions.
from scipy.linalg import expm
n=24; A=np.diag(np.sqrt(np.arange(1,n)),1); Q=(A+A.T)/np.sqrt(2)
H=np.kron(np.eye(2),np.diag(np.arange(n)+.5))+g*np.kron(sz,Q)
U=expm(-1j*H*np.pi); vac=np.eye(n)[0]; rv=np.outer(vac,vac)
P=lambda b:(np.eye(2)+b[0]*sx+b[1]*np.array([[0,-1j],[1j,0]])+b[2]*sz)/2
r1=np.kron((P(v)+P(-v))/2,rv); r2=np.kron((P([1,0,0])+P([-1,0,0]))/2,rv)
print('quantum ensemble difference',np.linalg.norm(U@r1@U.conj().T-U@r2@U.conj().T))
# Two qubits coupled only via a shared oscillator. At one full oscillator
# period the mediator disentangles and the induced ZZ phase is pi/4.
g2=1/np.sqrt(8); n=32
A=np.diag(np.sqrt(np.arange(1,n)),1); Q=(A+A.T)/np.sqrt(2)
S=np.kron(sz,np.eye(2))+np.kron(np.eye(2),sz)
H=np.kron(np.eye(4),np.diag(np.arange(n)+.5))+g2*np.kron(S,Q)
initial=np.kron(np.kron(plus,plus),np.eye(n)[0]); ev,U=eigh(H)
state=U@(np.exp(-2j*np.pi*ev)*(U.T@initial)); m=state.reshape(4,n)
r=m@m.conj().T; ra=np.trace(r.reshape(2,2,2,2),axis1=1,axis2=3)
print('mediator return',np.sum(abs(m[:,0])**2),'two qubit purity',np.trace(r@r).real,'single qubit purity',np.trace(ra@ra).real,'negativity',-np.minimum(np.linalg.eigvalsh(r.reshape(2,2,2,2).transpose(0,3,2,1).reshape(4,4)),0).sum())
