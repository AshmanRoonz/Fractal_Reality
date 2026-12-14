import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,itertools as it,json
from scipy.linalg import eigh
from pathlib import Path
# Spin-1/2 exchange, same normalization as adaptive model.
s=[np.array([[0,1],[1,0]],complex)/2,np.array([[0,-1j],[1j,0]])/2,np.diag([.5,-.5])]
def spin(n,i,a):
 x=np.ones((1,1))
 for k in range(n):x=np.kron(x,s[a] if k==i else np.eye(2))
 return x
S=np.array([[spin(4,i,a) for a in range(3)] for i in range(4)])
H=sum(S[i,a]@S[j,a] for i,j in it.combinations(range(4),2) for a in range(3))
e,u=eigh(H);U=u[:,:2];E0=e[0];P=np.kron(U,U);HH=np.kron(H,np.eye(16))+np.kron(np.eye(16),H)
blocks={};
for name,links in [('single',[(0,0)]),('two',[(0,0),(1,1)]),('four',[(i,i) for i in range(4)]),('uniform',list(it.product(range(4),repeat=2)))]:
 V=sum(np.kron(S[i,a],S[j,a]) for i,j in links for a in range(3));VP=V@P;first=P.conj().T@VP;second=-VP.conj().T@VP/2;pred=eigh(second,eigvals_only=True);rows=[]
 for eps in [.01,.03,.1]:
  ee=eigh(HH+eps*V,eigvals_only=True)[:4]-2*E0;rows.append({'epsilon':eps,'exact_shifts':ee.tolist(),'second_order_shifts':(eps**2*pred).tolist(),'max_error':float(max(abs(ee-eps**2*pred)))})
 blocks[name]={'first_order_norm':float(np.linalg.norm(first)), 'second_order_eigenvalues':pred.tolist(),'second_order_spread':float(np.ptp(pred)),'rows':rows}
 print(name,blocks[name],flush=True)
# Projected intra-block exchanges fail to commute -> actual accessible encoded transformations.
A=U.conj().T@(sum(S[0,a]@S[1,a] for a in range(3)))@U;B=U.conj().T@(sum(S[1,a]@S[2,a] for a in range(3)))@U
out={'block_ground_energy':float(E0),'block_gap':float(e[2]-e[0]),'block_singlet_dimension':2,'projected_exchange_commutator_norm':float(np.linalg.norm(A@B-B@A)),'links':blocks}
Path(__file__).with_name('circumpunct_recursive_multiplicity_results.json').write_text(json.dumps(out,indent=2));print('block',out['block_gap'],'comm',out['projected_exchange_commutator_norm'])
