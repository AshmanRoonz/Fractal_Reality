"""Experiment 71: synthetic binary branching and feedback, not hardware EM.
Reproduce: OPENBLAS_NUM_THREADS=1 python circumpunct_bitstream_71.py
"""
import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
N=64; DEG=5; T=3400; CUT=2100; WASH=100; LAGS=[0,1,2,4,8,16]; MODES={'feedforward':(0,0),'boundary feedback only':(0,.65),'distributed recurrence':(1,0),'full loop':(1,.65)}

def network(rng):
    src=np.array([rng.choice(N,DEG,replace=False) for _ in range(N)])
    w=rng.choice([-1.,1.],(N,DEG))/np.sqrt(DEG)
    u=np.zeros(N); inds=rng.choice(N,24,replace=False); u[inds]=rng.choice([-1.,1.],len(inds))*1.1
    f=np.zeros(N); inds=rng.choice(N,24,replace=False); f[inds]=rng.choice([-1.,1.],len(inds))
    b=rng.uniform(-.2,.2,N); read=rng.choice(N,9,replace=False); signs=rng.choice([-1.,1.],9)
    return src,w,u,f,b,read,signs

def step(x,bit,net,mode):
    src,w,u,f,b,read,signs=net; rec,fb=mode
    z=np.where(np.sum(x[...,read]*signs,axis=-1)>=0,1.,-1.)
    pre=b+np.asarray(bit)[...,None]*u+fb*z[...,None]*f
    if rec: pre=pre+rec*np.sum(x[...,src]*w,axis=-1)
    return np.where(pre>=0,1.,-1.)

def trajectory(bits,net,mode,initial):
    x=initial.copy(); out=[]
    for bit in bits:
        x=step(x,bit,net,mode); out.append(x)
    return np.array(out)

def trial(seed):
    rng=np.random.default_rng(seed); net=network(rng); bits=rng.choice([-1.,1.],T); initial=rng.choice([-1.,1.],N)
    targets=np.column_stack([np.roll(bits,k) for k in LAGS]+[bits*np.roll(bits,1),bits*np.roll(bits,1)*np.roll(bits,2)])
    res={}; pulse_bits=rng.choice([-1.,1.],(64,65)); flip_inds=rng.integers(N,size=64)
    for name,mode in MODES.items():
        states=trajectory(bits,net,mode,initial)
        X=np.column_stack((np.ones(T),states)); train=X[WASH:CUT]; test=X[CUT+32:]; y=targets[WASH:CUT]; yt=targets[CUT+32:]
        reg=np.eye(N+1)*1.; reg[0,0]=0
        coef=np.linalg.solve(train.T@train+reg,train.T@y)
        pred=np.where(test@coef>=0,1.,-1.); acc=np.mean(pred==yt,axis=0)
        a=states[100:164].copy(); b=a.copy(); b[np.arange(64),flip_inds]*=-1
        d=[np.mean(a!=b)]; c=a.copy(); e=a.copy(); inp=[]
        for k in range(65):
            v=pulse_bits[:,k]; a=step(a,v,net,mode); b=step(b,v,net,mode)
            c=step(c,v,net,mode); e=step(e,-v if k==0 else v,net,mode)
            d.append(np.mean(a!=b)); inp.append(np.mean(c!=e))
        res[name]={'accuracy':acc.tolist(),'damage':d,'input_pulse':inp,'unique_states':len(np.unique(states[CUT:],axis=0))}
    return res

def main():
    seeds=list(range(20))+list(range(100,110)); trials=[trial(s) for s in seeds]; summary={}
    for name in MODES:
        summary[name]={}
        for key in ['accuracy','damage','input_pulse','unique_states']:
            a=np.array([r[name][key] for r in trials]); summary[name][key]=np.mean(a,axis=0).tolist()
        summary[name]['primary_accuracy']=np.mean([r[name]['accuracy'] for r in trials[:20]],axis=0).tolist()
        summary[name]['replication_accuracy']=np.mean([r[name]['accuracy'] for r in trials[20:]],axis=0).tolist()
    rng=np.random.default_rng(713); dif=np.array([np.array(r['full loop']['accuracy'])-r['distributed recurrence']['accuracy'] for r in trials]); boot=dif[rng.integers(len(seeds),size=(4000,len(seeds)))].mean(axis=1); ci=np.percentile(boot,[2.5,97.5],axis=0).tolist()
    out={'seeds':seeds,'n':N,'lag_steps':LAGS,'targets':['lag '+str(k) for k in LAGS]+['parity 2','parity 3'],'train_steps':CUT-WASH,'test_steps':T-CUT-32,'modes':MODES,'summary':summary,'full_minus_recurrence_bootstrap_95':ci,'trials':trials}
    (OUT/'circumpunct_bitstream_71_results.json').write_text(json.dumps(out,indent=2))
    fig,axs=plt.subplots(2,2,figsize=(11,8)); colors=['#777777','#bf7c21','#397cb8','#16845a']
    for (name,r),color in zip(summary.items(),colors):
        axs[0,0].plot(LAGS,np.array(r['accuracy'][:6])*100,'o-',label=name,color=color)
        axs[1,0].plot(np.arange(66),np.array(r['damage'])*100,label=name,color=color)
        axs[1,1].plot(np.arange(65),np.array(r['input_pulse'])*100,label=name,color=color)
    for i,(name,r) in enumerate(summary.items()): axs[0,1].bar(np.arange(2)+(i-1.5)*.19,np.array(r['accuracy'][6:])*100,width=.19,color=colors[i],label=name)
    axs[0,0].set(xlabel='Input delay (steps)',ylabel='Held-out accuracy (%)',title='Memory of earlier bits',xticks=LAGS,ylim=(45,103)); axs[0,0].axhline(50,ls=':',color='gray'); axs[0,0].legend(fontsize=8)
    axs[0,1].set(xticks=[0,1],xticklabels=['2-bit parity','3-bit parity'],ylabel='Held-out accuracy (%)',title='Nonlinear recombination',ylim=(45,103)); axs[0,1].axhline(50,ls=':',color='gray')
    axs[1,0].set(xlabel='Steps after internal flip',ylabel='Differing nodes (%)',title='Internal perturbation propagation'); axs[1,1].set(xlabel='Steps after input flip',ylabel='Differing nodes (%)',title='Input pulse persistence')
    fig.suptitle('Experiment 71 | Binary stream, branching and feedback (30 seeds)',fontsize=15); fig.tight_layout(); fig.savefig(OUT/'circumpunct_bitstream_71.png',dpi=150); plt.close(fig)
    print(json.dumps({n:{'accuracy':r['accuracy'],'damage_at_65':r['damage'][-1],'pulse_at_64':r['input_pulse'][-1],'unique':r['unique_states'],'replication_accuracy':r['replication_accuracy']} for n,r in summary.items()},indent=2)); print('CI',ci)
if __name__=='__main__': main()
