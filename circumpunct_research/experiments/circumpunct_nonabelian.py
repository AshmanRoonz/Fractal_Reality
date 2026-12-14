import numpy as np
from scipy.linalg import expm
import json
from pathlib import Path
rng=np.random.default_rng(20261129)
def rand_group(n):
    if n==1: return np.array([[np.exp(1j*rng.uniform(-np.pi,np.pi))]])
    z=rng.normal(size=(n,n))+1j*rng.normal(size=(n,n)); q,r=np.linalg.qr(z); d=np.diag(r); q=q*(d/abs(d)); q[:,0]/=np.linalg.det(q); return q

def adj(a): return a.conj().T

def norm(a): return float(np.linalg.norm(a))
def loop(u,*v):
    out=np.eye(next(iter(u.values())).shape[0],dtype=complex)
    for a,b in zip(v,v[1:]): out=out@u[a,b]
    return out

def sample(n):
    u={}
    for i in range(4):
        for j in range(i+1,4):
            u[i,j]=rand_group(n); u[j,i]=adj(u[i,j])
    g=[rand_group(n) for _ in range(4)]
    ug={(i,j):g[i]@a@adj(g[j]) for (i,j),a in u.items()}
    p=[rng.normal(size=n)+1j*rng.normal(size=n) for _ in range(4)]
    pg=[a@b for a,b in zip(g,p)]
    matter=max(abs(norm(p[i]-u[i,j]@p[j])**2-norm(pg[i]-ug[i,j]@pg[j])**2) for i,j in u)
    w=[loop(u,0,1,2,0),loop(u,0,2,3,0),loop(u,0,3,1,0)]
    wg=[loop(ug,0,1,2,0),loop(ug,0,2,3,0),loop(ug,0,3,1,0)]
    trace=max(abs(np.trace(a)-np.trace(b))/n for a,b in zip(w,wg))
    path=norm(loop(ug,0,1,2,3)-g[0]@loop(u,0,1,2,3)@adj(g[3]))
    bianchi=norm(w[0]@w[1]@w[2]-u[0,1]@loop(u,1,2,3,1)@u[1,0])
    order=norm(w[0]@w[1]-w[1]@w[0]); ordertrace=abs(np.trace(w[0]@w[1]@w[2])-np.trace(w[1]@w[0]@w[2]))/n
    return [matter,trace,path,bianchi,order,ordertrace]

results={}
for n in [1,2,3,4,5]:
    a=np.array([sample(n) for _ in range(200)])
    results['U1' if n==1 else f'SU{n}']={'max_matter_error':float(a[:,0].max()),'max_trace_error':float(a[:,1].max()),'max_path_error':float(a[:,2].max()),'max_bianchi_error':float(a[:,3].max()),'mean_order_difference':float(a[:,4].mean()),'mean_three_loop_trace_order_difference':float(a[:,5].mean())}
# Weak-field commutator: anti-Hermitian Pauli generators in SU(2).
X=1j*np.array([[0,1],[1,0]])/2
Y=1j*np.array([[0,-1j],[1j,0]])/2
br=X@Y-Y@X
weak=[]
for e in [.4,.2,.1,.05,.025,.0125]:
    w=expm(e*X)@expm(e*Y)@expm(-e*X)@expm(-e*Y)
    weak.append({'epsilon':e,'curvature_over_eps2':norm(w-np.eye(2))/e**2,'relative_leading_error':norm(w-np.eye(2)-e**2*br)/(e**2*norm(br))})
results['weak_field']=weak
results['commutator_norm']=norm(br)
# Check dimension of infinitesimal block-preserving SU(p+q) algebra by rank.
blocks=[]
for p,q in [(1,2),(2,2),(2,3),(2,4),(3,3)]:
    n=p+q; basis=[]
    for i in range(n):
        for j in range(i+1,n):
            a=np.zeros((n,n),complex);a[i,j]=1;a[j,i]=-1;basis.append(a)
            a=np.zeros((n,n),complex);a[i,j]=1j;a[j,i]=1j;basis.append(a)
    for i in range(n-1):
        a=np.zeros((n,n),complex);a[i,i]=1j;a[-1,-1]=-1j;basis.append(a)
    projector=np.diag([1]*p+[0]*q)
    A=np.stack([np.r_[(x@projector-projector@x).real.ravel(),(x@projector-projector@x).imag.ravel()] for x in basis],axis=1)
    blocks.append({'p':p,'q':q,'stabilizer_dim':int(len(basis)-np.linalg.matrix_rank(A)),'predicted_dim':p*p+q*q-1})
results['blocks']=blocks
path=Path(__file__).with_name('circumpunct_nonabelian_results.json');path.write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
