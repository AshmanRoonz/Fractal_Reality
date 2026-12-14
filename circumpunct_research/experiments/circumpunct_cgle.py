import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
OUT=Path(__file__).parent
N=96

def lap(a): return np.roll(a,1,0)+np.roll(a,-1,0)+np.roll(a,1,1)+np.roll(a,-1,1)-4*a

def rhs(a,b,c,linear=False): return a+(1+1j*b)*lap(a)-(1+1j*c)*abs(a)**2*a if not linear else lap(a)-a

def vort(a):
    p=np.angle(a); x=np.angle(np.exp(1j*(np.roll(p,-1,1)-p))); y=np.angle(np.exp(1j*(np.roll(p,-1,0)-p)))
    q=np.rint((x+np.roll(y,-1,1)-np.roll(x,-1,0)-y)/(2*np.pi)).astype(int)
    return np.argwhere(q!=0),q[q!=0]

def near(p,q):
    d=np.abs(p[:,None,:]-q[None,:,:]); return np.sqrt((np.minimum(d,N-d)**2).sum(-1))

def match(p,s,q,t,r=3):
    if not len(p) or not len(q): return []
    d=near(p,q); d[s[:,None]!=t[None,:]]=np.inf
    i,j=np.where(d<=r); order=np.argsort(d[i,j]); used1=set(); used2=set(); pairs=[]
    for k in order:
        a,b=i[k],j[k]
        if a not in used1 and b not in used2: pairs.append((a,b)); used1.add(a); used2.add(b)
    return pairs

def run(seed,b,c,linear=False,dt=.04,T=80):
    rng=np.random.default_rng(seed); a=.15*(rng.normal(size=(N,N))+1j*rng.normal(size=(N,N)))
    snaps=[]; counts=[]; old=None; ids=None; nextid=0; born={}; steps=round(T/dt)
    for k in range(steps+1):
        if k%round(2/dt)==0:
            p,s=vort(a); now=k*dt
            new=np.full(len(p),-1,int)
            if old is not None:
                for i,j in match(old[0],old[1],p,s): new[j]=ids[i]
            for j in np.flatnonzero(new<0): new[j]=nextid; born[nextid]=now; nextid+=1
            old=(p,s); ids=new
            counts.append((now,len(p),float(np.mean(abs(a)**2))))
            if k in [0,round(20/dt),round(40/dt),steps]: snaps.append(a.copy())
        if k<steps:
            mid=a+.5*dt*rhs(a,b,c,linear); a+=dt*rhs(mid,b,c,linear)
    ages=[T-born[i] for i in ids]
    return np.array(counts),snaps,a,np.array(ages)

def spatial_stats(a,seed):
    p,s=vort(a); rng=np.random.default_rng(seed); n=len(p)
    if n<2:return None
    d=near(p,p); np.fill_diagonal(d,np.inf); nn=float(np.mean(d.min(1)))
    sims=[]; charge=[]; null=[]
    for L in [8,16,24,48]:
        def measure(signs):
            vals=[]
            for ox,oy in [(0,0),(L//2,0),(0,L//2),(L//2,L//2)]:
                ij=((p+np.array([ox,oy]))%N)//L; idx=ij[:,0]*(N//L)+ij[:,1]
                q=np.bincount(idx,weights=signs,minlength=(N//L)**2)
                vals.append(np.sum(q*q)/n)
            return np.mean(vals)
        charge.append(measure(s)); null.append(np.mean([measure(rng.permutation(s)) for _ in range(30)]))
    for _ in range(50):
        r=rng.uniform(0,N,(n,2)); dd=near(r,r); np.fill_diagonal(dd,np.inf); sims.append(dd.min(1).mean())
    return nn, np.mean(sims),charge,null

if __name__=='__main__':
    configs={'spiral':(0,0.7,False),'relaxation':(0,0,False),'unstable':(2,-1.5,False),'linear_decay':(0,0,True)}
    results={}; fig,ax=plt.subplots(3,4,figsize=(12,8))
    for name,(b,c,lin) in configs.items():
        rows=[]
        for seed in [11,22,33]:
            counts,snaps,a,ages=run(seed,b,c,lin)
            stats=spatial_stats(a,seed) if not lin else None
            rows.append(counts)
            print(name,seed,'counts',counts[::10,1].astype(int),'meanamp2',counts[-1,2], 'ages>=40',np.sum(ages>=40),'median age',np.median(ages) if len(ages) else 0,'stats',stats,flush=True)
            if seed==11 and name!='linear_decay':
                i=list(configs).index(name)
                for j,z in enumerate(snaps):
                    ax[i,j].imshow(np.angle(z),cmap='twilight',vmin=-np.pi,vmax=np.pi); p,s=vort(z)
                    if j: ax[i,j].scatter(p[:,1]+.5,p[:,0]+.5,s=9,facecolors='none',edgecolors=np.where(s>0,'white','black'),linewidths=.6)
                    ax[i,j].set_title(f'{name}, t={[0,20,40,80][j]}'); ax[i,j].axis('off')
        results[name]=np.mean(rows,axis=0)
    fig.tight_layout(); fig.savefig(OUT/'circumpunct_cgle_phase.png',dpi=140); plt.close(fig)
    for name,counts in results.items(): print('MEAN',name,counts[::10,1],flush=True)
    counts,_,a,ages=run(11,0,.7,False,dt=.02)
    print('HALF_DT',counts[::10,1],flush=True)
