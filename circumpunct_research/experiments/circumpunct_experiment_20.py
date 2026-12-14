#!/usr/bin/env python3
"""Circumpunct Experiment 20: Counterfactual local functional probes.

Run: OPENBLAS_NUM_THREADS=1 python circumpunct_experiment_20.py
Requires circumpunct_experiment_17.py and circumpunct_experiment_19.py
plus numpy, scipy, networkx, scikit-learn, matplotlib.

Exploratory experiment in synthetic Kuramoto oscillator networks. Unlike an
oracle intervention, probes use endpoint responses only. Resource transfers
between edges preserve total active coupling in each counterfactual. The
probe uses a frozen-Jacobian local linear-response approximation, not an exact
nonlinear experiment. The probe's end states are not inserted into the network.

Predeclared arms, 32 heldout seeds 700:732, two environment shocks.
Different seeds than earlier exp 19 (400:432); parameters from exp 19 are held.
"""
from pathlib import Path
import argparse, csv, json, zipfile, time
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import adjusted_rand_score
import circumpunct_experiment_19 as old

OUT=Path(__file__).resolve().parent
N=old.N; DT=old.DT; K=old.K; BASE=old.BASE
TRI=old.TRI
FAST_MIX=old.FAST_MIX; SLOW_MIX=old.SLOW_MIX; SHARE=old.SHARE
RATE=old.RATE; TAU_S=old.TAU_S
TEST_SEEDS=list(range(700,732))
PILOT_SEEDS=[600,601,602]
SCENARIOS=('frequency_swap','frequency_drift')
ARMS=('frozen','fast','dual','strength_only','overlap','functional','functional_shuffled','functional_flat')
FOLLOW=440; PROBE=210; PROBE_STEPS=32; PROBE_EPS=0.18; PULSE=0.25
EPS=1e-12


def functional_scores(s):
    """Empirical local differential-pulse recovery improvement per budgeted edge.

    Each (i,j) edge conducts a local counterfactual pulse (i+δ,j-δ).
    Effect of adding epsilon active strength to i-j is compared against
    subtracting epsilon/2 from each endpoint's other incident links in
    proportion to their existing strength. No global community labels or
    measured global objectives are available to this function.

    Endpoint-only response is computed from a frozen Jacobian of the
    Kuramoto field. This is a LOCAL-LINEAR approximation to actual pulses.
    """
    i,j=TRI; E=len(i)
    a=np.maximum(s.W-BASE,0.); np.fill_diagonal(a,0.)
    wplus=np.broadcast_to(s.W,(E,N,N)).copy()
    for e,(u,v) in enumerate(zip(i,j)):
        inc=a[u].copy();inc[[u,v]]=0
        jnc=a[v].copy();jnc[[u,v]]=0
        # Each endpoint contributes half the added edge capacity, global budget fixed.
        if inc.sum()<PROBE_EPS/2 or jnc.sum()<PROBE_EPS/2:
            raise RuntimeError('Not enough capacity for matched counterfactual transfer')
        remove_u=(PROBE_EPS/2)*inc/inc.sum();remove_v=(PROBE_EPS/2)*jnc/jnc.sum()
        wplus[e,u,:]-=remove_u;wplus[e,:,u]-=remove_u
        wplus[e,v,:]-=remove_v;wplus[e,:,v]-=remove_v
        wplus[e,u,v]+=PROBE_EPS;wplus[e,v,u]+=PROBE_EPS
    np.einsum('eii->ei',wplus)[:]=0
    assert np.max(abs(wplus.sum(axis=(1,2))-s.W.sum()))<1e-8
    assert np.min(wplus)>=-1e-10

    phasecos=np.cos(s.theta[:,None]-s.theta[None,:]);np.fill_diagonal(phasecos,0)
    C=s.W*phasecos
    L=np.diag(C.sum(axis=1))-C
    CC=wplus*phasecos[None,:,:]
    Lplus=np.eye(N)[None,:,:]*CC.sum(axis=2)[:,:,None]-CC
    # Pulses are independent linear deviations for each edge.
    x=np.zeros((E,N));x[np.arange(E),i]=PULSE;x[np.arange(E),j]=-PULSE
    y=x.copy();xb=x.copy()
    # Error in endpoint states after each pulse, relative to unpulsed reference.
    e0=np.zeros(E);e1=np.zeros(E)
    scale=(K/N)*DT
    for t in range(PROBE_STEPS):
        xb=xb-scale*(xb@L.T)
        y=y-scale*np.einsum('eij,ej->ei',Lplus,y,optimize=True)
        e0+=xb[np.arange(E),i]**2+xb[np.arange(E),j]**2
        e1+=y[np.arange(E),i]**2+y[np.arange(E),j]**2
    gain=(e0-e1)/np.maximum(e0,EPS)
    # Measure can be negative if reallocating a link harms endpoint recovery.
    ranks=np.argsort(np.argsort(gain)).astype(float)/(E-1)
    raw_rank=np.zeros((N,N));raw_rank[TRI]=ranks;raw_rank[(j,i)]=ranks
    return gain,raw_rank,dict(gain_p5=float(np.percentile(gain,5)),gain_median=float(np.median(gain)),
                               gain_p95=float(np.percentile(gain,95)),
                               gain_positive_fraction=float(np.mean(gain>0)),
                               gain_corr_oldstrength=float(np.corrcoef(gain,a[TRI])[0,1]))


def create(seed,scenario):
    s,labels=old.create(seed,scenario)
    # Equal frozen stabilization after persistent environmental shock.
    for k in range(45): old.step(s,'frozen')
    gain,ranks,diagnostic=functional_scores(s)
    a=np.maximum(s.W-BASE,0);np.fill_diagonal(a,0)
    B=a.sum(axis=1)
    raw_func=a*(0.05+ranks**2)
    flat_func=0.02*a+(a.mean()*ranks**2)
    random=np.random.default_rng(98000+seed+(0 if scenario=='frequency_swap' else 1000)).permutation(ranks[TRI])
    shuff=np.zeros((N,N));shuff[TRI]=random;shuff[(TRI[1],TRI[0])]=random
    raw_shuffle=a*(.05+shuff**2)
    f_func=old.rowalloc(raw_func,B)
    f_shuff=old.rowalloc(raw_shuffle,B)
    f_flat=old.rowalloc(flat_func,B)
    original=old.initial(seed)  # original weights and two-hop proxy were computed before shock
    # Recompute 2-hop proxy at current weights to prevent stale-information advantage.
    sim=old.local_overlap(a);bridge=a*(.05+(1-sim)**2)
    f_overlap=old.rowalloc(bridge,B)
    static={'functional':f_func,'functional_shuffled':f_shuff,'functional_flat':f_flat,
            'overlap':f_overlap,'strength_only':old.rowalloc(a,B)}
    # initial W for all arms is now warmed frozen W0, and fixed resource budget B.
    s.W0=s.W.copy();s.mem=a.copy();s.row_budgets=B.copy()
    return s, labels,static,diagnostic,ranks, gain


def step(s,arm,targets):
    d=s.theta[None,:]-s.theta[:,None];cos=np.cos(d)
    s.theta=(s.theta+DT*(s.omega+(K/N)*(s.W*np.sin(d)).sum(axis=1))+np.pi)%(2*np.pi)-np.pi
    s.H+=DT*(cos-s.H)/old.TAU_S if False else DT*(cos-s.H)/3.5
    s.H=(s.H+s.H.T)*.5;np.fill_diagonal(s.H,0)
    if arm=='frozen':return
    fast=old.rowalloc(np.maximum(s.H,0)**2+.001,s.row_budgets)
    s.mem+=DT*(fast-s.mem)/TAU_S
    if arm=='fast':T=fast
    elif arm=='dual':T=FAST_MIX*fast+(1-FAST_MIX)*s.mem
    else:T=FAST_MIX*fast+SLOW_MIX*s.mem+SHARE*targets[arm]
    target=old.effective_weights(T)
    s.W+=DT*RATE*(target-s.W);np.fill_diagonal(s.W,0)


def run_one(seed,scenario,arm,trace=False):
    base,labels,targets,diag,ranks,gain=create_cached(seed,scenario)
    s=old.clone(base)
    samples=[];history=[]
    for it in range(FOLLOW):
        step(s,arm,targets)
        if it>=FOLLOW-120 and it%5==0:samples.append(s.theta.copy())
        if trace and it%12==0:
            a=np.maximum(s.W-BASE,0);np.fill_diagonal(a,0)
            current,_=old.memberships_active(s.W)
            lam=float(np.linalg.eigvalsh(np.diag(a.sum(axis=1))-a)[1])
            history.append((it*DT,lam,adjusted_rand_score(labels,current)))
    rec=old.score(s,labels,samples,seed,scenario,arm)
    clean=old.clone(s);kicked=old.clone(s)
    rng=np.random.default_rng(120000+seed+(0 if scenario=='frequency_swap' else 1000))
    kicked.theta=(kicked.theta+rng.normal(0,.25,N)+np.pi)%(2*np.pi)-np.pi
    initial=old.p.phase_error(kicked.theta,clean.theta)
    curve=[]
    for t in range(PROBE):
        step(clean,arm,targets);step(kicked,arm,targets)
        if (t+1)%10==0:curve.append(old.p.phase_error(kicked.theta,clean.theta)/initial)
    rec['recovery_final_ratio']=float(np.mean(curve[-5:]));rec['recovery_auc_ratio']=float(np.mean(curve))
    rec.update(diag)
    return rec,np.asarray(history),s.W.copy(),np.asarray(curve)

from functools import lru_cache
@lru_cache(maxsize=80)
def create_cached(seed,scenario):
    return create(seed,scenario)

def write_csv(path,rows):
    with (OUT/path).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys()));w.writeheader();w.writerows(rows)

def bootstrap_ci(differences,bootstrap_seed=101):
    v=np.asarray(differences,dtype=float);rng=np.random.default_rng(bootstrap_seed)
    b=np.mean(v[rng.integers(0,len(v),(3000,len(v)))],axis=1)
    return float(np.mean(v)),float(np.percentile(b,2.5)),float(np.percentile(b,97.5))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--pilot',action='store_true')
    args=ap.parse_args()
    if args.pilot:
        for seed in PILOT_SEEDS:
            for sc in SCENARIOS:
                s,lab,t,info,ranks,gain=create_cached(seed,sc)
                print('pilot',seed,sc,json.dumps(info), 'budget target errors',
                      {k:round(float((v.sum()/2)-s.row_budgets.sum()/2),8) for k,v in t.items()},flush=True)
        return
    began=time.time();rows=[];example={};traces={};curves={};diags=[]
    for seed in TEST_SEEDS:
        for scenario in SCENARIOS:
            base,labels,target,diag,ranks,gain=create_cached(seed,scenario)
            diags.append(dict(seed=seed,scenario=scenario,**diag))
            for arm in ARMS:
                trace=(seed==TEST_SEEDS[0] and scenario==SCENARIOS[0])
                rec,ts,W,cv=run_one(seed,scenario,arm,trace)
                rows.append(rec)
                if trace:example[arm]=W;traces[arm]=ts;curves[arm]=cv
        if (seed-TEST_SEEDS[0]+1)%8==0:print('seeds',seed-TEST_SEEDS[0]+1,'/',len(TEST_SEEDS),'elapsed',round(time.time()-began,1),flush=True)
    write_csv('circumpunct_experiment_20_trials.csv',rows)
    write_csv('circumpunct_experiment_20_probe_diagnostics.csv',diags)
    metrics=['modularity','group_retention','active_lambda2','within_phase_coherence','cross_budget_share','recovery_final_ratio','recovery_auc_ratio','active_budget','budget_delta']
    summary=[]
    for scenario in SCENARIOS:
        for arm in ARMS:
            subset=[r for r in rows if r['scenario']==scenario and r['arm']==arm]
            summary.append(dict(scenario=scenario,arm=arm,n=len(subset),**{f'median_{m}':float(np.median([r[m] for r in subset])) for m in metrics}))
    write_csv('circumpunct_experiment_20_summary.csv',summary)
    per={(r['seed'],r['scenario'],r['arm']):r for r in rows};comp=[]
    for scenario in SCENARIOS:
        for ref in ['overlap','strength_only','functional_shuffled','frozen','dual','fast']:
            this=[per[s,scenario,'functional'] for s in TEST_SEEDS]
            other=[per[s,scenario,ref] for s in TEST_SEEDS]
            three=sum(int(a['modularity']>b['modularity'] and a['active_lambda2']>b['active_lambda2'] and a['recovery_final_ratio']<b['recovery_final_ratio']) for a,b in zip(this,other))
            for m in ['modularity','group_retention','active_lambda2','recovery_final_ratio']:
                val,low,hi=bootstrap_ci([a[m]-b[m] for a,b in zip(this,other)],bootstrap_seed=133+len(comp))
                comp.append(dict(scenario=scenario,comparison='functional_minus_'+ref,metric=m,mean_difference=val,ci_95_low=low,ci_95_high=hi,three_way_wins=three,n=len(TEST_SEEDS)))
    write_csv('circumpunct_experiment_20_paired.csv',comp)
    labels={'frozen':'Frozen','fast':'Fast','dual':'Fast + slow','strength_only':'Old strength',
            'overlap':'2-hop overlap','functional':'Local pulse test','functional_shuffled':'Shuffled pulses','functional_flat':'Flat pulse prior'}
    fig,axs=plt.subplots(2,4,figsize=(17,8.5),constrained_layout=True)
    for ri,scenario in enumerate(SCENARIOS):
        for ax,m,lab in zip(axs[ri],['modularity','group_retention','active_lambda2','recovery_final_ratio'],
                            ['Modularity (↑)','Old group retention / ARI (↑)','Absolute active connectivity (↑)','Recovery residual (↓)']):
            vv=[[r[m] for r in rows if r['scenario']==scenario and r['arm']==arm] for arm in ARMS]
            ax.boxplot(vv,showfliers=False)
            ax.set_xticks(range(1,len(ARMS)+1));ax.set_xticklabels([labels[a] for a in ARMS],rotation=47,ha='right',fontsize=8)
            ax.set_title(f'{scenario.replace("_"," ")}: {lab}',fontsize=10);ax.grid(axis='y',alpha=.20)
    fig.suptitle('Experiment 20 | 32 independent network seeds × 2 shocks × 8 controllers')
    fig.savefig(OUT/'circumpunct_experiment_20_comparison.png',dpi=160);plt.close(fig)
    fig,axs=plt.subplots(2,4,figsize=(14,7),constrained_layout=True)
    for ax,arm in zip(axs.flat,ARMS):
        im=ax.imshow(example[arm],vmin=BASE,vmax=max(v.max() for v in example.values()),origin='lower')
        ax.set_title(labels[arm],fontsize=10);ax.set_xticks([]);ax.set_yticks([])
    fig.colorbar(im,ax=axs.ravel().tolist(),fraction=.025,pad=.01,label='Physical coupling')
    fig.suptitle('Network matrices after matched frequency-swap disturbance (example seed 700)')
    fig.savefig(OUT/'circumpunct_experiment_20_networks.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(1,3,figsize=(14.8,4.2),constrained_layout=True)
    for arm in ARMS:
        t=traces[arm]
        ax[0].plot(t[:,0],t[:,1],label=labels[arm])
        ax[1].plot(t[:,0],t[:,2],label=labels[arm])
        ax[2].plot(np.arange(1,len(curves[arm])+1)*DT*10,curves[arm],label=labels[arm])
    ax[0].set_title('Active global coupling');ax[1].set_title('Old community persistence');ax[2].set_title('Response to independent phase kick')
    for x in ax:x.set_xlabel('Model time');x.grid(alpha=.2)
    ax[2].legend(fontsize=7)
    fig.savefig(OUT/'circumpunct_experiment_20_dynamics.png',dpi=160);plt.close(fig)
    maxbudget=max(abs(r['budget_delta']) for r in rows)
    print('RESULT SUMMARY',json.dumps(summary,indent=2),flush=True)
    print('budget max error',maxbudget,'elapsed',time.time()-began,flush=True)
    return summary,comp,diags,maxbudget

if __name__=='__main__':main()
