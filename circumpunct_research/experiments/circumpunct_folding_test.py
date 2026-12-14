"""Experiment 42: distance geometry, not sequence-to-structure prediction.
C-alpha coordinates transcribed from https://files.rcsb.org/download/1CRN.pdb
(chain A, residues 1-46). Only selected distances supplied to reconstruction.
"""
import json
from pathlib import Path
import numpy as np
from scipy.spatial.distance import cdist
from scipy.spatial import ConvexHull
from scipy.sparse.csgraph import shortest_path
from scipy.optimize import minimize
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent
X=np.array([
[16.967,12.784,4.338],[13.856,11.469,6.066],[13.660,10.707,9.787],[10.646,8.991,11.408],[9.448,9.034,15.012],[8.673,5.314,15.279],[8.912,2.083,13.258],[5.145,2.209,12.453],[5.598,5.767,11.082],[8.496,4.609,8.837],[6.500,1.584,7.565],[3.545,3.935,6.751],[5.929,6.358,5.055],[7.331,3.607,2.791],[3.782,2.599,1.742],[2.890,6.285,1.126],[5.895,6.489,-1.213],[4.933,3.431,-3.326],[2.792,5.376,-5.797],[5.366,8.191,-6.018],[3.767,10.609,-3.513],[6.143,13.513,-2.696],[8.114,13.103,0.500],[6.614,16.317,1.913],[3.074,14.894,1.756],[4.180,11.549,3.187],[5.879,13.502,6.026],[2.691,15.221,7.194],[0.715,12.045,6.657],[2.986,9.994,8.950],[4.769,12.336,11.360],[8.140,11.694,9.635],[10.280,14.760,8.823],[12.552,15.877,6.036],[15.930,17.454,6.941],[18.635,18.861,4.738],[21.452,16.969,6.513],[22.019,13.242,7.020],[21.936,12.911,10.809],[18.504,12.312,12.298],[17.924,13.421,15.877],[17.334,10.956,18.691],[13.564,11.573,18.836],[13.257,10.745,15.081],[15.445,7.667,15.246],[13.512,5.395,12.878]])
n=len(X); D=cdist(X,X); rng=np.random.default_rng(42); I,J=np.triu_indices(n,1); allnon=J-I>1

def gram(d):
    H=np.eye(len(d))-np.ones_like(d)/len(d)
    return -.5*H@(d*d)@H

def spectrum(d):
    e=np.linalg.eigvalsh(gram(d))[::-1]; tol=max(e[0],1)*1e-9
    return {'positive_rank':int(sum(e>tol)),'negative_rank':int(sum(e < -tol)), 'triangle_max_violation':float(max(0,np.max(d[:,:,None]-d[:,None,:]-d[None,:,:]))),'eigenvalues':e.tolist()}

def mds(d,k=3):
    e,v=np.linalg.eigh(gram(d)); return v[:,-k:]*np.sqrt(np.maximum(e[-k:],0))

def align(y):
    a=y-y.mean(0); b=X-X.mean(0); u,s,v=np.linalg.svd(a.T@b)
    return a@u@v+X.mean(0) # reflections allowed: distances lack handedness

def rms(a): return float(np.sqrt(np.mean(a*a)))
def fit(initial,i,j,t):
    def f(flat):
        y=flat.reshape(n,3); delta=y[i]-y[j]; dist=np.maximum(np.linalg.norm(delta,axis=1),1e-12); r=dist-t
        g=2*(r/dist)[:,None]*delta; grad=np.zeros_like(y); np.add.at(grad,i,g); np.add.at(grad,j,-g)
        return np.mean(r*r),grad.ravel()/len(r)
    res=minimize(f,initial.ravel(),jac=True,method='L-BFGS-B',options={'maxiter':700,'ftol':1e-12,'gtol':1e-8})
    return res.fun,res.x.reshape(n,3)

def main():
    out={'source':'https://files.rcsb.org/download/1CRN.pdb','n':n,'bond_range_A':[float(D[I[~allnon],J[~allnon]].min()),float(D[I[~allnon],J[~allnon]].max())], 'spectrum':{}}
    out['spectrum']['crambin']=spectrum(D)
    for dim in [2,3,5]: out['spectrum'][f'synthetic_{dim}D']=spectrum(cdist((z:=rng.normal(size=(n,dim))),z))
    cycle=np.minimum(abs(np.arange(8)[:,None]-np.arange(8)),8-abs(np.arange(8)[:,None]-np.arange(8)))
    out['spectrum']['cycle_metric']=spectrum(cycle)
    out['full_rmsd_A']=rms(np.linalg.norm(align(mds(D))-X,axis=1))
    # Relative center based on squared-distance sum, independent of absolute coordinates.
    true_medoid=int(np.argmin(np.sum(D**2,axis=1))); out['center']={'residue':true_medoid+1,'centroid_A':X.mean(0).tolist(),'nearest_distance_A':float(np.linalg.norm(X[true_medoid]-X.mean(0))), 'hull_vertices':(ConvexHull(X).vertices+1).tolist()}
    out['trials']={}; exemplar={}
    for frac in [0,.10,.20,.40]:
        trials=[]
        for t in range(12):
            mask=~allnon | (rng.random(len(I))<frac); i,j=I[mask],J[mask]; ti,tj=I[~mask],J[~mask]
            obs=np.full_like(D,np.inf); np.fill_diagonal(obs,0); obs[i,j]=obs[j,i]=D[i,j]
            closed=shortest_path(obs,directed=False); y0=mds(closed)
            options=[fit(y0,i,j,D[i,j]),fit(y0+rng.normal(size=y0.shape)*2,i,j,D[i,j]),fit(rng.normal(size=y0.shape)*5,i,j,D[i,j])]
            loss,y=min(options,key=lambda pair:pair[0]); pred=cdist(y,y); aligned=align(y)
            center=int(np.argmin(np.sum(pred**2,axis=1)))
            trials.append({'known':int(mask.sum()),'closure_rank':spectrum(closed)['positive_rank'],'closure_negative_rank':spectrum(closed)['negative_rank'],'closure_hidden_rmse_A':rms(closed[ti,tj]-D[ti,tj]),'fit_hidden_rmse_A':rms(pred[ti,tj]-D[ti,tj]),'fit_known_rmse_A':float(np.sqrt(loss)),'rmsd_A':rms(np.linalg.norm(aligned-X,axis=1)),'center_residue':center+1,'center_displacement_A':float(np.linalg.norm(aligned[center]-X[true_medoid]))})
            if t==0: exemplar[frac]=aligned
        out['trials'][str(frac)]=trials
    out['summary']={f:{k:float(np.median([v[k] for v in trials])) for k in ['known','closure_rank','closure_negative_rank','closure_hidden_rmse_A','fit_hidden_rmse_A','fit_known_rmse_A','rmsd_A','center_displacement_A']}|{'center_hits':sum(v['center_residue']==true_medoid+1 for v in trials)} for f,trials in out['trials'].items()}
    (P/'circumpunct_folding_results.json').write_text(json.dumps(out,indent=2)); print(json.dumps({k:v for k,v in out.items() if k in ['summary','center','full_rmsd_A','bond_range_A']},indent=2))
    fig=plt.figure(figsize=(12,7),layout='constrained'); ax=fig.add_subplot(231,projection='3d'); ax.plot(*X.T); ax.scatter(*X[true_medoid],s=65,marker='*'); ax.set_title('Experimental C-alpha trace'); ax.set_box_aspect(np.ptp(X,axis=0))
    for idx,f in enumerate([0,.1,.4]):
        ax=fig.add_subplot(232+idx,projection='3d'); y=exemplar[f]; ax.plot(*y.T); ax.scatter(*y[np.argmin(np.sum(cdist(y,y)**2,axis=1))],s=65,marker='*'); ax.set_title(f'{f:.0%} extra distances (trial 1)'); ax.set_box_aspect(np.maximum(np.ptp(y,axis=0),1))
    ax=fig.add_subplot(235); f=list(out['summary']); ax.plot(f,[out['summary'][v]['closure_hidden_rmse_A'] for v in f],'-o',label='Triangle closure'); ax.plot(f,[out['summary'][v]['fit_hidden_rmse_A'] for v in f],'-o',label='3D fit'); ax.set(xlabel='Extra distance probability',ylabel='Median held-out RMSE (Å)'); ax.legend()
    ax=fig.add_subplot(236); 
    for name in ['crambin','synthetic_5D','cycle_metric']:
        e=np.array(out['spectrum'][name]['eigenvalues']); ax.plot(np.arange(1,9),e[:8]/e[0],'-o',label=name)
    ax.set(xlabel='Eigenvalue index',ylabel='Relative eigenvalue'); ax.legend(fontsize=8); fig.suptitle('Experiment 42: geometry from distance relationships'); fig.savefig(P/'circumpunct_folding_test.png',dpi=150)
if __name__=='__main__': main()
