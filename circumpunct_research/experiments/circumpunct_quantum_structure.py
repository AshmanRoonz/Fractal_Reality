import itertools as it
import numpy as np
from scipy.linalg import eigh, expm

def complex_at_depth(depth):
    tetra=[(0,1,2,3)]; n=4
    for _ in range(depth):
        new=[]
        for t in tetra:
            new.extend(tuple(sorted(f+(n,))) for f in it.combinations(t,3)); n+=1
        tetra=new
    cells=[sorted(set(f for t in tetra for f in it.combinations(t,k+1))) for k in range(4)]
    sizes=list(map(len,cells)); offsets=np.r_[0,np.cumsum(sizes)]
    d=np.zeros((offsets[-1],offsets[-1]))
    for k in range(3):
        idx={t:i for i,t in enumerate(cells[k])}
        for i,t in enumerate(cells[k+1]):
            for j in range(k+2):
                d[offsets[k+1]+i,offsets[k]+idx[t[:j]+t[j+1:]]]=(-1)**j
    return d,sizes

def run_geometry():
    rng=np.random.default_rng(42)
    for depth in range(4):
        d,sizes=complex_at_depth(depth); J=d-d.T; L=d@d.T+d.T@d
        vals,U=eigh(L); live=vals>1e-9; Q=U[:,live]; f=np.sqrt(vals[live]); P=Q@Q.T
        Om=(Q*f)@Q.T; inv=(Q/f)@Q.T; I=-J@inv
        # use real time evolution in the live subspace; compare with cosine/sine form
        z=P@rng.normal(size=len(J)); z/=np.linalg.norm(z)
        t=.73; z1=expm(t*J)@z
        z2=(Q*np.cos(t*f))@(Q.T@z)-I@((Q*np.sin(t*f))@(Q.T@z))
        maxabs=lambda x:np.max(np.abs(x))
        print('depth',depth,'cells',sizes,'zero',sum(~live),'complex_modes',sum(live)//2,'d2',maxabs(d@d),'I2',maxabs(I@I+P),'J+Iomega',maxabs(J+I@Om),'evolution_error',maxabs(z1-z2),'norm_error',abs(np.linalg.norm(z1)-1))

def run_interference():
    H=np.array([[1,1],[1,-1]])/np.sqrt(2); psi=np.array([1,0],complex)
    def realify(A): return np.block([[A.real,-A.imag],[A.imag,A.real]])
    errors=[]
    for phi in np.linspace(0,2*np.pi,257):
        U=H@np.diag([1,np.exp(1j*phi)])@H
        z=realify(U)@np.r_[psi.real,psi.imag]; p=z[:2]**2+z[2:]**2
        errors.append(np.max(np.abs(p-[np.cos(phi/2)**2,np.sin(phi/2)**2])))
    print('interference max error',max(errors))
    for n in [2,3,4,8,16]:
        print('refinement',n,[(a,1/(1+n**(1-a/2))) for a in [1,2,4]])

def run_bell():
    X=np.array([[0,1],[1,0]]); Z=np.diag([1,-1]); B0=(Z+X)/np.sqrt(2); B1=(Z-X)/np.sqrt(2)
    O=np.kron(Z,B0+B1)+np.kron(X,B0-B1)
    bell=np.array([1,0,0,1])/np.sqrt(2); rho=np.outer(bell,bell); mix=np.diag([.5,0,0,.5]); plus=np.array([1,1])/np.sqrt(2); product=np.kron(plus,plus)
    print('CHSH Bell, mixture, product:',bell@O@bell,np.trace(mix@O),product@O@product)
    print('local marginals:',np.trace(rho.reshape(2,2,2,2),axis1=1,axis2=3))
    I=np.array([[0,-1],[1,0]])
    T=np.kron(I,I); P=(np.eye(4)-T)/2
    print('two local phase planes, real tensor dimension',len(T),'shared-i sector rank',np.linalg.matrix_rank(P),'projection error',np.max(np.abs(P@P-P)))
if __name__=='__main__':
    run_geometry(); run_interference(); run_bell()
