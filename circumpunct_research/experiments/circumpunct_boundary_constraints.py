import numpy as np,json
from pathlib import Path
import matplotlib.pyplot as plt
out=Path(__file__).parent
rng=np.random.default_rng(4101)
I=np.eye(3)
BAS=[]
for i in range(3):
 for j in range(i,3):
  a=np.zeros((3,3)); a[i,j]=a[j,i]=1 if i==j else 1/np.sqrt(2); BAS.append(a)
BAS=np.array(BAS)
def vec(h): return np.einsum('aij,ij->a',BAS,h)
def mat(v): return np.einsum('a,aij->ij',v,BAS)
def operators(k):
 kk=k@k; t=vec(I); C=kk*t-vec(np.outer(k,k)); B=np.array([h@k for h in BAS]).T
 E=[]
 for h in BAS:
  hk=h@k; tr=np.trace(h)
  E.append(vec(kk*h-np.outer(k,hk)-np.outer(hk,k)+np.outer(k,k)*tr+I*(k@hk-kk*tr)))
 return C,B,np.array(E).T,t

def nullproj(A): return np.eye(A.shape[1])-np.linalg.pinv(A)@A

def rms(a): return float(np.sqrt(np.mean(np.abs(a)**2)))
# Boundary matching on periodic cell-centered fields; common face values are averages.
def D(a,i): return (np.roll(a,-1,axis=i)-np.roll(a,1,axis=i))/2

def face_div(v):
 return sum((v[...,i]+np.roll(v[...,i],-1,axis=i))/2-(v[...,i]+np.roll(v[...,i],1,axis=i))/2 for i in range(3))
def fluxes(h,p):
 tr=np.trace(h,axis1=-2,axis2=-1)
 V=np.stack([sum(D(h[...,i,j],j) for j in range(3))-D(tr,i) for i in range(3)],axis=-1)
 m=np.stack([face_div(p[..., :,j]) for j in range(3)],axis=-1)
 return face_div(V),m
N=15; K=np.sin(2*np.pi*np.fft.fftfreq(N)); grids=np.meshgrid(K,K,K,indexing='ij'); k=np.stack(grids,axis=-1); k2=np.sum(k*k,axis=-1); safe=np.where(k2>1e-25,k2,1)
P=I-k[..., :,None]*k[...,None,:]/safe[...,None,None]
# Momentum transverse projection; curvature constraint removes transverse trace from h, preserving gauge pieces.
def constrain(h,p):
 H=np.fft.fftn(h,axes=(0,1,2)); Q=np.fft.fftn(p,axes=(0,1,2))
 tr=np.einsum('...ij,...ij->...',P,H)
 H-=.5*P*tr[...,None,None]; Q=P@Q@P
 H[0,0,0]=0; Q[0,0,0]=0
 return np.fft.ifftn(H,axes=(0,1,2)).real,np.fft.ifftn(Q,axes=(0,1,2)).real

grid=[]
for _ in range(12):
 h=rng.normal(size=(N,N,N,3,3)); h=(h+h.swapaxes(-1,-2))/2
 p=rng.normal(size=h.shape); p=(p+p.swapaxes(-1,-2))/2
 c,m=fluxes(h,p); H,Q=constrain(h,p); cc,mm=fluxes(H,Q)
 # Interior shared faces cancel across blocks: explicit external boundary flux for curvature vector.
 tr=np.trace(h,axis1=-2,axis2=-1); V=np.stack([sum(D(h[...,i,j],j) for j in range(3))-D(tr,i) for i in range(3)],axis=-1)
 errs=[]
 for b in (3,5):
  for x in range(0,N,b):
   for y in range(0,N,b):
    for z in range(0,N,b):
     starts=(x,y,z); ix=[np.arange(s,s+b)%N for s in starts]; total=0.
     for i in range(3):
      plus=ix.copy(); minus=ix.copy(); plus[i]=np.array([(starts[i]+b-1)%N]); minus[i]=np.array([starts[i]%N]);
      vp=V[...,i]; fplus=(vp+np.roll(vp,-1,axis=i))/2; fminus=(vp+np.roll(vp,1,axis=i))/2
      total+=fplus[np.ix_(*plus)].sum()-fminus[np.ix_(*minus)].sum()
     errs.append(abs(total-c[np.ix_(*ix)].sum()))
 grid.append(dict(matching_curvature_rms=rms(c),matching_momentum_rms=rms(m),balanced_curvature_rms=rms(cc),balanced_momentum_rms=rms(mm),global_curvature_sum=abs(float(c.sum())),global_momentum_sum=float(np.max(abs(m.sum(axis=(0,1,2))))),block_flux_max_error=max(errs)))
# Fourier phase space, orthonormal symmetric tensor basis.
rows=[]; betas=[0,.25,.49,.5,.51,.75,1.]; res={str(b):[] for b in betas}; pert=[]; evolves=[]
J=np.block([[np.zeros((6,6)),np.eye(6)],[-np.eye(6),np.zeros((6,6))]])
from scipy.linalg import expm
for n in range(256):
 k0=rng.normal(size=3); k0/=np.linalg.norm(k0); C,B,E,t=operators(k0); A=np.eye(6)-.5*np.outer(t,t)
 Z=np.block([[C.reshape(1,6),np.zeros((1,6))],[np.zeros((3,6)),B]])
 H=np.block([[np.zeros((6,6)),A],[-E,np.zeros((6,6))]])
 Q=nullproj(Z)
 q=Q@rng.normal(size=12)
 rows.append(dict(rank=int(np.linalg.matrix_rank(Z)),bracket=float(np.max(abs(Z@J@Z.T))),closure=float(np.max(abs(Z@H@Q))),gauge_stiffness=float(np.max(abs(B@E))),physical_pairs=int((12-2*np.linalg.matrix_rank(Z))//2)))
 # TT projector: transverse symmetric tensor with trace zero.
 TT=nullproj(np.vstack([B,t])); eig=np.linalg.eigvalsh(TT@E@TT)
 rows[-1]['tt_eigen_error']=float(max(abs(eig[-2:]-1)))
 for beta in betas:
  Ab=np.eye(6)-beta*np.outer(t,t); res[str(beta)].append(float(np.linalg.norm(C@Ab@nullproj(B))))
 # compare standard stiffness to 1% naive extra k^2 h term.
 pert.append(float(np.linalg.norm(B@(E+.01*np.eye(6))@nullproj(C.reshape(1,6)))))
 if n<32:
  for dt in np.linspace(0,20,21):
   v=expm(dt*H)@q; evolves.append(float(np.max(abs(Z@v))))
summary={'seed':4101,'grid_N':N,'grid_trials':len(grid),'fourier_directions':len(rows),'evolution_samples':len(evolves),'grid_means':{key:float(np.mean([g[key] for g in grid])) for key in grid[0]},'grid_maxima':{key:float(np.max([g[key] for g in grid])) for key in grid[0]},'fourier_maxima':{key:float(np.max([g[key] for g in rows])) for key in rows[0]},'kinetic_constraint_residual':{b:float(np.mean(vals)) for b,vals in res.items()},'perturbed_stiffness_mean_residual':float(np.mean(pert)),'evolution_max_constraint_residual':max(evolves),'grid_raw':grid,'fourier_raw':rows}
(out/'circumpunct_boundary_constraints_results.json').write_text(json.dumps(summary,indent=2))
fig,axs=plt.subplots(1,2,figsize=(10,4)); g=summary['grid_means']; axs[0].bar(['Matching\ncurvature','Matching\nmomentum','Balance\ncurvature','Balance\nmomentum'],[g['matching_curvature_rms'],g['matching_momentum_rms'],g['balanced_curvature_rms'],g['balanced_momentum_rms']]); axs[0].set_yscale('log'); axs[0].set_ylabel('Local RMS constraint residual'); axs[0].set_title('Shared faces are not enough'); axs[1].plot(betas,list(summary['kinetic_constraint_residual'].values()),'o-'); axs[1].set_xlabel('Kinetic trace coefficient'); axs[1].set_ylabel('Constraint propagation residual'); axs[1].set_title('Preservation selects beta = 1/2'); fig.tight_layout(); fig.savefig(out/'circumpunct_boundary_constraints.png',dpi=180); plt.close(fig)
print(json.dumps({k:v for k,v in summary.items() if not k.endswith('_raw')},indent=2))
