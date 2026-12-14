#!/usr/bin/env python3
"""Circumpunct Experiment 17: fast adaptation and slow structural memory.

Synthetic Kuramoto network; no physical measurements. Reproducible and auditable.
Pilot seeds 100..107; fixed held-out seeds 200..235. Parameters selected
on pilot only (alpha=.4,tau_s=35) using median of a prespecified
three-metric log-score against fast adaptation. All held-out arms have
identical initial conditions and (within floating point error) exactly
identical total connection-weight budgets at each time step.

Requirements: numpy scipy networkx scikit-learn matplotlib
Run: OPENBLAS_NUM_THREADS=1 python circumpunct_experiment_17.py
"""
from pathlib import Path
from dataclasses import dataclass
from functools import lru_cache
import csv, json, time, math
import numpy as np
import networkx as nx
from sklearn.metrics import adjusted_rand_score
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path(__file__).resolve().parent
N=24; DT=.07; K=5.; BASE=.035; TAU_H=3.5
FORMATION=700; FOLLOW=600; PROBE=260
FAST_RATE=1.1; SLOW_RATE=0.30
MIX=.40; TAU_S=35.
CALIBRATION=list(range(100,108)); TEST=list(range(200,236))
ARMS=['frozen','fast','slowed_fast','slow','dual','scrambled_dual']
TRI=np.triu_indices(N,1)

@dataclass
class State:
    theta: np.ndarray
    omega: np.ndarray
    W: np.ndarray
    H: np.ndarray
    memory: np.ndarray
    budget: float

def init_state(seed):
    rng=np.random.default_rng(seed)
    omega=rng.uniform(-1.8,1.8,N)
    theta=rng.uniform(-np.pi,np.pi,N)
    W=np.full((N,N),.045)+rng.uniform(0,.02,(N,N))
    W=(W+W.T)/2;np.fill_diagonal(W,0)
    H=np.zeros((N,N))
    return State(theta,omega,W,H,H.copy(),0.)

def clone(s):
    return State(s.theta.copy(),s.omega.copy(),s.W.copy(),s.H.copy(),s.memory.copy(),float(s.budget))

def formation_step(s):
    d=s.theta[None,:]-s.theta[:,None]
    c=np.cos(d)
    s.theta=(s.theta+DT*(s.omega+(K/N)*(s.W*np.sin(d)).sum(axis=1))+np.pi)%(2*np.pi)-np.pi
    s.H+=DT*(c-s.H)/TAU_H
    s.H=(s.H+s.H.T)/2;np.fill_diagonal(s.H,0)
    target=BASE+1.35*np.maximum(s.H,0)
    s.W+=DT*FAST_RATE*(target-s.W)
    np.clip(s.W,BASE,1.5,out=s.W);np.fill_diagonal(s.W,0)

@lru_cache(maxsize=128)
def formed(seed):
    s=init_state(seed)
    for t in range(FORMATION):formation_step(s)
    s.memory=s.W.copy()
    s.budget=float(np.maximum(0,s.W[TRI]-BASE).sum())
    return s

def frequency_shock(s):
    idx=np.argsort(s.omega);lo=idx[:4];hi=idx[-4:]
    new=s.omega.copy()
    new[lo]=s.omega[hi];new[hi]=s.omega[lo]
    s.omega=new

def step(s,arm,alpha=MIX,tau_s=TAU_S):
    d=s.theta[None,:]-s.theta[:,None]
    cos=np.cos(d)
    s.theta=(s.theta+DT*(s.omega+(K/N)*(s.W*np.sin(d)).sum(axis=1))+np.pi)%(2*np.pi)-np.pi
    s.H+=DT*(cos-s.H)/TAU_H
    s.H=(s.H+s.H.T)*.5;np.fill_diagonal(s.H,0)
    # The fast path redistributes a fixed budget using phase agreement.
    rel=np.maximum(s.H[TRI],0.)**2+.001
    rel=rel/rel.sum()*s.budget
    fast=np.zeros((N,N));fast[TRI]=BASE+rel
    fast[(TRI[1],TRI[0])]=BASE+rel
    # Structural memory is the slow low-pass of the fast target, not an extra input resource.
    s.memory+=DT*(fast-s.memory)/tau_s
    s.memory=(s.memory+s.memory.T)*.5;np.fill_diagonal(s.memory,0)
    if arm=='frozen':return
    elif arm=='fast':target=fast;rate=FAST_RATE
    elif arm=='slowed_fast':target=fast;rate=SLOW_RATE
    elif arm=='slow':target=s.memory;rate=FAST_RATE
    elif arm in ('dual','scrambled_dual'):
        target=alpha*fast+(1-alpha)*s.memory;rate=FAST_RATE
    else:raise ValueError(arm)
    s.W+=DT*rate*(target-s.W)
    s.W=(s.W+s.W.T)*.5;np.fill_diagonal(s.W,0)

def memberships(W):
    communities=nx.community.louvain_communities(nx.from_numpy_array(W),weight='weight',seed=0)
    labels=np.zeros(N,int)
    for j,grp in enumerate(communities):labels[list(grp)]=j
    return labels,communities

def phase_error(a,b):
    d=np.angle(np.exp(1j*(a-b)))
    offset=np.angle(np.exp(1j*d).mean())
    return float(np.sqrt(np.mean(np.angle(np.exp(1j*(d-offset)))**2)))

def network_score(s,original_labels,samples):
    W=s.W
    labels,comm=memberships(W)
    Q=float(nx.community.modularity(nx.from_numpy_array(W),comm,weight='weight'))
    eig=np.linalg.eigvalsh(np.diag(W.sum(axis=1))-W)
    active=float(eig[1]-N*BASE)
    norm=float(np.linalg.norm(W[TRI],ord=1))
    # Absolute post-shock phase agreement along strong physical connections.
    complex_samples=np.exp(1j*samples)
    cs=np.abs((complex_samples[:,:,None]*np.conj(complex_samples[:,None,:])).mean(axis=0))
    strong=np.triu(W>.35,1)
    strong_coh=float(cs[strong].mean()) if strong.any() else float('nan')
    return dict(modularity=Q,active_lambda2=active,ARI_formation=float(adjusted_rand_score(original_labels,labels)),
                groups=len(comm),mean_weight=float(W[TRI].mean()),budget=float(np.maximum(0,W[TRI]-BASE).sum()),
                strong_edges=int(strong.sum()),strong_phase_coherence=strong_coh)

def run_one(seed,arm,alpha=MIX,tau_s=TAU_S,save_trace=False):
    start=formed(seed);s=clone(start)
    labels0,_=memberships(s.W)
    if arm=='scrambled_dual':
        p=np.random.default_rng(5000+seed).permutation(N)
        s.memory=s.memory[np.ix_(p,p)].copy()
    frequency_shock(s)
    samples=[];tr=[]
    for i in range(FOLLOW):
        step(s,arm,alpha,tau_s)
        if i>=FOLLOW-100 and i%5==0:samples.append(s.theta.copy())
        if save_trace and i%10==0:
            labels,comm=memberships(s.W)
            lap=np.diag(s.W.sum(axis=1))-s.W
            tr.append((i*DT, nx.community.modularity(nx.from_numpy_array(s.W),comm,weight='weight'),
                       float(np.linalg.eigvalsh(lap)[1]-N*BASE),float(adjusted_rand_score(labels0,labels))))
    rec=network_score(s,labels0,np.array(samples))
    clean=clone(s);kicked=clone(s)
    rng=np.random.default_rng(100000+seed)
    kicked.theta=(kicked.theta+rng.normal(0,.25,N)+np.pi)%(2*np.pi)-np.pi
    initial=phase_error(kicked.theta,clean.theta)
    curve=[]
    for i in range(PROBE):
        step(clean,arm,alpha,tau_s);step(kicked,arm,alpha,tau_s)
        if (i+1)%10==0:curve.append(phase_error(kicked.theta,clean.theta)/initial)
    rec.update(seed=seed,arm=arm,alpha=alpha,tau_s=tau_s,
               probe_initial_error=initial,
               probe_final_ratio=float(np.mean(curve[-5:])),
               probe_average_ratio=float(np.mean(curve)),
               budget_error=float(rec['budget']-start.budget))
    return rec, np.array(tr), s.W.copy(),np.array(curve)

def write_csv(name,rows):
    with (OUT/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

def paired_ci(a,b,measure,seed=42,repeat=3000):
    rng=np.random.default_rng(seed)
    vals=np.array([a[k][measure]-b[k][measure] for k in sorted(a)],float)
    draws=np.mean(vals[rng.integers(0,len(vals),(repeat,len(vals)))],axis=1)
    return {'mean_difference':float(vals.mean()),'ci_95_low':float(np.percentile(draws,2.5)),
            'ci_95_high':float(np.percentile(draws,97.5)),
            'median_difference':float(np.median(vals)),
            'positive_pairs':int(np.sum(vals>0)),'negative_pairs':int(np.sum(vals<0))}

def main():
    t0=time.time()
    # Pilot grid was assessed before touching the held-out seeds.
    pilot=[];controls={}
    for seed in CALIBRATION:
        rec,_,_,_=run_one(seed,'fast');controls[seed]=rec
    for a in (.2,.4,.6,.8):
        for tau in (10.,35.,70.):
            one=[]
            for seed in CALIBRATION:
                z,_,_,_=run_one(seed,'dual',alpha=a,tau_s=tau)
                f=controls[seed]
                score=(math.log((z['modularity']+.01)/(f['modularity']+.01))
                     +math.log((z['active_lambda2']+.03)/(f['active_lambda2']+.03))
                     +math.log((f['probe_final_ratio']+.05)/(z['probe_final_ratio']+.05)))
                one.append(score)
            pilot.append(dict(alpha=a,tau_s=tau,pilot_median_log_score=float(np.median(one)),
                              pilot_mean_log_score=float(np.mean(one))))
    write_csv('circumpunct_experiment_17_pilot.csv',pilot)
    # fixed according to pilot; guard against silent changing to a better-looking held-out result
    best=max(pilot,key=lambda x:x['pilot_median_log_score'])
    print('pilot best',best,flush=True)
    assert best['alpha']==MIX and best['tau_s']==TAU_S, 'Parameter choice mismatch: update the declared selection and rerun with heldout untouched'
    rows=[]; examples={};trace={};curve={}
    for seed in TEST:
        for arm in ARMS:
            rec,tr,w,cv=run_one(seed,arm,save_trace=(seed==TEST[0]))
            rows.append(rec)
            if seed==TEST[0]:
                examples[arm]=w;trace[arm]=tr;curve[arm]=cv
        if (seed-TEST[0]+1)%12==0:print('heldout seeds',seed-TEST[0]+1,'/',len(TEST),'elapsed',round(time.time()-t0,1),flush=True)
    write_csv('circumpunct_experiment_17_trials.csv',rows)
    fields=['modularity','active_lambda2','ARI_formation','strong_phase_coherence','probe_final_ratio','probe_average_ratio','mean_weight','budget','budget_error','strong_edges']
    summary=[]
    for arm in ARMS:
        sub=[r for r in rows if r['arm']==arm]
        row={'arm':arm,'n':len(sub)}
        for k in fields:
            vals=np.array([r[k] for r in sub],float)
            row['median_'+k]=float(np.nanmedian(vals));row['mean_'+k]=float(np.nanmean(vals))
        row['multi_group_65pct']=sum(r['groups']>=2 and r['strong_edges']>=4 for r in sub)
        summary.append(row)
    write_csv('circumpunct_experiment_17_summary.csv',summary)
    per={(r['arm'],r['seed']):r for r in rows}
    paired=[]
    for arm in ('fast','frozen','slowed_fast','slow','scrambled_dual'):
        byA={s:per['dual',s] for s in TEST};byB={s:per[arm,s] for s in TEST}
        for k in ['modularity','active_lambda2','ARI_formation','probe_final_ratio','strong_phase_coherence']:
            result=paired_ci(byA,byB,k,seed=111+len(paired))
            paired.append({'comparison':'dual_minus_'+arm,'metric':k,**result})
    write_csv('circumpunct_experiment_17_paired.csv',paired)
    dominance=[]
    for ref in ['fast','frozen','slowed_fast','slow','scrambled_dual']:
        wins=0
        for s in TEST:
            a=per['dual',s];b=per[ref,s]
            wins+=int(a['modularity']>b['modularity'] and a['active_lambda2']>b['active_lambda2'] and a['probe_final_ratio']<b['probe_final_ratio'])
        dominance.append({'dual_against':ref,'seeds_all_three_better':wins,'trials':len(TEST)})
    write_csv('circumpunct_experiment_17_dominance.csv',dominance)
    # Plots (matplotlib standard defaults)
    names={'frozen':'Frozen','fast':'Fast-only','slowed_fast':'Slow update','slow':'Slow-only','dual':'Dual-timescale','scrambled_dual':'Shuffled memory'}
    metrics=[('modularity','Autonomy proxy: modularity ↑'),('active_lambda2','Global coupling λ₂, baseline removed ↑'),('ARI_formation','Group retention (ARI) ↑'),('probe_final_ratio','Phase recovery error ↓')]
    fig,axes=plt.subplots(1,4,figsize=(15.6,4.3),constrained_layout=True)
    for ax,(key,label) in zip(axes,metrics):
        vals=[[r[key] for r in rows if r['arm']==arm] for arm in ARMS]
        ax.boxplot(vals,showfliers=False)
        ax.set_xticks(range(1,len(ARMS)+1))
        ax.set_xticklabels([names[a] for a in ARMS],rotation=52,ha='right',fontsize=8)
        ax.set_title(label,fontsize=10);ax.grid(alpha=.2,axis='y')
    fig.suptitle('Experiment 17: held-out paired tests, 36 seeds per arm')
    fig.savefig(OUT/'circumpunct_experiment_17_comparison.png',dpi=160)
    plt.close(fig)
    fig,axs=plt.subplots(2,3,figsize=(10.5,6.4),constrained_layout=True)
    for ax,arm in zip(axs.flat,ARMS):
        im=ax.imshow(examples[arm],vmin=BASE,vmax=max(np.max(x) for x in examples.values()),origin='lower')
        ax.set_title(names[arm]);ax.set_xticks([]);ax.set_yticks([])
    fig.colorbar(im,ax=axs.ravel().tolist(),fraction=.022,pad=.03,label='Connection strength')
    fig.suptitle('One held-out network, same pre-shock state and equal total link budget')
    fig.savefig(OUT/'circumpunct_experiment_17_networks.png',dpi=160)
    plt.close(fig)
    fig,axs=plt.subplots(3,1,figsize=(9,7.2),sharex=True,constrained_layout=True)
    for arm in ARMS:
        tr=trace[arm]
        for i in range(3):axs[i].plot(tr[:,0],tr[:,i+1],label=names[arm])
    for ax,title in zip(axs,['Modularity','Active network connectivity','Original-group retention (ARI)']):
        ax.set_ylabel(title);ax.grid(alpha=.2)
    axs[-1].set_xlabel('Time after frequency shock (model units)')
    axs[0].legend(ncol=3,fontsize=7)
    fig.savefig(OUT/'circumpunct_experiment_17_timecourse.png',dpi=160)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(8.5,4.5),constrained_layout=True)
    for arm in ARMS:
        ax.plot(np.arange(1,len(curve[arm])+1)*10*DT,curve[arm],label=names[arm])
    ax.set(xlabel='Time since phase kick (model units)',ylabel='Relative trajectory mismatch',title='Second disturbance: identical phase kick (seed 200)')
    ax.grid(alpha=.2);ax.legend(ncol=3,fontsize=8)
    fig.savefig(OUT/'circumpunct_experiment_17_recovery.png',dpi=160)
    plt.close(fig)
    # Report machine-readable manifest with fixed predicates
    payload={'experiment':'Circumpunct 17','simulation':'synthetic dimensionless adaptive oscillator network','seeds_pilot':CALIBRATION,'seeds_heldout':TEST,
             'model':{'N':N,'DT':DT,'K':K,'BASE':BASE,'FORMATION':FORMATION,'FOLLOW':FOLLOW,'PROBE':PROBE,'TAU_H':TAU_H,'alpha':MIX,'tau_s':TAU_S,'eta_fast':FAST_RATE,'eta_slow_control':SLOW_RATE},
             'pilot_winner':best,'comparison':summary,'joint_dominance':dominance,
             'criteria':'dual > comparator in modularity and active lambda2 and < comparator in probe final mismatch for same held-out seed'}
    (OUT/'circumpunct_experiment_17_manifest.json').write_text(json.dumps(payload,indent=2))
    print('summary:')
    for r in summary:print(r['arm'],{k:round(r['median_'+k],5) for k in ('modularity','active_lambda2','ARI_formation','probe_final_ratio','budget_error')},flush=True)
    print('dominance',dominance,flush=True)
    print('time seconds',round(time.time()-t0,1))
    return rows,summary,dominance,paired,pilot
if __name__=='__main__':main()
