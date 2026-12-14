import numpy as np,json
from scipy.linalg import null_space,eigh
from scipy.optimize import minimize
from scipy.spatial.distance import pdist
from pathlib import Path
from circumpunct_cluster_interactions import V
root=Path(__file__).parent
old=json.loads((root/'circumpunct_cluster_interactions_results.json').read_text())
def dv(r):
    v=80*np.minimum(r-.95,0)
    for a,c,w in [(1.6,1.12,.28),(.55,3.,.55),(-.85,1.95,.33)]:
        z=(r-c)/w;v+=a*z/w*np.exp(-.5*z*z)
    return np.where(r<=6,v,0)
def grad(x):
    d=x[..., :,None,:]-x[...,None,:,:];r=np.linalg.norm(d,axis=-1)
    return ((dv(r)/np.maximum(r,1e-10))[...,None]*d).sum(-2)
def hessian(x,h=1e-5):
    f=x.ravel();H=np.stack([(grad((f+h*v).reshape(x.shape)).ravel()-grad((f-h*v).reshape(x.shape)).ravel())/(2*h) for v in np.eye(f.size)],axis=1);return (H+H.T)/2
x=np.array(old['relaxation']['tetramer']['positions']);x-=x.mean(0);Q=null_space(np.stack([np.tile([1.,0.],4),np.tile([0.,1.],4),np.stack([-x[:,1],x[:,0]],axis=1).ravel()]));K=Q.T@hessian(x)@Q;lam,U=np.linalg.eigh(K);modes=Q@U
p=(max(np.linalg.norm(x,axis=1))+1.7)*np.c_[np.cos(np.arange(24)*np.pi/12),np.sin(np.arange(24)*np.pi/12)]
d=x[None,:,:]-p[:,None,:];r=np.linalg.norm(d,axis=-1);F=(-dv(r)[...,None]*d/np.maximum(r[...,None],1e-10)).reshape(24,-1)@modes
freq=np.linspace(0,8,8001);gamma=.08
C=np.einsum('ik,wk,jk->wij',F,1/(lam[None,:]-freq[:,None]**2+1j*gamma*freq[:,None]),F)
i,j=max(((i,j) for i in range(24) for j in range(i+1,24) if min(j-i,24-j+i)>=4),key=lambda ij:np.max(abs(C[:,ij[0],ij[1]])))
c=C[:,i,j];k=np.argmax(abs(c));out={'tetramer_eigenvalues':lam.tolist(),'gamma':gamma,'probe_angles':[i*15,j*15],'static':float(c[0].real),'peak_frequency':float(freq[k]),'peak_magnitude':float(abs(c[k])),'peak_gain':float(abs(c[k])/abs(c[0])),'modal_samples':[[float(w),float(abs(c[np.argmin(abs(freq-w))]))] for w in np.sqrt(lam)],'frequency_curve':[[float(freq[i]),float(c[i].real),float(c[i].imag)] for i in range(0,len(freq),10)]}
D=np.array([[0,-1,0,1,0,0,0,0],[0,0,0,0,0,-1,0,1]]).T/np.sqrt(2);l=old['dimer_length'];transfer=[]
for R in (3.,4.,5.):
    base=np.array([[-R/2,-l/2],[-R/2,l/2],[R/2,-l/2],[R/2,l/2]])
    def pos(q):return (base.ravel()+D@q).reshape(4,2)
    sol=minimize(lambda q:V(pdist(pos(q))).sum(),np.zeros(2),jac=lambda q:D.T@grad(pos(q)).ravel(),method='BFGS',options={'gtol':1e-10})
    K2=D.T@hessian(pos(sol.x))@D
    for ratio in (1.,1.1,1.5,2.):
        M=np.diag([1.,ratio]);w,B=eigh(K2,M);ww=np.sqrt(w);beat=2*np.pi/abs(ww[1]-ww[0]);t=np.linspace(0,beat,4001);q0=np.array([.01,0.]);z=B.T@M@q0;q=B@(z[:,None]*np.cos(ww[:,None]*t));vel=B@(-z[:,None]*ww[:,None]*np.sin(ww[:,None]*t));E=.5*q0@K2@q0;E2=.5*(ratio*vel[1]**2+K2[1,1]*q[1]**2);tot=.5*np.sum(vel*(M@vel)+q*(K2@q),axis=0)
        transfer.append(dict(R=R,mass_ratio=ratio,K=K2.tolist(),frequencies=ww.tolist(),beat_period=float(beat),peak_receiver_local_energy_fraction=float(max(E2)/E),energy_error=float(max(abs(tot-E))/E)))
out['transfer']=transfer
runs=[]
for dt in (.02,.01):
    meta=[];X=[];VV=[]
    for R in (6.2,7.,8.):
      for angle in (0.,.35,.7):
       rot=np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])
       for kind in ('rest','soft','stiff','collision'):
        xx=np.vstack([x+[-R/2,0],x@rot.T+[R/2,0]]);v=np.zeros_like(xx)
        if kind in ('soft','stiff'):
            m=modes[:,0 if kind=='soft' else -1].reshape(4,2);v=np.vstack([m,m@rot.T])*.35
        if kind=='collision':v[:4,0]=.175;v[4:,0]=-.175
        X.append(xx);VV.append(v);meta.append((R,angle,kind))
    X=np.array(X);VV=np.array(VV);initial_ke=.5*np.sum(VV**2,axis=(1,2));damp=.15
    for t in range(round(120/dt)):
        VV*=np.exp(-damp*dt/2);VV-=.5*dt*grad(X);X+=dt*VV;VV-=.5*dt*grad(X);VV*=np.exp(-damp*dt/2)
    for (R,angle,kind),xx,v,ke in zip(meta,X,VV,initial_ke):
        gap=np.linalg.norm(xx[:4].mean(0)-xx[4:].mean(0));d=np.linalg.norm(xx[:,None]-xx[None,:],axis=-1);inside=np.r_[d[0,1],d[2,3],d[4,5],d[6,7]];inter=[np.min(d[:2,2:4]),np.min(d[4:6,6:8])];cross=float(d[:4,4:].min());hier=bool(max(inside)<1.5 and cross>1.2*max(inter) and cross<3.65 and max(inter)<3.65)
        runs.append(dict(dt=dt,R=R,angle=angle,kind=kind,initial_ke=float(ke),final_com_distance=float(gap),mincross=cross,internal_interpair_gaps=[float(z) for z in inter],pair_lengths=inside.tolist(),hierarchy=hier,final_kinetic=float(.5*np.sum(v*v)),positions=xx.tolist()))
out['mobile_runs']=runs
(root/'circumpunct_resonance_results.json').write_text(json.dumps(out,indent=2))
print({k:v for k,v in out.items() if k not in ('frequency_curve','transfer','mobile_runs')});print('transfer',[(a['R'],a['mass_ratio'],a['peak_receiver_local_energy_fraction'],a['beat_period']) for a in transfer]);print('max energy error',max(a['energy_error'] for a in transfer))
for dt in (.02,.01):
 for kind in ('rest','soft','stiff','collision'):
    a=[r for r in runs if r['dt']==dt and r['kind']==kind];print(dt,kind,'hier',sum(r['hierarchy'] for r in a),'connected',sum(r['mincross']<3.65 for r in a),'mean sep',np.mean([r['final_com_distance'] for r in a]),'KE',a[0]['initial_ke'])
