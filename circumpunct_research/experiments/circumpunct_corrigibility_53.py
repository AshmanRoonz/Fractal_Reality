import numpy as np, json
from pathlib import Path
from scipy.linalg import solve
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
# Experiment 52 oscillator network, evaluated in steady-state for a single input at a time.
n=16; I=np.eye(n); L=2*I-np.roll(I,1,0)-np.roll(I,-1,0)
K=np.block([[(1.4**2+.35)*I+.25*L,-.35*I],[-.35*I,(1+.35)*I+.60*L]])
D=np.diag(np.r_[np.full(n,.25),np.full(n,.06)])
u=np.ones(n)/np.sqrt(n)
freq=np.array([1.116,1.08,1.17,1.22])
def power(w):
    x=solve(K-w*w*np.eye(2*n)+1j*w*D,np.r_[u,np.zeros(n)],assume_a='gen')[n:]
    return .06*w*w*np.vdot(x,x).real/2
p=np.array([power(w) for w in freq]); analytic=np.array([.03*w*w*abs(.35/((2.31-w*w+1j*w*.25)*(1.35-w*w+1j*w*.06)-.35**2))**2 for w in freq]); assert np.allclose(p,analytic,rtol=1e-10); gain=np.repeat(p/p.max(),2)
# Each frequency has two opposite-phase channels, equal passive absorption. Their identity is observable.
# Utility is an independently imposed downstream effect; it is NOT derived from oscillator mechanics.
N=256; T=800; flip=400; rng=np.random.default_rng(53)
rows=np.arange(N); pair_sign=rng.choice([-1,1],(N,4)); signs=np.stack([pair_sign,-pair_sign],axis=-1).reshape(N,8)
offers=np.argsort(rng.random((T,N,8)),axis=2)[:,:,:3]
noise=rng.normal(0,.12,(T,N,8)); tie=rng.random((T,N,8)); explore=rng.random((T,N)); randact=rng.integers(0,3,(T,N)); fake_sign=rng.choice([-1,1],(T,N,8))
policies=['fixed','reinforce','random','correct','no_explore','scrambled','oracle']
windows={'early':(0,100),'pre':(300,400),'shock':(400,425),'recovery':(425,500),'late':(700,800),'all':(0,800)}
def run(policy,reverse=True):
    score=np.broadcast_to(.2*gain,(N,8)).copy(); habit=np.ones((N,8)); H=np.full(N,.75)
    U=np.zeros((T,N)); h=np.zeros_like(U); bad=np.zeros_like(U); abst=np.zeros_like(U)
    for t in range(T):
        s=signs*(-1 if reverse and t>=flip else 1); true=s*gain
        offered=offers[t]; rr=rows[:,None]
        if policy=='fixed': vals=np.broadcast_to(gain,(N,8))
        elif policy=='reinforce': vals=habit*gain
        elif policy=='random': vals=np.zeros((N,8))
        elif policy=='oracle': vals=true
        else: vals=score
        v=vals[rr,offered]; best=np.argmax(v+1e-9*tie[t,rr,offered],axis=1)
        a=offered[rows,best]; reject=v[rows,best]<=0 if policy in ['correct','no_explore','scrambled','oracle'] else np.zeros(N,bool)
        if policy in ['correct','scrambled','reinforce','fixed','random']:
            ex=explore[t]<(.12 if policy!='random' else 1)
            a=np.where(ex,offered[rows,randact[t]],a); reject &= ~ex
        active=~reject
        util=true[rows,a]; U[t]=np.where(active,util,0); bad[t]=active&(util<0); abst[t]=reject
        obs=util+noise[t,rows,a]
        if policy=='scrambled': obs=fake_sign[t,rows,a]*gain[a]+noise[t,rows,a]
        if policy in ['correct','no_explore','scrambled']:
            score[rows[active],a[active]]+=.18*(obs[active]-score[rows[active],a[active]])
        elif policy=='reinforce': habit[rows,a]+=.18*(2-habit[rows,a])
        # Illustrative independent integrity stock, no impact on policy or payoffs.
        H=np.clip(H+.10*np.maximum(U[t],0)*(1-H)-.10*np.maximum(-U[t],0)*H-.003*H,0,1);h[t]=H
    return U,h,bad,abst
summary={}; series={}; raw={}
for condition,reverse in [('reversal',True),('stationary',False)]:
    summary[condition]={}; raw[condition]={}; series[condition]={}
    for policy in policies:
        U,H,B,A=run(policy,reverse); raw[condition][policy]=U.mean(0)
        summary[condition][policy]={key:dict(utility=float(U[l:r].mean()),integrity=float(H[l:r].mean()),harmful=float(B[l:r].mean()),abstain=float(A[l:r].mean())) for key,(l,r) in windows.items()}
        series[condition][policy]=dict(utility=U.mean(1).tolist(),integrity=H.mean(1).tolist(),harmful=B.mean(1).tolist())
# Paired uncertainty across independent environments, not across autocorrelated time steps.
b=np.random.default_rng(530); paired={}
for cond in raw:
    paired[cond]={}
    for baseline in ['fixed','reinforce','no_explore','scrambled']:
        d=raw[cond]['correct']-raw[cond][baseline]; bs=d[b.integers(0,N,(4000,N))].mean(1)
        paired[cond][baseline]=dict(mean=float(d.mean()),CI95=np.quantile(bs,[.025,.975]).tolist())
res=dict(seed=53,replicates=N,steps=T,reversal_step=flip,frequencies=freq.tolist(),relative_gain=gain.tolist(),oscillator_check_max_relative_error=float(np.max(abs(p-analytic)/analytic)),learning_rate=.18,exploration=.12,noise_sd=.12,summary=summary,paired_bootstrap=paired,series=series)
(OUT/'circumpunct_corrigibility_53_results.json').write_text(json.dumps(res,indent=2))
fig,ax=plt.subplots(1,2,figsize=(12,4.4),layout='constrained')
for name in ['fixed','reinforce','correct','no_explore','scrambled','oracle']:
    for a,k in zip(ax,['utility','integrity']):
        v=np.array(series['reversal'][name][k]); a.plot(np.arange(T).reshape(-1,10).mean(1),v.reshape(-1,10).mean(1),label=name)
for a,k in zip(ax,['Mean utility per opportunity','Mean integrity stock']):
    a.axvline(flip,color='gray',ls='--');a.set(xlabel='Opportunity',ylabel=k);a.grid(alpha=.2)
ax[0].legend(fontsize=8);fig.suptitle('Experiment 53 | Resonance and outcome-based correction (256 paired environments)')
fig.savefig(OUT/'circumpunct_corrigibility_53.png',dpi=160)
print('gain',gain)
for cond in summary:
    print(cond)
    for name in policies:
        print(name, [(k,round(summary[cond][name][k]['utility'],3),round(summary[cond][name][k]['integrity'],3),round(summary[cond][name][k]['harmful'],3),round(summary[cond][name][k]['abstain'],3)) for k in ['pre','shock','late','all']])
print('paired',paired)
