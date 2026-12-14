import numpy as np
import csv
from pathlib import Path
from scipy.linalg import eigh
out=Path(__file__).parent

def laplacian(b,L,alpha):
    n=b**L; W=np.zeros((n,n))
    for j in range(1,L+1):
        m=b**(j-1); k=b**(-alpha*(j-1)); w=k/((b-1)*m)
        for s in range(0,n,b*m):
            for p in range(b):
                for q in range(p+1,b):
                    W[s+p*m:s+(p+1)*m,s+q*m:s+(q+1)*m]=w
                    W[s+q*m:s+(q+1)*m,s+p*m:s+(p+1)*m]=w
    return np.diag(W.sum(axis=1))-W

def spectrum(b,L,alpha):
    k=float(b)**(-alpha*np.arange(L)); vals=[0.]
    for j in range(L):
        vals.extend([b/(b-1)*k[j]+sum(k[j+1:])]*((b-1)*b**(L-j-1)))
    return np.sort(vals)
rows=[]
for b,L in [(2,8),(3,5)]:
    n=b**L; P=np.kron(np.eye(n//b),np.ones((1,b))/np.sqrt(b))
    for a in [.5,2/3,1,2]:
        K=laplacian(b,L,a); e=eigh(K,eigvals_only=True); expected=spectrum(b,L,a)
        coarse=P@K@P.T; target=b**(-a)*laplacian(b,L-1,a)
        err=np.max(np.abs(coarse-target)); leak=np.linalg.norm(P@K-coarse@P)
        # exact infinite-depth level eigenvalues and integrated density at those levels
        j=np.arange(1,17); lam=(b/(b-1)+b**(-a)/(1-b**(-a)))*float(b)**(-a*(j-1)); F=float(b)**(-(j-1))
        ds=2*np.polyfit(np.log(lam),np.log(F),1)[0]
        rows.append([b,L,n,a,ds,max(abs(e-expected)),err,leak])
with open(out/'fractal_recursive_spectrum.csv','w') as f:
    w=csv.writer(f); w.writerow(['branching','depth','nodes','alpha','spectral_dimension_infinite_formula_fit','max_eigenvalue_error','max_coarse_matrix_error','coarse_hidden_coupling_norm']); w.writerows(rows)
# Perturb the symmetry: add a spring on only one pair of constituent nodes across sibling groups.
b=2;L=6;a=2/3;n=b**L;P=np.kron(np.eye(n//b),np.ones((1,b))/np.sqrt(b))
K=laplacian(b,L,a); x=np.zeros(n); x[0]=1/np.sqrt(2);x[1]=-1/np.sqrt(2)
e=np.zeros(n);e[0]=1;e[2]=-1
t=np.linspace(0,100,5001); results=[]
for delta in [0,.01,.05,.1,.25,.5,1.]:
    D=K+delta*np.outer(e,e); ev,V=eigh(D); om=np.sqrt(np.maximum(ev,0)); z=V.T@x
    Q=(P@V)@(z[:,None]*np.cos(om[:,None]*t)); Qdot=(P@V)@(-om[:,None]*z[:,None]*np.sin(om[:,None]*t)); H0=.5*x@D@x
    # coordinate norm is not energy; also report kinetic energy in visible coordinates.
    results.append([delta,np.linalg.norm(P@D@(np.eye(n)-P.T@P)),np.max(np.sum(Q*Q,axis=0)),np.max(.5*np.sum(Qdot*Qdot,axis=0))/H0])
with open(out/'fractal_recursive_visibility.csv','w') as f:
    w=csv.writer(f);w.writerow(['extra_spring','visible_hidden_coupling_norm','peak_visible_displacement_norm_squared','peak_visible_kinetic_fraction_initial_total_energy']);w.writerows(results)
for r in rows: print(r)
print('visibility',*results,sep='\n')
