import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
N=64; T=100.; kick_time=40.; k=.5; a=1.; b=1.

def run(seed,dt,gamma,mismatch=0.,kick='single',shift=None):
    rng=np.random.default_rng(seed)
    # no fixed origin: random absolute locations, relative positions and velocities
    c=rng.uniform(-5,5,(N,1,2)); x=c+rng.normal(0,.8,(N,2,2)); v=rng.normal(0,.7,(N,2,2));
    if shift is not None: x+=np.array(shift)
    y=np.stack([x,v],axis=1)
    aa=np.array([a*(1+mismatch),a*(1-mismatch)])[None,:,None]
    def f(y):
        x,v=y[:,0],y[:,1]
        acc=-k*(x-x[:,::-1])+(aa-b*np.sum(v*v,axis=-1,keepdims=True))*v-gamma*np.sum(v,axis=1,keepdims=True)
        return np.stack([v,acc],axis=1)
    times=[]; states=[]; stride=round(.1/dt)
    for step in range(round(T/dt)+1):
        if step==round(kick_time/dt):
            if kick=='single': y[:,1,0]+=np.array([1.2,-.8])
            elif kick=='common': y[:,1]+=np.array([1.2,-.8])
            elif kick=='translate': y[:,0]+=np.array([2.,-1.])
        if step%stride==0: times.append(step*dt); states.append(y.copy())
        if step==round(T/dt): break
        q1=f(y); q2=f(y+dt*q1/2); q3=f(y+dt*q2/2); q4=f(y+dt*q3); y+=dt*(q1+2*q2+2*q3+q4)/6
    t=np.array(times); Y=np.array(states); x=Y[:,:,0]; v=Y[:,:,1]; c=x.mean(axis=2); cv=v.mean(axis=2); rel=(x[:,:,0]-x[:,:,1])/2; rv=(v[:,:,0]-v[:,:,1])/2
    speed=np.linalg.norm(cv,axis=-1); radius=np.linalg.norm(rel,axis=-1); vs=np.linalg.norm(rv,axis=-1); circ=np.abs(rel[:,:,0]*rv[:,:,1]-rel[:,:,1]*rv[:,:,0])/(radius*vs+1e-15)
    pre=(t>=30)&(t<40); late=t>=90
    c0=c[pre].mean(axis=0); c1=c[late].mean(axis=0)
    drift=np.linalg.norm(c1-c0,axis=-1); wander=np.sqrt(np.mean(np.sum((c[late]-c1)**2,axis=-1),axis=0));
    mean_speed=speed[late].mean(axis=0); circular=circ[late].mean(axis=0); rr=radius[late].mean(axis=0)
    stationary=(mean_speed<.01)&(wander<.05); rot=circular>.95
    def stats(a): return {'median':float(np.median(a)),'mean':float(np.mean(a)),'min':float(np.min(a)),'max':float(np.max(a))}
    res={'gamma':gamma,'mismatch':mismatch,'kick':kick,'dt':dt,'seed':seed,'trials':N,'late_center_speed':stats(mean_speed),'late_center_wander':stats(wander),'center_displacement':stats(drift),'late_circularity':stats(circular),'late_radius':stats(rr),'stationary_count':int(stationary.sum()),'rotating_count':int(rot.sum()),'both_count':int((stationary&rot).sum()),'pre_stationary_count':int(((speed[pre].mean(axis=0)<.01)).sum())}
    return res,(t,x,c,speed,circ)

def main():
    cases={'coupled':(.8,0.,'single'),'no_center_velocity_damping':(0.,0.,'single'),'mismatched':(.8,.25,'single'),'common_kick':(.8,0.,'common'),'translation':(.8,0.,'translate')}
    results={}; traces={}
    for label,par in cases.items():
        r,tr=run(69,.02,*par); results[label]=r; traces[label]=tr
    r,tr=run(69,.01,*cases['coupled']); results['fine_coupled']=r
    r,tr=run(169,.02,*cases['coupled']); results['replication']=r
    r,sh=run(69,.02,*cases['coupled'],shift=[7,-3]); orig=traces['coupled']; results['translation_covariance_max_error']=float(np.max(np.abs(sh[1]-orig[1]-np.array([7,-3]))))
    results['design']={'k':k,'a':a,'b':b,'duration':T,'kick_time':kick_time,'stationary_definition':'mean late center speed <0.01 and RMS position fluctuation <0.05 over t=90..100','rotating_definition':'mean late absolute sine between relative position and velocity >0.95','initial_center':'random uniform [-5,5]^2 plus random particle offsets','late_window':[90,100]}
    (OUT/'circumpunct_axis_69_results.json').write_text(json.dumps(results,indent=2))
    t,x,c,speed,circ=orig
    # choose first trial, no cherry-picking
    fig,ax=plt.subplots(2,2,figsize=(11,8),layout='constrained'); fig.suptitle('Experiment 69 | Two active rotating streams, free center')
    for i in range(2): ax[0,0].plot(x[:,0,i,0],x[:,0,i,1],lw=.7,label=f'Stream {i+1}')
    ax[0,0].plot(c[:,0,0],c[:,0,1],color='black',lw=2,label='Midpoint'); ax[0,0].set_aspect('equal'); ax[0,0].set_title('Spatial trajectories, trial 1'); ax[0,0].legend(fontsize=8)
    for i in range(2): ax[0,1].plot(t,x[:,0,i,0],lw=.8,label=f'Stream {i+1}')
    ax[0,1].plot(t,c[:,0,0],color='black',lw=2,label='Center x'); ax[0,1].axvline(kick_time,ls='--',color='gray'); ax[0,1].set_title('Worldline projection, trial 1'); ax[0,1].set_xlabel('Time'); ax[0,1].legend(fontsize=8)
    for label in ['coupled','no_center_velocity_damping','mismatched','common_kick']:
        tt,xx,cc,ss,ci=traces[label]; ax[1,0].plot(tt,np.median(ss,axis=1),label=label.replace('_',' '));
    ax[1,0].set_yscale('symlog',linthresh=1e-4); ax[1,0].axvline(kick_time,ls='--',color='gray'); ax[1,0].set_title('Median midpoint speed'); ax[1,0].set_xlabel('Time'); ax[1,0].legend(fontsize=7)
    labels=list(cases); ax[1,1].bar(range(len(labels)),[results[l]['both_count']/N*100 for l in labels]); ax[1,1].set_xticks(range(len(labels)),['Coupled','No damping','Mismatch','Common kick','Translation'],rotation=18); ax[1,1].set_ylim(0,105); ax[1,1].set_ylabel('% of trials'); ax[1,1].set_title('Stationary midpoint + circular relative motion')
    fig.savefig(OUT/'circumpunct_axis_69.png',dpi=150); plt.close(fig)
    print(json.dumps({l:{'both':r['both_count'],'stationary':r['stationary_count'],'rotation':r['rotating_count'],'drift':r['center_displacement']['median'],'speed':r['late_center_speed']['median'],'radius':r['late_radius']['median'],'wander':r['late_center_wander']['median']} for l,r in results.items() if isinstance(r,dict) and 'both_count'in r},indent=2)); print('covariance',results['translation_covariance_max_error'])
if __name__=='__main__': main()
