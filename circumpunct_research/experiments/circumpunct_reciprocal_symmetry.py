import numpy as np, json
from pathlib import Path
from scipy.special import roots_legendre
rng=np.random.default_rng(20261129)
# orthonormal real harmonic components, represented by Cartesian moments
x,w=roots_legendre(12); phi=np.arange(24)*2*np.pi/24
xx,pp=np.meshgrid(x,phi,indexing='ij'); nn=np.stack([np.sqrt(1-xx**2)*np.cos(pp),np.sqrt(1-xx**2)*np.sin(pp),xx],axis=-1).reshape(-1,3); ww=np.repeat(w/2/24,24)
# l1 basis sqrt(3)n; l2 basis via orthonormal traceless symmetric matrices
E=[]
E.append(np.diag([1,-1,0])/np.sqrt(2)); E.append(np.diag([1,1,-2])/np.sqrt(6))
for i,j in [(0,1),(0,2),(1,2)]:
 a=np.zeros((3,3)); a[i,j]=a[j,i]=1/np.sqrt(2); E.append(a)
Y=np.column_stack([np.ones(len(nn)),np.sqrt(3)*nn,np.sqrt(15/2)*np.einsum('ni,kij,nj->nk',nn,np.array(E),nn)])

def moments(q,z):
 s=np.vdot(z,z).real; v=2*np.real(q.conjugate()*z); Q=np.real(np.outer(z,z.conj()))-s*np.eye(3)/3
 return np.array([(abs(q)**2+s/3)**2,np.dot(v,v)/3,2*np.sum(Q*Q)/15])
def coeffs(sigma): return np.array([1,1-1/(1+2*sigma),1-1/(1+6*sigma)])
def energy(q,z,c): return .5*np.dot(moments(q,z),c)
# direct minimization of discretized boundary response for 100 random states
err_m=err_e=err_stat=0.
for _ in range(100):
 q=rng.normal()+1j*rng.normal(); z=rng.normal(size=3)+1j*rng.normal(size=3); q,z=q/np.sqrt(abs(q)**2+np.vdot(z,z).real),z/np.sqrt(abs(q)**2+np.vdot(z,z).real)
 rho=abs(q+nn@z)**2; r=Y.T@(ww*rho)
 m=np.array([r[0]**2,np.sum(r[1:4]**2),np.sum(r[4:]**2)]); err_m=max(err_m,np.max(abs(m-moments(q,z))))
 for sigma in [0,.01,.1,1,10]:
  K=np.repeat([1+2*sigma,1+6*sigma],[3,5]); B=Y[:,1:]; A=np.diag(K); b=np.linalg.solve(A,B.T@(ww*rho)); field=.5*np.dot(ww,rho*rho); total=field+.5*b@A@b-b@(B.T@(ww*rho)); err_e=max(err_e,abs(total-energy(q,z,coeffs(sigma)))); err_stat=max(err_stat,np.max(abs(A@b-B.T@(ww*rho))))
# Lie algebra u(1) + u(3) generators: q derivative i q plus z derivative i H z
Hs=[]
for i in range(3):
 h=np.zeros((3,3),complex); h[i,i]=1; Hs.append(h)
for i,j in [(0,1),(0,2),(1,2)]:
 h=np.zeros((3,3),complex); h[i,j]=h[j,i]=1/np.sqrt(2); Hs.append(h)
 h=np.zeros((3,3),complex); h[i,j]=1j/np.sqrt(2); h[j,i]=-1j/np.sqrt(2); Hs.append(h)
rows=[]
for _ in range(150):
 a=rng.normal(size=4)+1j*rng.normal(size=4); a/=np.linalg.norm(a); q,z=a[0],a[1:]; rho=abs(q+nn@z)**2; r=Y.T@(ww*rho)
 derivatives=[]
 for dq,dz in [(1j*q,np.zeros(3))]+[(0,1j*h@z) for h in Hs]:
  drho=2*np.real(np.conj(q+nn@z)*(dq+nn@dz)); dr=Y.T@(ww*drho); derivatives.append([r[0]*dr[0],r[1:4]@dr[1:4],r[4:]@dr[4:]])
 rows.append(np.array(derivatives).T)
rows=np.array(rows); ranks={}
for name,c in [('monopole',[1,0,0]),('dipole',[1,1,0]),('quadrupole',[1,0,1]),('local',[1,1,1]),('feedback_sigma_0.1',coeffs(.1))]:
 sv=np.linalg.svd(np.einsum('nkg,k->ng',rows,c),compute_uv=False); ranks[name]={'singular_values':sv.tolist(),'lie_dimension':int(10-np.sum(sv>1e-10))}
# q=0, linear vs circular splitting; q nonzero, relative phase splitting
samples=[]
for sigma in [0,.001,.01,.1,1,10,100]:
 c=coeffs(sigma); el=energy(0,np.array([1,0,0]),c); ec=energy(0,np.array([1,1j,0])/np.sqrt(2),c)
 a=energy(1/np.sqrt(2),np.array([1,0,0])/np.sqrt(2),c); b=energy(1/np.sqrt(2),1j*np.array([1,0,0])/np.sqrt(2),c)
 samples.append(dict(sigma=sigma,k1=c[1],k2=c[2],linear=el,circular=ec,polarization_split=el-ec,relative_phase_split=a-b))
# random SU3 and real rotation invariance, common phase
changes={k:[] for k in ['su3','rotation','common_phase']}
for _ in range(200):
 a=rng.normal(size=4)+1j*rng.normal(size=4); a/=np.linalg.norm(a); q,z=a[0],a[1:]; U,_=np.linalg.qr(rng.normal(size=(3,3))+1j*rng.normal(size=(3,3))); U[:,0]/=np.linalg.det(U); R,_=np.linalg.qr(rng.normal(size=(3,3))); R[:,0]*=np.linalg.det(R); p=np.exp(1j*rng.uniform(0,2*np.pi)); c=coeffs(.1); e=energy(q,z,c)
 for name,qq,zz in [('su3',q,U@z),('rotation',q,R@z),('common_phase',p*q,p*z)]: changes[name].append(abs(energy(qq,zz,c)-e))
res={'quadrature_orthogonality_error':float(np.max(abs(Y.T@(ww[:,None]*Y)-np.eye(9)))),'moment_error':err_m,'effective_energy_error':err_e,'stationarity_error':err_stat,'lie_symmetry':ranks,'samples':samples,'max_transformation_changes_sigma_0.1':{k:max(v) for k,v in changes.items()}}
path=Path(__file__).with_name('circumpunct_reciprocal_symmetry_results.json'); path.write_text(json.dumps(res,indent=2)); print(json.dumps(res,indent=2))
