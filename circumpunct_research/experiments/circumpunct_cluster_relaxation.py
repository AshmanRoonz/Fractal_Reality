from circumpunct_cluster_interactions import *
from scipy.optimize import minimize
from scipy.spatial.distance import pdist,squareform
p=ROOT/'circumpunct_cluster_interactions_results.json';out=json.loads(p.read_text());tet=np.array(out['tetramer_geometry']);r0=out['dimer_length'];dimer=np.array([[-r0/2,0],[r0/2,0]])
def energy(x):return float(V(pdist(x.reshape(-1,2))).sum())
def grad(x):
    x=x.reshape(-1,2);d=x[:,None]-x[None,:];r=np.linalg.norm(d,axis=-1);s=np.maximum(r,1e-10);v=80*np.minimum(r-.95,0)
    for amp,c,w in [(1.6,1.12,.28),(.55,3.,.55),(-.85,1.95,.33)]:
        z=(r-c)/w;v+=amp*z/w*np.exp(-.5*z*z)
    v=np.where(r<=6,v,0);return ((v/s)[...,None]*d).sum(1).ravel()
def groups(x,cut):
    _,l=connected_components(squareform(pdist(x))<cut);return sorted(np.bincount(l).tolist())
def relax(x):
    sol=minimize(energy,x.ravel(),jac=grad,method='BFGS',options={'gtol':1e-8,'maxiter':1000});y=sol.x.reshape(-1,2);h=1e-5;eye=np.eye(y.size);H=np.stack([(grad(sol.x+h*v)-grad(sol.x-h*v))/(2*h) for v in eye],axis=1);ev=np.linalg.eigvalsh((H+H.T)/2)
    return {'initial_energy':energy(x),'final_energy':energy(y),'gradient_norm':float(np.linalg.norm(grad(sol.x))),'initial_groups':groups(x,1.5),'final_groups':groups(y,1.5),'weak_groups':groups(y,3.65),'min_hessian_eigenvalue':float(ev[0]),'positive_modes':int(sum(ev>1e-5)),'positions':y.tolist()}
res={'tetramer':relax(tet),'octamer':[]}
for r,w in out['curves']['tetramer']['minima']:
    if r<3.3:continue
    n=128;ang=np.arange(n)*2*np.pi/n;E=pair(tet,tet,r,n);i,j=np.unravel_index(E.argmin(),E.shape);x=np.vstack([rotate(tet,ang)[i],rotate(tet,ang)[j]+[r,0]]);a=relax(x);a['initial_separation']=r;a['final_parent_com_separation']=float(np.linalg.norm(np.mean(np.array(a['positions'])[:4],axis=0)-np.mean(np.array(a['positions'])[4:],axis=0)));a['cross_parent_min_distance']=float(np.min(np.linalg.norm(np.array(a['positions'])[:4,None]-np.array(a['positions'])[None,4:],axis=-1)));res['octamer'].append(a)
out['relaxation']=res;p.write_text(json.dumps(out,indent=2));print(json.dumps(res,indent=2))
