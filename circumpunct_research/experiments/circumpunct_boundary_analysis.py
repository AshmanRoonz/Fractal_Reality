import json,glob,numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from skimage.morphology import skeletonize
from circumpunct_boundary import box
from circumpunct_3d import defects
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent

def divphase(a):
 links=[np.angle(np.roll(a,-1,k)*a.conj()) for k in range(a.ndim)]
 return sum(x-np.roll(x,1,k) for k,x in enumerate(links))
def wideband(b,r=2):
 from scipy.ndimage import maximum_filter
 return maximum_filter(b,size=2*r+1,mode='wrap')
def stats2(f):
 z=np.load(f);a=z['a'];p=z['p'];b=z['b'];n=len(a); d=cKDTree(p,boxsize=n).query(np.indices(a.shape).reshape(2,-1).T)[0].reshape(a.shape);valid=d>5;div=divphase(a);wide=wideband(b);r={}
 for pct in [85,90,95]:
  ridge=(div>=np.percentile(div[valid],pct))&valid;sk=skeletonize(ridge);r[str(pct)]=dict(overlap=float(wide[ridge].mean()),slope=box(sk)[1],counts=box(sk)[0]);
 r['area']=float(wide[valid].mean());return r,(a,p,b,div,valid)
def stats3(f):
 z=np.load(f); a=z['amp']*np.exp(1j*z['phase']);n=len(a);q=defects(a); ar=np.arange(n**3).reshape((n,)*3); aa=[];bb=[]
 for k,x in enumerate(q):
  m=x!=0;aa.extend(ar[m]);bb.extend(np.roll(ar,1,k)[m])
 aa=np.array(aa);bb=np.array(bb);ids=np.unique(np.r_[aa,bb]);g=coo_matrix((np.ones(len(aa)),(np.searchsorted(ids,aa),np.searchsorted(ids,bb))),shape=(len(ids),len(ids))).tocsr();nc,l=connected_components(g,directed=False)
 if nc<2:return dict(components=nc)
 p=np.column_stack(np.unravel_index(ids,(n,)*3));d,idx=cKDTree(p,boxsize=n).query(np.indices(a.shape).reshape(3,-1).T);d=d.reshape(a.shape);labels=l[idx].reshape(a.shape);b=np.logical_or.reduce([labels!=np.roll(labels,s,k) for k in range(3) for s in [-1,1]]);wide=wideband(b,1);valid=d>3;div=divphase(a);ridge=(div>=np.percentile(div[valid],90))&valid;return dict(components=nc,area=float(wide[valid].mean()),overlap=float(wide[ridge].mean()))
if __name__=='__main__':
 result={'2d':{},'3d':{}};fig,ax=plt.subplots(2,3,figsize=(12,8))
 for f in sorted(OUT.glob('boundary_*.npz')):
  r,(a,p,b,div,valid)=stats2(f);result['2d'][f.stem]=r
  if f.stem in ['boundary_0.7_11_128_0.05','boundary_0.0_11_128_0.05']:
   i=0 if '0.7' in f.stem else 1
   ax[i,0].imshow(np.angle(a),cmap='twilight'); ax[i,0].scatter(p[:,1],p[:,0],s=10,c='white',edgecolors='black',linewidths=.4);ax[i,0].set_title('Phase and vortex centers')
   ax[i,1].imshow(div,cmap='RdBu_r',vmin=-.06,vmax=.06);ax[i,1].contour(b,[.5],colors='black',linewidths=.35);ax[i,1].set_title('Phase curvature + Voronoi lines')
   mask=(div>=np.percentile(div[valid],90))&valid; overlay=np.zeros((*b.shape,3));overlay[b]=[.3,.5,.9];overlay[mask]=[1,.5,.1];overlay[b&mask]=[1,1,1];ax[i,2].imshow(overlay);ax[i,2].set_title('Orange: field ridges; blue: boundaries')
   for j in range(3):ax[i,j].set_xticks([]);ax[i,j].set_yticks([])
   ax[i,0].set_ylabel('Spiral, c=0.7' if i==0 else 'Relaxation, c=0')
 for f in sorted(OUT.glob('c3d_*.npz')):result['3d'][f.stem]=stats3(f)
 fig.tight_layout();fig.savefig(OUT/'circumpunct_boundary_fields.png',dpi=135);plt.close(fig)
 for f in sorted(OUT.glob('boundary_*.json')):
  rr=json.load(open(f));result['2d'].setdefault(f.stem,{})['simulation']=rr
 (OUT/'circumpunct_boundary_results.json').write_text(json.dumps(result,indent=2))
 for k,v in result['2d'].items():print(k,'area',v['area'],'ridge',v['90'],'slopes',[(q,v[q]['slope']) for q in ['85','90','95']])
 print('3D',result['3d'])
