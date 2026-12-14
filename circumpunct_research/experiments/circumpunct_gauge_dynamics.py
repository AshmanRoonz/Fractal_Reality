"""Classical compact U(1) rotor gauge model: incidence, constraints, waves.
Run: python circumpunct_gauge_dynamics.py. Requires numpy, scipy.
All variables dimensionless; lattice spacing is one unless specified.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.linalg import eigh
import json
from pathlib import Path
rng=np.random.default_rng(20261129)

def lattice(n,d):
    coords=list(np.ndindex(*(n,)*d)); N=len(coords); idx={x:i for i,x in enumerate(coords)}
    def shift(i,a):
        x=list(coords[i]); x[a]=(x[a]+1)%n; return idx[tuple(x)]
    dr=[];dc=[];dv=[]; cr=[];cc=[];cv=[]; faces=0
    for i in range(N):
        for a in range(d):
            e=i*d+a; dr.extend([e,e]); dc.extend([i,shift(i,a)]); dv.extend([-1,1])
        for a in range(d):
            for b in range(a+1,d):
                cr.extend([faces]*4); cc.extend([i*d+a,shift(i,a)*d+b,shift(i,b)*d+a,i*d+b]);cv.extend([1,1,-1,-1]); faces+=1
    D=coo_matrix((dv,(dr,dc)),shape=(N*d,N)).tocsr(); C=coo_matrix((cv,(cr,cc)),shape=(faces,N*d)).tocsr()
    return D,C,coords

def energy(D,C,q,A,p,E,J,K,g2):
    return .5*(p@p+g2*(E@E))+J*np.sum(1-np.cos(D@q-A))+K*np.sum(1-np.cos(C@A))

def forces(D,C,q,A,J,K):
    j=J*np.sin(D@q-A); return -D.T@j,j-C.T@(K*np.sin(C@A))

def run(D,C,q,A,p,E,dt,T,J=.7,K=1.2,g2=.8):
    q,A,p,E=[x.copy() for x in (q,A,p,E)]; H0=energy(D,C,q,A,p,E,J,K,g2);G0=p+D.T@E
    h_err=0.;g_err=0.
    for _ in range(round(T/dt)):
        f,h=forces(D,C,q,A,J,K); p+=.5*dt*f; E+=.5*dt*h
        q+=dt*p; A+=dt*g2*E
        f,h=forces(D,C,q,A,J,K);p+=.5*dt*f;E+=.5*dt*h
        h_err=max(h_err,abs(energy(D,C,q,A,p,E,J,K,g2)-H0)/H0)
        g_err=max(g_err,np.max(np.abs(p+D.T@E-G0)))
    return (q,A,p,E),{'relative_energy_error':h_err,'gauss_drift':g_err,'gauss_initial_max':float(np.max(np.abs(G0)))}

out={'random_gauge_tests':[],'dynamics':[],'dispersion':[]}
for n,d in [(5,2),(4,3),(8,3)]:
    D,C,coords=lattice(n,d); N=len(coords); M=D.shape[0]; assert (C@D).nnz==0
    aerr=0.;herr=0.;ferr=0.
    for _ in range(50):
        q=rng.normal(size=N);A=rng.normal(size=M);p=rng.normal(size=N);E=rng.normal(size=M);alpha=rng.uniform(-np.pi,np.pi,size=N)
        q2=q+alpha; A2=A+D@alpha
        aerr=max(aerr,float(np.max(np.abs(D@q-A-(D@q2-A2)))),float(np.max(np.abs(C@A-C@A2))))
        H=energy(D,C,q,A,p,E,.7,1.2,.8); H2=energy(D,C,q2,A2,p,E,.7,1.2,.8);herr=max(herr,abs(H-H2)/H)
        ferr=max(ferr,*[float(np.max(np.abs(x-y))) for x,y in zip(forces(D,C,q,A,.7,1.2),forces(D,C,q2,A2,.7,1.2))])
    out['random_gauge_tests'].append(dict(n=n,d=d,vertices=N,edges=M,faces=C.shape[0],invariant_error=aerr,relative_energy_error=herr,force_error=ferr))
    q=.2*rng.normal(size=N);A=.2*rng.normal(size=M);E=.15*rng.normal(size=M);p=-D.T@E;alpha=rng.uniform(-np.pi,np.pi,size=N)
    res,diag=run(D,C,q,A,p,E,.02,10);res2,diag2=run(D,C,q+alpha,A+D@alpha,p,E,.02,10);_,fine=run(D,C,q,A,p,E,.01,10)
    equiv=max(float(np.max(np.abs(D@res[0]-res[1]-(D@res2[0]-res2[1])))),float(np.max(np.abs(C@res[1]-C@res2[1]))),float(np.max(np.abs(res[2]-res2[2]))),float(np.max(np.abs(res[3]-res2[3]))))
    # Boundary flux identity on a nontrivial subregion
    mask=np.array([x[0]<n//2 for x in coords],dtype=float); flux=float((D@mask)@res[3]); charge=float(mask@res[2]);
    out['dynamics'].append(dict(n=n,d=d,coarse=diag,fine=fine,gauge_equivariance_error=equiv,boundary_charge_plus_flux=charge+flux))
# A nonzero Gauss sector stays nonzero: invariance doesn't select G=0.
D,C,coords=lattice(5,2);q=np.zeros(len(coords));A=np.zeros(D.shape[0]);E=A.copy();p=q.copy();p[0]=1
_,out['nonzero_gauss_sector']=run(D,C,q,A,p,E,.02,4)
# Exact transverse eigenmodes of C^T C on periodic cubic lattices. Fixed physical wavelength 1.
for n in [8,16,32,64,128]:
    k=2*np.pi/n; omega=2*np.sin(k/2); row=dict(n=n,omega_lattice=float(omega),omega_over_k=float(omega/k),relative_dispersion_error=float(1-omega/k))
    if n<=16:
        D,C,coords=lattice(n,3); phase=np.cos(k*np.array(coords)[:,0]); mode_err=[];div_err=[];freq_num=[]
        for a in [1,2]:
            v=np.zeros((len(coords),3));v[:,a]=phase;v=v.ravel();Kmode=C.T@(C@v); mode_err.append(float(np.linalg.norm(Kmode-omega**2*v)/np.linalg.norm(v)));div_err.append(float(np.max(np.abs(D.T@v))));freq_num.append(float(np.sqrt(v@Kmode/(v@v))))
        row.update(mode_residuals=mode_err,divergence_errors=div_err,numerical_frequencies=freq_num)
    out['dispersion'].append(row)
# Exact constraint on closed tetrahedron and telescoping across a tiled square.
# tetrahedron oriented faces and edges
edges=[(i,j) for i in range(4) for j in range(i+1,4)];faces=[(0,1,2),(0,1,3),(0,2,3),(1,2,3)]
D0=np.zeros((6,4));C0=np.zeros((4,6))
for e,(i,j) in enumerate(edges):D0[e,i]=-1;D0[e,j]=1
for f,(i,j,k) in enumerate(faces):
    for e,s in [((j,k),1),((i,k),-1),((i,j),1)]:C0[f,edges.index(e)]=s
B=np.array([-1,1,-1,1]);out['tetrahedron']={'curl_gradient_max':float(np.max(np.abs(C0@D0))),'closed_surface_boundary_max':float(np.max(np.abs(B@C0)))}
D,C,coords=lattice(8,2);errs=[]
for _ in range(100):
    A=rng.normal(size=D.shape[0]);mask=np.array([x[0]<3 and x[1]<3 for x in coords],float);face_flux=mask@(C@A); boundary_flux=(C.T@mask)@A;errs.append(abs(face_flux-boundary_flux))
out['recursive_flux_max_error']=float(max(errs))
path=Path(__file__).with_name('circumpunct_gauge_dynamics_results.json');path.write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
