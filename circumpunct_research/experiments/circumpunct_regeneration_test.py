"""Experiment 14: paired localized boundary deletion. Requires circumpunct_spatial_test.py."""
import numpy as np, json, sys
from scipy.ndimage import uniform_filter
from pathlib import Path
from circumpunct_spatial_test import groups
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
N=40; DT=.05; PRE=600; POST=400; PATCH=12
MODES=['sham','adaptive','no_repair','uniform','open']
k=2*np.pi*np.fft.fftfreq(N); k2=4*(np.sin(k[:,None]/2)**2+np.sin(k[None,:]/2)**2); inv=np.divide(1,k2,out=np.zeros_like(k2),where=k2>0)
def step(p,mem,B,t,mode='adaptive',mask=None):
    r=abs(p)**2; z=p/np.maximum(abs(p),1e-12); torque=np.zeros_like(r)
    for a in (0,1):
        c=np.roll(z,-1,a)*z.conj(); mem[a]+=(DT/2)*(c-mem[a]); edge=abs(mem[a])**2*c.imag; torque+=edge-np.roll(edge,1,a)
        contrast=np.abs(np.log(r+.15)-np.log(np.roll(r,-1,a)+.15)); target=.85*(contrast/(contrast+.5))*(1-.5*abs(mem[a])**2)
        B[a]+=(DT/.8)*(target-B[a])
    if mode=='no_repair': B[:,mask]=0
    if mode=='uniform': B[:,mask]=B[:,mask].mean()
    if mode=='open': B[:]=0
    P=1-B; phi=-.20*np.fft.ifft2(np.fft.fft2(r-1)*inv).real
    p*=np.exp(-1j*DT*(.8*(r-1)+phi-.65*torque/4))
    sweep=[(0,0),(1,0),(0,1),(1,1)]
    if t%2:sweep=sweep[::-1]
    for a,shift in sweep:
        v=np.roll(p,-shift,axis=a).swapaxes(0,a).copy(); q=np.roll(P[a],-shift,axis=a).swapaxes(0,a)[::2]; x=v[::2].copy(); y=v[1::2].copy(); mid=(x+y)/2; dif=(x-y)/2*np.exp(-1j*DT*q); v[::2]=mid+dif; v[1::2]=mid-dif; p=np.roll(v.swapaxes(0,a),shift,axis=a)
    return p

def metrics(p,B,mask,baseB,old):
    r=abs(p)**2; gs=groups(r); gl=np.zeros_like(r,dtype=int)
    for j,m in enumerate(gs,1):gl[m]=j
    scores=[max([np.sum(m&q)/np.sum(m|q) for q in gs],default=0.) for m in old]
    edges=[]; inside=[]; flux=[]
    for a in (0,1):
        nxt=np.roll(gl,-1,a); e=(gl!=nxt)&((gl>0)|(nxt>0))&mask; i=(gl==nxt)&(gl>0)&mask
        edges.extend(B[a][e]); inside.extend(B[a][i]); flux.extend(np.abs((1-B[a])*np.imag(p.conj()*np.roll(p,-1,a)))[e])
    mean=lambda x:float(np.mean(x)) if len(x) else None
    x,y=B[:,mask].ravel(),baseB[:,mask].ravel()
    return dict(boundary=float(x.mean()),pattern=float(np.corrcoef(x,y)[0,1]) if x.std()>1e-10 and y.std()>1e-10 else None,overlap=mean(scores),retained=mean([x>=.5 for x in scores]),edge=mean(edges),interior=mean(inside),current=mean(flux),norm=float(abs(np.mean(r)-1)))

def run(seed):
    rng=np.random.default_rng(seed); p=(1+.025*rng.normal(size=(N,N)))*np.exp(.12j*rng.normal(size=(N,N))); p/=np.sqrt(np.mean(abs(p)**2)); mem=np.zeros((2,N,N),complex); B=np.zeros((2,N,N))
    for t in range(PRE):p=step(p,mem,B,t)
    center=np.unravel_index(np.argmax(uniform_filter(B.mean(0),size=PATCH,mode='wrap')), (N,N)); ix=(np.arange(PATCH)+center[0]-PATCH//2)%N; iy=(np.arange(PATCH)+center[1]-PATCH//2)%N; mask=np.zeros((N,N),bool); mask[np.ix_(ix,iy)]=True
    old=[m for m in groups(abs(p)**2) if (m&mask).sum()>=3]; base=metrics(p,B,mask,B,old); runs=[]; pics={}; ph=rng.uniform(-np.pi,np.pi,(N,N)); shockmask=mask&(rng.random((N,N))<.5)
    for shock in [False,True]:
        for mode in MODES:
            q=p.copy(); m=mem.copy(); b=B.copy(); history=[]
            if shock:q*=np.exp(1j*ph*shockmask)
            if mode!='sham':b[:,mask]=0
            if mode=='open':b[:]=0
            for t in range(POST+1):
                if t%20==0:
                    h=metrics(q,b,mask,B,old); history.append(h)
                    if seed==0 and not shock and t in [0,40,200,400]:pics[mode,t]=(abs(q)**2,b.mean(0).copy())
                if t<POST:q=step(q,m,b,t+PRE,mode,mask)
            runs.append(dict(seed=seed,shock=shock,mode=mode,baseline=base,old_groups=len(old),history=history))
    return runs,pics,mask

def avg(v):
    v=[x for x in v if x is not None]; return float(np.mean(v)) if v else None
if __name__=='__main__':
    runs=[]
    for seed in range(int(sys.argv[1]) if len(sys.argv)>1 else 6):
        rr,pp,mm=run(seed); runs.extend(rr)
        if seed==0:pics,mask=pp,mm
        print('seed',seed,'baseline',rr[0]['baseline']['boundary'],'groups',rr[0]['old_groups'],flush=True)
    summary={}
    for shock in [False,True]:
        for mode in MODES:
            rs=[r for r in runs if r['shock']==shock and r['mode']==mode]; summary[f'{shock}_{mode}']={}
            for t in [0,1,2,5,10,20]:summary[f'{shock}_{mode}'][str(t)]={key:avg([r['history'][t][key] for r in rs]) for key in rs[0]['history'][0]}
            summary[f'{shock}_{mode}']['tail']={key:avg([avg([h[key] for h in r['history'][5:]]) for r in rs]) for key in rs[0]['history'][0]}
    (OUT/'circumpunct_regeneration_results.json').write_text(json.dumps(dict(params=dict(N=N,dt=DT,pre=PRE,post=POST,patch=PATCH,seeds=len(runs)//10),summary=summary,runs=runs),indent=2,allow_nan=False))
    fig,axs=plt.subplots(2,3,figsize=(12,7),constrained_layout=True)
    for row,shock in enumerate([False,True]):
        for col,key in enumerate(['boundary','overlap','current']):
            ax=axs[row,col]
            for mode in MODES:
                rs=[r for r in runs if r['shock']==shock and r['mode']==mode]; ax.plot(np.arange(21),[avg([r['history'][t][key] for r in rs]) for t in range(21)],label=mode)
            ax.set_title(('Phase + boundary lesion' if shock else 'Boundary lesion')+'\n'+key); ax.set_xlabel('Time after lesion')
    axs[0,0].legend(fontsize=8); fig.savefig(OUT/'circumpunct_regeneration_test.png',dpi=150)
    fig,axs=plt.subplots(2,4,figsize=(11,6),constrained_layout=True)
    for row,mode in enumerate(['adaptive','no_repair']):
        for col,t in enumerate([0,40,200,400]):
            r,b=pics[mode,t]; im=axs[row,col].imshow(b,vmin=0,vmax=.85,cmap='magma');axs[row,col].contour(mask,levels=[.5],colors='cyan',linewidths=.7);axs[row,col].set_title(f'{mode}, t={t*DT:g}');axs[row,col].set_xticks([]);axs[row,col].set_yticks([])
    fig.colorbar(im,ax=axs.ravel().tolist(),label='Boundary strength');fig.savefig(OUT/'circumpunct_regeneration_maps.png',dpi=150)
