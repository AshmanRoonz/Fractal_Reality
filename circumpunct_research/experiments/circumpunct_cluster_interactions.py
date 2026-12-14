import numpy as np,json
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp
from scipy.signal import find_peaks
from scipy.sparse.csgraph import connected_components
from pathlib import Path
ROOT=Path(__file__).parent; T=.07

def V(r):
    r=np.asarray(r);return np.where(r<=6,40*np.minimum(r-.95,0)**2-1.6*np.exp(-.5*((r-1.12)/.28)**2)+.85*np.exp(-.5*((r-1.95)/.33)**2)-.55*np.exp(-.5*((r-3)/.55)**2),0.)
def rotate(shape,angles):
    c,s=np.cos(angles),np.sin(angles);x,y=shape.T
    return np.stack([c[:,None]*x-s[:,None]*y,s[:,None]*x+c[:,None]*y],axis=-1)
def pair(a,b,r,n=64):
    ang=np.arange(n)*2*np.pi/n; A=rotate(a,ang); B=rotate(b,ang)
    d=A[:,None,:,None,:]-B[None,:,None,:,:]-np.array([r,0]);return V(np.linalg.norm(d,axis=-1)).sum(axis=(-1,-2))
def pmf(E): return float(-T*(logsumexp(-E/T)-np.log(E.size)))
def curve(a,b,n=64):
    R=np.arange(.6,10.001,.025);W=np.array([pmf(pair(a,b,r,n)) for r in R]);mins=find_peaks(-W,prominence=.01)[0];maxs=find_peaks(W,prominence=.01)[0]
    return dict(r=R.tolist(),W=W.tolist(),minima=[[float(R[i]),float(W[i])] for i in mins],maxima=[[float(R[i]),float(W[i])] for i in maxs])
def get_shapes():
    data=json.loads((ROOT/'circumpunct_assembly_refined_results.json').read_text());shapes=[]
    for r in data['results']:
        if not(r['long']==.55 and r['shoulder']==.85):continue
        x=np.array(r['positions'][0]);d=x[:,None]-x[None,:];d-=20*np.round(d/20);adj=np.linalg.norm(d,axis=-1)<1.5;_,labels=connected_components(adj)
        for i in np.unique(labels):
            inds=np.where(labels==i)[0]
            if 2<=len(inds)<=4:
                a=x[inds]-x[inds[0]];a-=20*np.round(a/20);a-=a.mean(0);shapes.append((len(inds),a))
    return shapes
def threebody(shape,r,n):
    ang=np.arange(n)*2*np.pi/n;A=rotate(shape,ang);centers=np.array([[0,0],[r,0],[r/2,r*np.sqrt(3)/2]])
    def E(i,j):
        d=A[:,None,:,None,:]-A[None,:,None,:,:]+centers[i]-centers[j];return V(np.linalg.norm(d,axis=-1)).sum(axis=(-1,-2))
    e01,e02,e12=E(0,1),E(0,2),E(1,2);w2=sum(pmf(e) for e in [e01,e02,e12]);w3=pmf(e01[:,:,None]+e02[:,None,:]+e12[None,:,:]);return [r,n,w2,w3,w3-w2]
if __name__=='__main__':
    r0=minimize_scalar(V,bounds=(.95,1.5),method='bounded').x;dimer=np.array([[-r0/2,0],[r0/2,0]]);mon=np.zeros((1,2));out={'T':T,'dimer_length':r0,'curves':{}}
    for name,a,b in [('monomer',mon,mon),('dimer',dimer,dimer)]:
        out['curves'][name]=curve(a,b); print(name,out['curves'][name]['minima'],out['curves'][name]['maxima'],flush=True)
    mins=out['curves']['dimer']['minima'];outer=[r for r,w in mins if r>2.5];r=max(outer) if outer else 3.0
    n=128;E=pair(dimer,dimer,r,n);i,j=np.unravel_index(E.argmin(),E.shape);ang=np.arange(n)*2*np.pi/n;tet=np.vstack([rotate(dimer,ang)[i],rotate(dimer,ang)[j]+[r,0]]);tet-=tet.mean(0)
    out['tetramer_geometry']=tet.tolist();out['tetramer_internal_cross_energy']=float(E.min());out['curves']['tetramer']=curve(tet,tet);print('tet',r,E.min(),out['curves']['tetramer']['minima'],out['curves']['tetramer']['maxima'],flush=True)
    shapes=get_shapes();out['sample_counts']={str(k):sum(n==k for n,a in shapes) for k in [2,3,4]};out['empirical']=[]
    for k in [2,3,4]:
        for a in [a for n,a in shapes if n==k][:3]:
            c=curve(a,a,32);out['empirical'].append({'size':k,'geometry':a.tolist(),'minima':c['minima'],'maxima':c['maxima']});print('empirical',k,c['minima'],flush=True)
    out['convergence']={name:[[r,pmf(pair(a,a,r,32)),pmf(pair(a,a,r,64)),pmf(pair(a,a,r,128))] for r,w in out['curves'][name]['minima']] for name,a in [('dimer',dimer),('tetramer',tet)]}
    out['three_body']=[threebody(dimer,r,n) for r in [1.7,2.5,3.,3.5,4.,5.] for n in [32,64,128]]
    print('3body',out['three_body'][2::3]);print('convergence',out['convergence']);print('counts',out['sample_counts']);(ROOT/'circumpunct_cluster_interactions_results.json').write_text(json.dumps(out,indent=2))
