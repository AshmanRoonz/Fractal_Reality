"""Train/holdout material-boundary diagnostic for the coupled field."""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks
from scipy.linalg import eigvalsh
from circumpunct_identity import generate
from circumpunct_mediated_partitions import solve
P=Path(__file__).parent

def material(x,r,j,dt,M):
 L=len(x)*(x[1]-x[0]); dx=L/len(x); flux=np.r_[0,cumulative_trapezoid(j[:,0],dx=dt)]; ts=np.arange(0,len(r),max(1,round(.1/dt))); a=(np.arange(M)+.5)/M; X=[]; R=[]
 for i in ts:
  rr=np.r_[r[i],r[i,0]]; xx=np.r_[x,L]; c=np.r_[0,cumulative_trapezoid(rr,dx=dx)]; Q=c[-1]; xm=np.interp((a+flux[i]/Q)%1,c/Q,xx); X.append(xm); R.append(np.interp(xm,xx,rr)/(Q/L))
 return ts*dt,np.array(X),np.array(R)

def cuts(s,threshold):
 M=len(s); ix,_=find_peaks(np.tile(-s,3),distance=max(2,M//100)); ix=ix[(ix>=M)&(ix<2*M)]-M; return np.sort(ix[s[ix]<threshold])

def analyze(t,X,R,L,t0):
 train=(t>=t0-1e-8)&(t<=t0+8+1e-8); test=(t>=t0+8-1e-8)&(t<=t0+16+1e-8)
 tr=gaussian_filter1d(np.mean(R[train]**2,axis=0),1,mode='wrap'); te=gaussian_filter1d(np.mean(R[test]**2,axis=0),1,mode='wrap'); M=len(tr); levels=[]
 for threshold in [.25,.0625]:
  ids=cuts(tr,threshold); valid=ids[te[ids]<threshold]; rows=[]
  if len(ids)>=2:
   for a,b in zip(ids,np.roll(ids,-1)):
    mass=((int(b)-int(a))%M)/M; leng=(X[test,b]-X[test,a])%L; contrast=mass*L/np.maximum(leng,1e-12)/np.maximum(.5*(R[test,a]+R[test,b]),1e-12)
    rows.append(dict(a=int(a),b=int(b),mass_fraction=mass,length_ratio=float(leng.max()/max(leng.min(),1e-12)),min_boundary_contrast=float(contrast.min()),both_held=bool(te[a]<threshold and te[b]<threshold)))
  levels.append(dict(threshold=threshold,cuts=ids.tolist(),held=valid.tolist(),train_scores=tr[ids].tolist(),test_scores=te[ids].tolist(),heldout_label_fraction=float(np.mean(te<threshold)),intervals=rows))
 fine,coarse=levels; parents=[]
 for row in coarse['intervals']:
  a,b=row['a'],row['b']; size=(b-a)%M; children=[i for i in fine['cuts'] if 0<(i-a)%M<size]; good=sum(1 for z in fine['intervals'] if (z['a']-a)%M<size and z['both_held'] and z['length_ratio']<=2 and z['min_boundary_contrast']>=2)
  parents.append(dict(**row,internal_fine_cuts=len(children),good_children=good,passes=bool(row['both_held'] and row['length_ratio']<=2 and row['min_boundary_contrast']>=2 and len(children)>=1 and good>=2)))
 A=np.diag(tr+np.roll(tr,1)); a=np.arange(M); b=(a+1)%M; A[a,b]=-tr;A[b,a]=-tr; eig=eigvalsh(A,subset_by_index=[0,16])
 return dict(start=t0,M=M,levels=levels,parents=parents,hierarchy=bool(sum(p['passes'] for p in parents)>=2),slow_eigenvalues=eig.tolist(),median_train=float(np.median(tr)),median_test=float(np.median(te)))

def controls():
 n=512;L=48.;x=np.arange(n)*L/n;dt=.05;t=np.arange(321)*dt; rs={}
 for name,Q,odd in [('single',4.,False),('pair',8.,True)]:
  res,(_,a,*_)=solve(n,L,1.,1.,4.,Q,odd); rs[name]=np.tile(a*a,(len(t),1))
 rs['uniform']=np.ones((len(t),n));rs['periodic_wave']=np.tile(.05+np.cos(2*np.pi*4*x/L)**2,(len(t),1))
 def g(c,w):return np.exp(-.5*(((x-c+L/2)%L-L/2)/w)**2)
 rs['planted_pairs']=np.tile(.04+g(10,1.2)+g(16,1.2)+g(32,1.2)+g(38,1.2),(len(t),1))
 return [dict(kind=kind,**analyze(*material(x,r,np.zeros_like(r),dt,M),L,0)) for kind,r in rs.items() for M in (256,512,1024)]

def main():
 out={'runs':[],'controls':controls(),'criteria':{'fine':.25,'coarse':.0625,'length_ratio_max':2,'min_boundary_contrast':2,'train_test_duration':8,'sample':.1,'smoothing_bins':1}}
 for n,dt,seed in [(512,.02,0),(512,.02,1),(512,.02,2),(1024,.01,0)]:
  x,r,j,_,energy=generate(n,dt,seed); rows=[]
  for M in (256,512,1024):
   t,X,R=material(x,r,j,dt,M)
   for t0 in (0,8,16,24):rows.append(analyze(t,X,R,128.,t0))
  out['runs'].append(dict(n=n,dt=dt,seed=seed,rows=rows,energy_range=float(np.ptp(energy)/max(abs(energy[0]),1e-12))))
  print(n,seed,[(v['M'],v['start'],[(len(l['cuts']),len(l['held'])) for l in v['levels']],sum(p['passes'] for p in v['parents'])) for v in rows],flush=True)
  (P/'circumpunct_emergent_boundaries_results.json').write_text(json.dumps(out,indent=2))
 print('controls',[(v['kind'],v['M'],[(len(l['cuts']),len(l['held'])) for l in v['levels']],sum(p['passes'] for p in v['parents'])) for v in out['controls']],flush=True)
if __name__=='__main__':main()
