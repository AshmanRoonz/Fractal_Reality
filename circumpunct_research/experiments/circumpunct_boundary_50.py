import numpy as np, json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from numba import njit
from pathlib import Path
OUT=Path(__file__).parent
@njit
def f(x,y,u,v):
    r2=x*x+y*y; k=3/(r2*np.sqrt(r2))
    return u,v,2*v+3*x-k*x,-2*u-k*y
@njit
def jac(x,y,u,v):
    return 3*x*x+6/np.sqrt(x*x+y*y)-u*u-v*v
@njit
def run(r,phase,direction,hmax,T):
    x,y=r*np.cos(phase),r*np.sin(phase)
    v0=direction*np.sqrt(3/r)-r
    u,v=-v0*np.sin(phase),v0*np.cos(phase)
    c=jac(x,y,u,v); t=0.; err=0.; maxr=r; minr=r; status=0
    while t<T:
        rr=np.sqrt(x*x+y*y)
        if rr<0.003: status=2; break
        h=min(hmax,hmax*rr**1.5/np.sqrt(3),T-t)
        a,b,d,e=f(x,y,u,v)
        A,B,D,E=f(x+h*a/2,y+h*b/2,u+h*d/2,v+h*e/2)
        aa,bb,dd,ee=f(x+h*A/2,y+h*B/2,u+h*D/2,v+h*E/2)
        AA,BB,DD,EE=f(x+h*aa,y+h*bb,u+h*dd,v+h*ee)
        x+=h*(a+2*A+2*aa+AA)/6; y+=h*(b+2*B+2*bb+BB)/6
        u+=h*(d+2*D+2*dd+DD)/6; v+=h*(e+2*E+2*ee+EE)/6; t+=h
        rr=np.sqrt(x*x+y*y); minr=min(minr,rr); maxr=max(maxr,rr)
        err=max(err,abs(jac(x,y,u,v)-c))
        if rr>=2.: status=1; break
    return c,status,t,err,maxr,minr
@njit
def ensemble(radii,phases,h,T):
    out=np.zeros((2,len(radii),len(phases),6))
    for d in range(2):
        for i in range(len(radii)):
            for j in range(len(phases)):
                out[d,i,j,:]=np.array(run(radii[i],phases[j],1 if d==0 else -1,h,T))
    return out
if __name__=='__main__':
    radii=np.round(np.arange(.2,1.301,.05),3); phases=np.arange(24)*2*np.pi/24; T=80.
    a=ensemble(radii,phases,.02,T); b=ensemble(radii,phases,.01,T)
    np.savez_compressed(OUT/'circumpunct_boundary_50_raw.npz',radii=radii,phases=phases,coarse=a,fine=b)
    c=b[...,0]; status=b[...,1]; survive=status==0
    closed=(c>9)&(radii[None,:,None]<1)
    w=np.broadcast_to(1/(2*radii[None,:,None]**3),c.shape)
    def counts(mask):
        return dict(n=int(mask.sum()),retained=int((mask&survive).sum()),escaped=int((mask&(status==1)).sum()),near_collision=int((mask&(status==2)).sum()))
    summary=dict(T=T,radii=radii.tolist(),phases=phases.tolist(),n=int(status.size),retention=survive.mean(axis=2).tolist(),coarse_retention=(a[...,1]==0).mean(axis=2).tolist(),coarse_fine_agreement=float(np.mean(a[...,1]==status)),error_percentiles=np.percentile(b[...,3],[50,90,99,100]).tolist(),coarse_error_percentiles=np.percentile(a[...,3],[50,90,99,100]).tolist(),closed=counts(closed),open_or_outside=counts(~closed),W_gt_1=counts(w>1),W_le_1=counts(w<=1),prograde=counts(np.broadcast_to(np.arange(2)[:,None,None]==0,c.shape)),retrograde=counts(np.broadcast_to(np.arange(2)[:,None,None]==1,c.shape)),per_radius=[dict(r=float(r),prograde=counts(np.broadcast_to((np.arange(2)[:,None,None]==0)&(radii[None,:,None]==r),c.shape)),retrograde=counts(np.broadcast_to((np.arange(2)[:,None,None]==1)&(radii[None,:,None]==r),c.shape))) for r in radii])
    (OUT/'circumpunct_boundary_50_results.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps({k:v for k,v in summary.items() if k not in ('per_radius','phases','retention','coarse_retention')},indent=2),flush=True)
    print('radius/pro/retro',np.c_[radii,survive.mean(axis=2).T],flush=True)
    fig,axs=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
    ax=axs[0]; ax.plot(radii,survive[0].mean(axis=1),'o-',label='Prograde'); ax.plot(radii,survive[1].mean(axis=1),'s-',label='Retrograde'); ax.axvline(1,color='0.5',ls=':',label='Hill radius'); ax.axvline(2**(-1/3),color='0.5',ls='--',label='W = 1'); ax.set(xlabel='Initial radius / Hill radius',ylabel='Fraction retained',ylim=(-.04,1.04),title='Finite-time retention (24 phases per radius)'); ax.legend(fontsize=8)
    ax=axs[1]; xx=np.linspace(-1.8,1.8,500); X,Y=np.meshgrid(xx,xx); R=np.hypot(X,Y); U=3*X*X+6/np.maximum(R,.001); ax.contour(X,Y,U,levels=[8.5,9,10,12],colors=['#999999','#cc6600','#4477aa','#228833']); ax.scatter([-1,1],[0,0],c='#cc6600',marker='x',label='Tidal saddle points'); ax.scatter([0],[0],c='k',s=16,label='Central mass'); ax.set(aspect='equal',xlabel='x / Hill radius',ylabel='y / Hill radius',title='Zero-velocity contours: C = 8.5, 9, 10, 12'); ax.legend(fontsize=8,loc='upper right'); fig.savefig(OUT/'circumpunct_boundary_50.png',dpi=160)
