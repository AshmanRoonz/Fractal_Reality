import numpy as np
from scipy.linalg import eigh
import json
from pathlib import Path
# Each color whole is 3 x anti-3, with singlet and octet.
# Two wholes have weak doublets; phase charge q = -1,0,1.
# All symmetries are global, not dynamical gauge fields.
I=np.eye(3); I9=np.eye(9); I81=np.eye(81)
T=[]
for i in range(3):
 for j in range(i+1,3):
  a=np.zeros((3,3),complex); a[i,j]=a[j,i]=.5; T.append(a)
  a=np.zeros((3,3),complex); a[i,j]=-.5j; a[j,i]=.5j; T.append(a)
T += [np.diag([1,-1,0])/2, np.diag([1,1,-2])/(2*np.sqrt(3))]
s=np.eye(3).reshape(-1)/np.sqrt(3); ss=np.kron(s,s)
P=I9-np.outer(s,s); C=np.kron(P,I9)+np.kron(I9,P)
V=np.zeros((81,81),complex); generators=[]
for t in T:
 a=np.kron(t,I); b=a-np.kron(I,t.conj())
 V+=np.kron(a,a)
 generators.append(np.kron(b,I9)+np.kron(I9,b))
Cas=sum(g@g for g in generators)
print('symmetry commutator',max(np.linalg.norm(V@g-g@V) for g in generators))
variance=np.vdot(ss,V@V@ss).real
print('variance',variance)
def run(dc,j,eps=.8,lam=1.,dq=.05):
 sectors=[]; levels=[]
 for w,mult in [(-.75,1),(.25,3)]:
  H=dc*C+eps*(1+lam*w)*V
  ev,vec=eigh(H)
  # simultaneous Casimir resolution within energy-degenerate eigenspaces
  start=0
  while start<len(ev):
   end=start+1
   while end<len(ev) and abs(ev[end]-ev[start])<1e-8: end+=1
   sub=vec[:,start:end]; cs,rot=eigh(sub.conj().T@Cas@sub); vec[:,start:end]=sub@rot
   start=end
  cs=np.real(np.einsum('ij,ij->j',vec.conj(),Cas@vec))
  sectors.append(dict(w=w,color_ground=float(ev[0]),fidelity=float(abs(np.vdot(ss,vec[:,0]))**2),color_ground_casimir=float(cs[0]),perturbation=float(-eps**2*(1+lam*w)**2*variance/(2*dc))))
  for q in [-1,0,1]:
   for e,cas in zip(ev,cs): levels.append((float(e+j*w+dq*q*q),float(cas),w,q,mult))
 ground=min(l[0] for l in levels)
 cuts=[]
 for cut in [.15,1.,7.,20.]:
  sel=[l for l in levels if l[0]-ground<=cut+1e-9]
  cuts.append(dict(cut=cut,states=sum(l[4] for l in sel),color_nontrivial=sum(l[4] for l in sel if l[1]>1e-7),weak_nontrivial=sum(l[4] for l in sel if l[2]>0),phase_charged=sum(l[4] for l in sel if l[3]!=0)))
 return dict(dc=dc,j=j,eps=eps,dq=dq,sectors=sectors,effective_j=j+sectors[1]['color_ground']-sectors[0]['color_ground'],cuts=cuts)
res={'variance':float(variance),'commutator_error':float(max(np.linalg.norm(V@g-g@V) for g in generators)),'base':run(5,.6),'reverse':run(.6,5),'coupling_scan':[run(5,.6,e) for e in [0,.1,.2,.4,.8,1.6]]}
path=Path(__file__).with_name('circumpunct_symmetry_hierarchy_results.json'); path.write_text(json.dumps(res,indent=2)); print(json.dumps({k:v for k,v in res.items() if k!='coupling_scan'},indent=2)); print('scan',[(r['eps'],r['effective_j']) for r in res['coupling_scan']])
