import numpy as np
from scipy.special import spherical_jn
from scipy.optimize import brentq
from scipy.integrate import solve_ivp
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import csv
lam=brentq(lambda x:spherical_jn(1,x),4,5)
C=3/(2*lam)
def f(r): return C*r*spherical_jn(1,lam*r)
def fp(r): return C*(spherical_jn(1,lam*r)+r*lam*spherical_jn(1,lam*r,derivative=True))
def vel(x,y,z):
    r=np.sqrt(x*x+y*y+z*z); rs=np.maximum(r,1e-10)
    a=f(rs)/rs**2; b=fp(rs)/rs
    # u_s=(b-2a)*s*z/r^2, u_z=-2a*z^2/r^2-b*s^2/r^2
    k=(b-2*a)*z/rs**2
    return k*x+lam*a*y, k*y-lam*a*x, -2*a*(z/rs)**2-b*((x/rs)**2+(y/rs)**2) if np.ndim(r)==0 and r>1e-9 else np.where(r>1e-9,-2*a*(z/rs)**2-b*((x/rs)**2+(y/rs)**2),-1.)
def stream(p):
    x,y,z=p; r=np.linalg.norm(p,axis=0); return -f(r)*(x*x+y*y)/np.maximum(r*r,1e-20)
def rhs(t,p): return vel(*p)
def crossing(t,p): return p[2]
crossing.direction=-1
rows=[]; tracks=[]
for s in [.05,.2,.4,.6]:
    sol=solve_ivp(rhs,(0,100),[s,0,0],rtol=1e-10,atol=1e-12,max_step=.025,events=crossing)
    ts=sol.t_events[0]; period=ts[1]-ts[0]; tt=np.linspace(0,period,1200)
    tr=solve_ivp(rhs,(0,period),[s,0,0],t_eval=tt,rtol=1e-10,atol=1e-12,max_step=.025).y
    err=np.max(np.abs(stream(sol.y)-stream(sol.y[:,0])))/abs(stream(sol.y[:,0]))
    rows.append((s,period,err,np.max(np.linalg.norm(sol.y,axis=0))))
    tracks.append(tr)
with open('/mnt/data/paired_vortex_tracks.csv','w') as o:
    w=csv.writer(o);w.writerow(['starting_radius','poloidal_period','max_relative_streamfunction_drift','max_radius']);w.writerows(rows)
# Numerical check of divergence and curl for interior points, central differences
rng=np.random.default_rng(6); pts=rng.uniform(-.8,.8,(4000,3));pts=pts[np.linalg.norm(pts,axis=1)<.9]; vals=np.stack(vel(*pts.T),axis=-1)
for h in [1e-3,1e-4,1e-5]:
    D=np.stack([(np.stack(vel(*(pts+np.eye(3)[i]*h).T),axis=-1)-np.stack(vel(*(pts-np.eye(3)[i]*h).T),axis=-1))/(2*h) for i in range(3)],axis=-1)
    div=np.trace(D,axis1=1,axis2=2);curl=np.stack([D[:,2,1]-D[:,1,2],D[:,0,2]-D[:,2,0],D[:,1,0]-D[:,0,1]],axis=-1)
    print('h',h,'max div',np.max(abs(div)),'max curl residual',np.max(np.linalg.norm(curl-lam*vals,axis=1)))
print('lambda',lam,'tracks',rows)
for r in [.05,.1,.25,.5,.75,1]: print('flux',r,2*np.pi*f(r))
# Plot computed vector field, meridional projection and sample 3D trajectories
fig=plt.figure(figsize=(11,5),layout='constrained');ax=fig.add_subplot(121); ax3=fig.add_subplot(122,projection='3d')
grid=np.linspace(-1.02,1.02,251);X,Z=np.meshgrid(grid,grid);U,_,W=vel(X,0*X,Z); mask=X*X+Z*Z>1; U=np.ma.masked_where(mask,U);W=np.ma.masked_where(mask,W)
ax.streamplot(grid,grid,U,W,density=1.5,color=np.ma.sqrt(U*U+W*W),cmap='viridis',arrowsize=1.1,linewidth=1.15)
t=np.linspace(0,2*np.pi,400);ax.plot(np.cos(t),np.sin(t),'k--',lw=1);ax.scatter([0],[0],c='k',s=20,zorder=5);ax.set(aspect='equal',xlabel='Meridional horizontal coordinate',ylabel='Axial coordinate',title='Inward above, outward below');
for tr in tracks: ax3.plot(*tr,lw=1.2)
ax3.scatter([0],[0],[0],c='k',s=20);ax3.set(xlim=(-1,1),ylim=(-1,1),zlim=(-1,1),xlabel='x',ylabel='y',zlabel='z',title='Computed trajectories: one meridional cycle');ax3.set_box_aspect((1,1,1))
fig.suptitle('Paired convergence–emergence circulation | steady Beltrami field',fontsize=13);fig.savefig('/mnt/data/paired_vortex.png',dpi=180)
