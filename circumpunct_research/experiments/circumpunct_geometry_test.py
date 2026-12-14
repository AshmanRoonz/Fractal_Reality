import numpy as np, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
out=Path(__file__).resolve().parent
rng=np.random.default_rng(28)
# Unoriented nearest and face-diagonal offsets, counted once per edge.
d=np.array([[1,0,0],[0,1,0],[0,0,1],[1,1,0],[1,-1,0],[1,0,1],[1,0,-1],[0,1,1],[0,1,-1]],float)
w=np.array([1.2,.8,1.5,.34,.12,.18,.27,.31,.09])
A=np.einsum('i,ij,ik->jk',w,d,d)
# measured exact lattice eigenvalues, fit symmetric continuum quadratic form
k=rng.normal(size=(120,3)); k/=np.linalg.norm(k,axis=1)[:,None]; k*=rng.uniform(.2,1.8,(120,1))
X=np.column_stack([k[:,0]**2,k[:,1]**2,k[:,2]**2,2*k[:,0]*k[:,1],2*k[:,0]*k[:,2],2*k[:,1]*k[:,2]])
def matrix(v):
    x,y,z,xy,xz,yz=v; return np.array([[x,xy,xz],[xy,y,yz],[xz,yz,z]])
rows=[]
for N in [8,16,32,64,128]:
    a=2*np.pi/N
    omega2=4/a**2*(np.sin(a*k@d.T/2)**2)@w
    Ah=matrix(np.linalg.lstsq(X,omega2,rcond=None)[0]); err=np.linalg.norm(Ah-A)/np.linalg.norm(A)
    rows.append(dict(N=N,error=float(err),inferred=Ah.tolist()))
# Exact metric identity in 3+1 dimensions
s=np.sqrt(np.linalg.det(A)); g=s*np.block([[np.array([[-1.]]),np.zeros((1,3))],[np.zeros((3,1)),np.linalg.inv(A)]])
metric_error=np.max(np.abs(np.sqrt(-np.linalg.det(g))*np.linalg.inv(g)-np.block([[np.array([[-1.]]),np.zeros((1,3))],[np.zeros((3,1)),A]])))
# Tensor kinetic/gradient action has six equally propagating components.
# Orthonormal basis wrt Frobenius norm. k along z for display; test 32 random directions.
basis=[]
for i,j in [(0,0),(1,1),(2,2),(0,1),(0,2),(1,2)]:
    h=np.zeros((3,3)); h[i,j]=1 if i==j else 1/np.sqrt(2); h[j,i]=h[i,j]; basis.append(h)
basis=np.array(basis)
def tidal(h,n):
    # normalized R_0i0j * 2/k^2 for null waves, around A=I
    tr=np.trace(h); dg00=-tr/2; dgij=tr/2*np.eye(3)-h
    return dgij+dg00*np.outer(n,n)
def tt(h,n):
    P=np.eye(3)-np.outer(n,n); return P@h@P-P*np.trace(P@h)/2
ranks=[]
for n in np.vstack(([0,0,1],rng.normal(size=(32,3)))):
    n=n/np.linalg.norm(n)
    T=np.array([[np.sum(b*tidal(h,n)) for h in basis] for b in basis]); P=np.array([[np.sum(b*tt(h,n)) for h in basis] for b in basis]); ranks.append([int(np.linalg.matrix_rank(T,tol=1e-10)),int(np.linalg.matrix_rank(P,tol=1e-10))])
# discrete time evolution of six-component Fourier mode; each component unconstrained
N=64; a=2*np.pi/N; omega=2/a*np.sin(a/2); dt=.025; steps=1000
M=np.eye(6); prev=M.copy(); cur=M*(1-.5*dt**2*omega**2); hist=[M.copy(),cur.copy()]
for t in range(1,steps):
    nxt=2*cur-prev-dt**2*omega**2*cur; prev,cur=cur,nxt; hist.append(cur.copy())
hist=np.array(hist); response_rank=int(np.linalg.matrix_rank(hist[100],tol=1e-10))
# tidal norms for named orthonormal modes
n=np.array([0.,0.,1.]); plus=np.diag([1,-1,0])/np.sqrt(2); breathing=np.diag([1,1,0])/np.sqrt(2); named=[plus,basis[3],basis[4],basis[5],breathing,basis[2]]
labels=['Plus','Cross','Vector x','Vector y','Transverse trace','Longitudinal']
tidal_norm=[float(np.linalg.norm(tidal(h,n))) for h in named]; tt_norm=[float(np.linalg.norm(tt(h,n))) for h in named]
result=dict(A=A.tolist(),eigenvalues=np.linalg.eigvalsh(A).tolist(),metric=g.tolist(),metric_identity_error=float(metric_error),dispersion=rows,error_order=float(-np.polyfit(np.log([r['N'] for r in rows]),np.log([r['error'] for r in rows]),1)[0]),tensor_response_rank=response_rank,tidal_ranks=ranks,labels=labels,tidal_norm=tidal_norm,tt_norm=tt_norm,homogeneous_matter_source=0,notes='Prescribed 3D directions, classical probe action, tensor wave action assumed; TT projection diagnostic only. Homogeneous scalar oscillation does not source spatial gradient coupling.')
(out/'circumpunct_geometry_results.json').write_text(json.dumps(result,indent=2))
fig,ax=plt.subplots(1,2,figsize=(10,4.2)); ax[0].loglog([r['N'] for r in rows],[100*r['error'] for r in rows],'o-',label='Tensor fit error'); ax[0].set(xlabel='Inverse spacing (N)',ylabel='Relative error (%)',title='Recovering the effective geometry'); ax[0].grid(True,alpha=.3); ax[0].legend(); pos=np.arange(6); ax[1].bar(pos-.18,tidal_norm,.36,label='Unconstrained tensor'); ax[1].bar(pos+.18,tt_norm,.36,label='TT-projected comparison'); ax[1].set_xticks(pos,labels,rotation=35,ha='right'); ax[1].set(ylabel='Normalized response norm',title='Extra tidal polarizations'); ax[1].legend(fontsize=8); fig.tight_layout(); fig.savefig(out/'circumpunct_geometry_test.png',dpi=180)
print(json.dumps(result,indent=2))
