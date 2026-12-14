import numpy as np, json
import matplotlib.pyplot as plt
from pathlib import Path
out=Path(__file__).resolve().parent
rng=np.random.default_rng(40)
E=[]
for i in range(3):
 a=np.zeros((3,3)); a[i,i]=1; E.append(a)
for i,j in [(0,1),(0,2),(1,2)]:
 a=np.zeros((3,3)); a[i,j]=a[j,i]=1/np.sqrt(2); E.append(a)
E=np.array(E)
vec=lambda h: np.einsum('aij,ij->a',E,h)
tr=np.array([np.trace(a) for a in E])
dirs=np.array([[1,0,0],[0,1,0],[0,0,1],[1,1,0],[1,-1,0],[1,0,1],[1,0,-1],[0,1,1],[0,1,-1]],float)
dirs/=np.linalg.norm(dirs,axis=1)[:,None]
B=np.stack([vec(np.outer(n,n)) for n in dirs],axis=1)
I=np.eye(6)
def matrices(k):
 D=np.stack([a@k for a in E],axis=1)
 C=np.array([[0,-k[2],k[1]],[k[2],0,-k[0]],[-k[1],k[0],0]])
 R=np.stack([vec(C@a@C.T) for a in E],axis=1)
 # Gauge directions are symmetric gradients; orthogonal complement = divergence-free tensors.
 _,_,vt=np.linalg.svd(D,full_matrices=True); Q=vt[3:].T
 _,_,vt=np.linalg.svd(np.vstack([D,tr]),full_matrices=True); T=vt[4:].T
 return D,R,Q,T
checks={'bond_tensor_rank':int(np.linalg.matrix_rank(B)),'directions':128,'max_TT_overlap_of_displacement_strain':0.,'max_gauge_curvature_residual':0.,'max_TT_double_curl_error':0.,'max_compatibility_residual':0.,'mode_counts':{}}
counts={key:set() for key in ['independent_tensor','finite_gradient_penalty','trace_mass_penalty','curvature_squared_quotient','signed_two_derivative_quotient_negative','TT_curvature_squared','TT_two_derivative']}
for _ in range(128):
 n=rng.normal(size=3); n/=np.linalg.norm(n)
 D,R,Q,T=matrices(n)
 G=np.stack([vec(np.outer(n,v)+np.outer(v,n)) for v in np.eye(3)],axis=1)
 checks['max_TT_overlap_of_displacement_strain']=max(checks['max_TT_overlap_of_displacement_strain'],float(np.linalg.norm(T.T@G)))
 checks['max_gauge_curvature_residual']=max(checks['max_gauge_curvature_residual'],float(np.linalg.norm(R@G)))
 checks['max_compatibility_residual']=max(checks['max_compatibility_residual'],float(np.linalg.norm(D@T)))
 checks['max_TT_double_curl_error']=max(checks['max_TT_double_curl_error'],float(np.linalg.norm(T.T@(-R)@T-np.eye(2))))
 # test low momentum gapless counts (leading powers of momentum, not arbitrary threshold)
 counts['independent_tensor'].add(np.linalg.matrix_rank(I))
 counts['finite_gradient_penalty'].add(np.linalg.matrix_rank(I+10*D.T@D+10*np.outer(tr,tr)))
 counts['trace_mass_penalty'].add(6-np.linalg.matrix_rank(np.outer(tr,tr)))
 counts['curvature_squared_quotient'].add(np.linalg.matrix_rank(Q.T@R.T@R@Q))
 counts['signed_two_derivative_quotient_negative'].add(int(np.sum(np.linalg.eigvalsh(-Q.T@R@Q)<-1e-9)))
 counts['TT_curvature_squared'].add(np.linalg.matrix_rank(T.T@R.T@R@T))
 counts['TT_two_derivative'].add(np.linalg.matrix_rank(-T.T@R@T))
checks['mode_counts']={k:sorted(int(x) for x in v) for k,v in counts.items()}
n=np.array([0.,0.,1.]); ks=np.geomspace(1e-3,1,31); spectra={x:[] for x in ['gradient_penalty','trace_mass','curvature_squared','signed_quotient','TT_squared','TT_linear']}
for k in ks:
 D,R,Q,T=matrices(k*n)
 for name,M in [('gradient_penalty',k*k*I+10*D.T@D+10*k*k*np.outer(tr,tr)),('trace_mass',k*k*I+np.outer(tr,tr)),('curvature_squared',Q.T@R.T@R@Q),('signed_quotient',-Q.T@R@Q),('TT_squared',T.T@R.T@R@T),('TT_linear',-T.T@R@T)]:
  spectra[name].append(np.linalg.eigvalsh(M).tolist())
checks['dispersion_exponents']={name:float(np.polyfit(np.log(ks),np.log(np.sqrt(np.array(spectra[name])[:,-1])),1)[0]) for name in ['gradient_penalty','curvature_squared','TT_squared','TT_linear']}
checks['k_samples']=ks.tolist();checks['omega_squared']=spectra
# Local derivative penalty: at any finite strength extra modes remain acoustic, not massive.
checks['penalty_omega_over_k']={str(a):np.sqrt(np.linalg.eigvalsh(I+a*matrices(n)[0].T@matrices(n)[0]+a*np.outer(tr,tr))).tolist() for a in [0,1,10,100,10000]}
(out/'circumpunct_spin2_results.json').write_text(json.dumps(checks,indent=2))
fig,ax=plt.subplots(1,2,figsize=(11,4.4))
for i in range(6): ax[0].loglog(ks,np.sqrt(np.array(spectra['gradient_penalty'])[:,i]),label='6 modes (degeneracies overlap)' if i==0 else None)
ax[0].set(xlabel='Wave number k',ylabel='Frequency ω',title='Finite gradient penalties: all modes gapless'); ax[0].legend();ax[0].grid(alpha=.2)
ax[1].loglog(ks,np.sqrt(np.array(spectra['TT_linear'])[:,-1]),label='TT, signed two-derivative energy')
ax[1].loglog(ks,np.sqrt(np.array(spectra['TT_squared'])[:,-1]),label='TT, positive curvature-squared energy')
ax[1].set(xlabel='Wave number k',ylabel='Frequency ω',title='Two polarizations do not guarantee relativity');ax[1].legend(fontsize=8);ax[1].grid(alpha=.2)
fig.tight_layout();fig.savefig(out/'circumpunct_spin2_test.png',dpi=180)
print(json.dumps({k:v for k,v in checks.items() if k not in ['k_samples','omega_squared']},indent=2))
