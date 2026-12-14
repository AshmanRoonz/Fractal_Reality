import numpy as np, csv
from pathlib import Path
OUT=Path(__file__).parent

def dag(x): return x.swapaxes(-1,-2).conj()
def tr(x): return np.trace(x,axis1=-2,axis2=-1)
def expi(h):
    w,v=np.linalg.eigh(h)
    return (v*np.exp(1j*w)[...,None,:])@dag(v)
def alg(x,n):
    h=(x-dag(x))/(2j)
    if n>1: h=h-tr(h)[...,None,None]*np.eye(n)/n
    return h
class Lattice:
    def __init__(self,L,n):
        self.L=L; self.n=n; self.N=L*L
        s=np.arange(self.N).reshape(L,L)
        x=np.roll(s,-1,axis=0).ravel(); y=np.roll(s,-1,axis=1).ravel(); s=s.ravel()
        self.src=np.repeat(s,2); self.dst=np.column_stack((x,y)).ravel()
        self.p=np.column_stack((2*s,2*x+1,2*y,2*s+1))
        self.id=np.broadcast_to(np.eye(n,dtype=complex),(2*self.N,n,n)).copy()
    def factors(self,U):
        f=U[self.p].copy(); f[:,2:]=dag(f[:,2:]); return f
    def magnetic(self,U):
        a,b,c,d=self.factors(U).transpose(1,0,2,3)
        return self.n-tr(a@b@c@d).real
    def force(self,U):
        a,b,c,d=self.factors(U).transpose(1,0,2,3)
        F=np.zeros_like(U)
        for j,sign,P in [(0,-1,a@b@c@d),(1,-1,b@c@d@a),(2,1,d@a@b@c),(3,1,a@b@c@d)]:
            np.add.at(F,self.p[:,j],sign*alg(P,self.n))
        return F
    def electric(self,E): return .5*tr(E@E).real
    def energy(self,U,E): return self.electric(E).sum()+self.magnetic(U).sum()
    def gauss(self,U,E):
        G=np.zeros((self.N,self.n,self.n),complex)
        np.add.at(G,self.src,E); np.add.at(G,self.dst,-dag(U)@E@U)
        return np.max(np.linalg.norm(G,axis=(-2,-1)))
    def step(self,U,E,dt):
        E=E+.5*dt*self.force(U)
        U=expi(dt*E)@U
        E=E+.5*dt*self.force(U)
        return U,E
    def gauge(self,U,E,G): return G[self.src]@U@dag(G[self.dst]),G[self.src]@E@dag(G[self.src])
    def initial(self,case):
        n=self.n; U=self.id.copy(); E=np.zeros_like(U)
        if n==1: A=B=np.ones((1,1))
        elif n==2:
            A=np.diag([1.,-1.]); B=np.array([[0.,1.],[1.,0.]])
        else:
            A=np.diag([1.,0.,-1.]); B=np.array([[0.,1.,.4],[1.,0.,.7],[.4,.7,0.]])
        A=A/np.linalg.norm(A); B=B/np.linalg.norm(B)
        if case=='localized': U[0]=expi(.8*A)
        else:
            U[::2]=expi(.6*A); U[1::2]=expi(.6*(A if case=='uniform_commuting' else B))
        return U,E
    def far(self,U,E):
        # Site-assigned energy: each plaquette at its lower corner, link at origin.
        es=self.electric(E).reshape(-1,2).sum(1)+self.magnetic(U)
        i,j=np.indices((self.L,self.L)); r=np.minimum(i,self.L-i)+np.minimum(j,self.L-j)
        return es[r.ravel()>2].sum()/max(es.sum(),1e-14)

def run():
    rows=[]; rng=np.random.default_rng(412)
    checks=[]
    for n in (1,2,3):
        l=Lattice(10,n)
        # Independent frame at every site, not a shared global transformation.
        h=rng.normal(size=(l.N,n,n))+1j*rng.normal(size=(l.N,n,n)); h=(h+dag(h))/2
        if n>1:h-=tr(h)[...,None,None]*np.eye(n)/n
        G=expi(h)
        U,E=l.initial('localized')
        for _ in range(20): U,E=l.step(U,E,.025)
        Ug,Eg=l.gauge(U,E,G)
        gu,ge=l.step(Ug,Eg,.025); u,e=l.step(U,E,.025); u,e=l.gauge(u,e,G)
        # Independent directional derivative of the potential verifies force sign.
        T=h[0]; eps=1e-6; up=U.copy(); um=U.copy(); up[0]=expi(eps*T)@U[0]; um[0]=expi(-eps*T)@U[0]
        deriv=(l.magnetic(up).sum()-l.magnetic(um).sum())/(2*eps)
        checks.append((n,abs(l.energy(U,E)-l.energy(Ug,Eg)),np.max(abs(gu-u)),np.max(abs(ge-e)),abs(deriv+tr(T@l.force(U)[0]).real)))
        for case in ('localized','uniform_commuting','uniform_cross'):
            for dt in (.04,.02):
                U,E=l.initial(case); initial=l.energy(U,E); maxerr=0; maxg=0; maxunit=0
                for t in range(round(8/dt)+1):
                    H=l.energy(U,E); maxerr=max(maxerr,abs(H-initial)); maxg=max(maxg,l.gauss(U,E)); maxunit=max(maxunit,np.max(abs(U@dag(U)-np.eye(n))))
                    if t%round(1/dt)==0:
                        rows.append(dict(group='U(1)' if n==1 else f'SU({n})',case=case,dt=dt,time=t*dt,initial_energy=initial,electric=l.electric(E).sum(),magnetic=l.magnetic(U).sum(),far_energy_fraction=l.far(U,E) if initial>1e-10 else 0,max_abs_energy_error=maxerr,max_gauss_error=maxg,max_unitarity_error=maxunit))
                    if t<round(8/dt): U,E=l.step(U,E,dt)
    with open(OUT/'rtm_dynamic_gauge_results.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print('Gauge checks (n, energy invariance, trajectory link and E covariance, force finite difference error):')
    for c in checks: print(c)
    print('Fine resolution results (group,case,time, initial E, electric E, far fraction, max abs drift, Gauss):')
    for r in rows:
        if r['dt']==.02 and r['time'] in (0,2,4,8):print(*(r[k] for k in ('group','case','time','initial_energy','electric','far_energy_fraction','max_abs_energy_error','max_gauss_error')))
    print('Max relative energy drift (nontrivial cases), by step size:')
    for dt in (.04,.02):print(dt,max(r['max_abs_energy_error']/r['initial_energy'] for r in rows if r['dt']==dt and r['initial_energy']>1e-10))
    print('Maximum Gauss and unitary errors:',max(r['max_gauss_error'] for r in rows),max(r['max_unitarity_error'] for r in rows))
    assert max(c[1] for c in checks)<1e-9 and max(c[2] for c in checks)<1e-9 and max(c[3] for c in checks)<1e-9 and max(c[4] for c in checks)<1e-6
    assert max(r['max_gauss_error'] for r in rows)<1e-9
if __name__=='__main__':run()
