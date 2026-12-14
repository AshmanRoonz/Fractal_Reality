import numpy as np,json
from itertools import combinations
from scipy.optimize import minimize
from scipy.linalg import null_space
from scipy.spatial.distance import pdist
from pathlib import Path
from circumpunct_cluster_interactions import V
root=Path(__file__).parent
old=json.loads((root/'circumpunct_cluster_interactions_results.json').read_text())
def dv(r):
    v=80*np.minimum(r-.95,0)
    for amp,c,w in [(1.6,1.12,.28),(.55,3.,.55),(-.85,1.95,.33)]:
        z=(r-c)/w;v+=amp*z/w*np.exp(-.5*z*z)
    return np.where(r<=6,v,0)
def energy(x):return float(V(pdist(x.reshape(-1,2))).sum())
def grad(x):
    x=x.reshape(-1,2);d=x[:,None]-x[None,:];r=np.linalg.norm(d,axis=-1);return ((dv(r)/np.maximum(r,1e-10))[...,None]*d).sum(1).ravel()
def probe(x,p):return float(V(np.linalg.norm(x.reshape(-1,2)-p,axis=1)).sum())
def pg(x,p):
    d=x.reshape(-1,2)-p;r=np.linalg.norm(d,axis=1);return (dv(r)[:,None]*d/np.maximum(r[:,None],1e-10)).ravel()
def rigid(x):
    y=x-x.mean(0);n=len(y);return np.stack([np.tile([1.,0.],n),np.tile([0.,1.],n),np.stack([-y[:,1],y[:,0]],axis=1).ravel()],axis=1)
def run(x):
    x=x-x.mean(0);n=len(x);f=x.ravel();Q=null_space(rigid(x).T);h=1e-5;H=np.stack([(grad(f+h*v)-grad(f-h*v))/(2*h) for v in np.eye(f.size)],axis=1);H=(H+H.T)/2;K=Q.T@H@Q;lam,U=np.linalg.eigh(K);r={'n':n,'gradient_norm':float(np.linalg.norm(grad(f))),'eigenvalues':lam.tolist()}
    if min(lam)<=0:return r
    # pair groups determined by shortest disjoint pairing (prior geometries have separated dimers)
    if n>=4:
        left=list(range(n));pairs=[]
        while left:
            i,j=min(((i,j) for i in left for j in left if i<j),key=lambda ij:np.linalg.norm(x[ij[0]]-x[ij[1]]));pairs.append([i,j]);left.remove(i);left.remove(j)
        # project on dimer stretching directions; complementary modes are approximately rigid-dimer motions
        D=np.zeros((2*n,len(pairs)))
        for k,(i,j) in enumerate(pairs):
            v=(x[i]-x[j])/np.linalg.norm(x[i]-x[j])/np.sqrt(2);D[2*i:2*i+2,k]=v;D[2*j:2*j+2,k]=-v
        modes=Q@U;r['dimer_stretch_weights']=np.sum((D.T@modes)**2,axis=0).tolist();r['pairs']=pairs
        if n==8:
            # relative rigid motion of two original tetramers: after subtracting global rigid motions
            B=np.zeros((2*n,6));B[:8,:3]=rigid(x[:4]);B[8:,3:]=rigid(x[4:]);u,s,_=np.linalg.svd(Q.T@B,full_matrices=False);P=u[:,s>1e-8];r['parent_rigid_weights']=np.sum((P.T@U)**2,axis=0).tolist();r['parent_low3_overlap']=float(np.sum((P.T@U[:,:3])**2)/3)
            partitions=[]
            for g in combinations(range(1,8),3):
                a=np.array((0,)+g);b=np.array([i for i in range(8) if i not in a]);BB=np.zeros((16,6));BB[(2*a[:,None]+np.arange(2)).ravel(),:3]=rigid(x[a]);BB[(2*b[:,None]+np.arange(2)).ravel(),3:]=rigid(x[b]);u0,s0,_=np.linalg.svd(Q.T@BB,full_matrices=False);P0=u0[:,s0>1e-8];partitions.append({'group':a.tolist(),'overlap':float(np.sum((P0.T@U[:,:3])**2)/3)})
            r['partition_comparison']=sorted(partitions,key=lambda v:-v['overlap'])

    # angular probes on ring around cluster, select strongest positive/negative cross susceptibility distinct angles
    rad=max(np.linalg.norm(x,axis=1))+1.7;angles=np.arange(24)*2*np.pi/24;probes=rad*np.c_[np.cos(angles),np.sin(angles)];F=np.stack([-Q.T@pg(f,p) for p in probes]);C=F@np.linalg.solve(K,F.T);r['probe_radius']=float(rad);r['max_self_susceptibility']=float(np.max(np.diag(C)))
    inds=[(i,j) for i in range(24) for j in range(i+1,24) if min(j-i,24-j+i)>=4];choices=[min(inds,key=lambda ij:C[ij]),max(inds,key=lambda ij:C[ij])];r['response']=[]
    for i,j in choices:
        def relax(ids,eps):
            def fun(y):
                xx=f+Q@y;return energy(xx)+eps*sum(probe(xx,probes[k]) for k in ids)
            def jac(y):
                xx=f+Q@y;return Q.T@(grad(xx)+eps*sum((pg(xx,probes[k]) for k in ids),start=np.zeros_like(f)))
            sol=minimize(fun,np.zeros(Q.shape[1]),jac=jac,method='BFGS',options={'gtol':1e-10,'maxiter':500});return float(sol.fun),float(np.linalg.norm(jac(sol.x)))
        rr={'angles_deg':[int(i*15),int(j*15)],'cross_susceptibility':float(C[i,j]),'predicted_delta_over_eps2':float(-C[i,j]),'tests':[]}
        for eps in [.02,.01,.005,.0025,.00125]:
            a,ga=relax([i],eps);b,gb=relax([j],eps);ab,gab=relax([i,j],eps);delta=ab-a-b+energy(f);rr['tests'].append({'eps':eps,'delta_over_eps2':delta/eps**2,'max_gradient':max(ga,gb,gab)})
        r['response'].append(rr)
    return r
l=old['dimer_length'];shapes={'dimer':np.array([[-l/2,0],[l/2,0]]),'tetramer':np.array(old['relaxation']['tetramer']['positions']),'octamer_outer':np.array(old['relaxation']['octamer'][-1]['positions'])}
results={k:run(x) for k,x in shapes.items()};(root/'circumpunct_collective_capacities_results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
