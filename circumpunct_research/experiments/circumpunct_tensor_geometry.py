import numpy as np, json
from pathlib import Path
rng=np.random.default_rng(271)
def basis(d):
    out=[]
    for i in range(d):
        for j in range(i,d):
            a=np.zeros((d,d));a[i,j]=a[j,i]=1 if i==j else 1/np.sqrt(2);out.append(a)
    return np.array(out)
B=basis(3); B4=basis(4); eta=np.diag([-1.,1,1,1]); eye=np.eye(3)
# Nine undirected bond types: three axes and both diagonals in each coordinate plane.
D=[eye[i] for i in range(3)]; w=[1.]*3
for i in range(3):
    for j in range(i+1,3):
        D += [eye[i]+eye[j],eye[i]-eye[j]];w += [.25,.25]
D=np.array(D);w=np.array(w)
def dw(h):
    a=list(-np.diag(h))
    for i in range(3):
        for j in range(i+1,3): a += [-h[i,j]/2,h[i,j]/2]
    return np.array(a)
def lap(k,weights=w): return 4*np.sum(weights*np.sin(D@k/2)**2)
def proj(k,h):
    n=k/np.linalg.norm(k);P=eye-n[:,None]*n[None,:];return P@h@P-P*np.trace(P@h)/2
# continuum response of two matter species: spatial coupling need not equal temporal coupling.
def rank(A): return int(np.linalg.matrix_rank(A,tol=1e-9))
def terms(k,h):
    u=eta@k; kk=k@u; v=h@u;tr=np.sum(eta*h)
    return np.array([kk*h,np.outer(k,v)+np.outer(v,k),np.outer(k,k)*tr,eta*(u@v),eta*kk*tr])
c=np.array([1.,-1,1,1,-1])/2
G=lambda k,h: np.einsum('i,ijk->jk',c,terms(k,h))
res={'seed':271,'graph':{'base_metric':np.einsum('i,ij,ik->jk',w,D,D).tolist()},'dispersion':[],'tt':[],'gauge':[]}
for r in [.4,.2,.1,.05,.025]:
    err=[];mod=[];anis=[]
    for n in rng.normal(size=(64,3)):
        n/=np.linalg.norm(n);k=r*n;h=rng.normal(size=(3,3));h=(h+h.T)*.02
        err.append(abs(lap(k)/(2*r*r)-1))
        mod.append(abs((lap(k,w+dw(h))-lap(k))/r**2+n@h@n))
    res['dispersion'].append({'k':r,'max_relative_base_error':max(err),'max_metric_response_error':max(mod)})
for _ in range(64):
    n=rng.normal(size=3);n/=np.linalg.norm(n);k=.2*n
    P=np.einsum('aij,bij->ab',B,np.array([proj(k,h) for h in B]));
    # positive gradient penalties, plus optional local trace penalty
    V=np.array([h@k for h in B]).T; tr=np.trace(B,axis1=1,axis2=2)
    K=lap(k)*np.eye(6)+2*V.T@V+3*np.outer(tr,tr)*np.dot(k,k)
    ev=np.linalg.eigvalsh(K);e=proj(k,rng.normal(size=(3,3))); # use symmetric tensor below
    h=rng.normal(size=(3,3));h=(h+h.T)/2;tt=proj(k,h)
    res['tt'].append({'rank':rank(P),'idempotence':float(np.linalg.norm(P@P-P)), 'transverse':float(np.linalg.norm(tt@k)), 'trace':float(abs(np.trace(tt))), 'generic_speed_squared':(ev/np.dot(k,k)).tolist(),'generic_min_omega2':float(ev[0]),'projected_wave_residual':float(np.linalg.norm(K@P-lap(k)*P))})
# Test continuum linearized Einstein operator and solve coefficient consistency via SVD.
rows_g=[]; rows_b=[]
for _ in range(64):
    k=rng.normal(size=4);xi=rng.normal(size=4);h=rng.normal(size=(4,4));h=(h+h.T)/2
    gauge=np.outer(k,xi)+np.outer(xi,k)
    rows_g.extend(terms(k,gauge).reshape(5,-1).T)
    rows_b.extend(np.einsum('i,aij->aj',eta@k,terms(k,h)).T)
    for null in [False,True]:
        K=k.copy()
        if null:K[0]=np.linalg.norm(K[1:])
        A=np.einsum('aij,bij->ab',B4,np.array([G(K,h0) for h0 in B4]))
        res['gauge'].append({'null':null,'rank':rank(A),'gauge_residual':float(np.linalg.norm(G(K,np.outer(K,xi)+np.outer(xi,K)))),'bianchi_residual':float(np.linalg.norm((eta@K)@G(K,h)))})
M=np.vstack([rows_g,rows_b]);_,s,vh=np.linalg.svd(M,full_matrices=False);coeff=vh[-1]/vh[-1,0]
res['coefficient_test']={'gauge_only_rank':rank(np.array(rows_g)), 'combined_rank':rank(M),'coefficients':coeff.tolist(),'singular_values':s.tolist()}
# TT polarizations' action on probe dispersion, propagation along z.
hp=np.diag([1.,-1.,0.]);hx=np.array([[0.,1,0],[1,0,0],[0,0,0]])
res['polarization_probe']={}
for label,k in [('x',[.05,0,0]),('y',[0,.05,0]),('diagonal',[.05/np.sqrt(2),.05/np.sqrt(2),0]),('z',[0,0,.05])]:
    k=np.array(k);res['polarization_probe'][label]=[float((lap(k,w+dw(.01*h))-lap(k))/(.01*(k@k))) for h in [hp,hx]]
# finite-difference check of reciprocal matter force from the weighted graph energy on a 6^3 periodic graph.
q=rng.normal(size=(6,6,6));h=rng.normal(size=(6,6,6,3,3));h=(h+np.swapaxes(h,-1,-2))*.005
# homogeneous metric variation; spatially uniform h suffices for exact work identity.
h0=np.mean(h,axis=(0,1,2));edge=np.array([np.sum((q-np.roll(q,tuple(d.astype(int)),axis=(0,1,2)))**2)/2 for d in D]); perturb=B[4];eps=1e-6
E=lambda H: edge@(w+dw(H));pred=edge@dw(perturb);meas=(E(h0+eps*perturb)-E(h0-eps*perturb))/(2*eps)
res['backreaction']={'analytic_derivative':float(pred),'finite_difference':float(meas),'relative_error':float(abs(pred-meas)/abs(pred))}
path=Path(__file__).with_name('circumpunct_tensor_geometry_results.json');path.write_text(json.dumps(res,indent=2));print(json.dumps({'dispersion':res['dispersion'],'tt_example':res['tt'][0], 'ranks':{str(n):sorted({g['rank'] for g in res['gauge'] if g['null']==n}) for n in [False,True]},'max_gauge':max(g['gauge_residual'] for g in res['gauge']),'max_bianchi':max(g['bianchi_residual'] for g in res['gauge']),'coeff':res['coefficient_test'],'probe':res['polarization_probe'],'backreaction':res['backreaction']},indent=2))
