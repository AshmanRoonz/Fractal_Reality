#!/usr/bin/env python3
"""Experiment 21: Online functional learning with an independently measured identity objective.

Requires circumpunct_experiment_17.py, circumpunct_experiment_19.py in same folder,
plus numpy, scipy, networkx, sklearn, matplotlib.
Run with OPENBLAS_NUM_THREADS=1 python circumpunct_experiment_21.py [--pilot]

Preregistered in this source before held-out evaluation: 20 held-out seeds 1300:1320,
two frequency-change scenarios, eight comparators, fixed coefficients, one additional
out-of-sample phase kick. Primary: paired triple dominance in retention, active lambda2,
and recovery for 'joint_online' vs 'functional_online' and 'strength_only'.
No label/oracle data supplied to controllers. "Identity" is local remembered coactivity
and is explicitly not an ontological identity or proof of subjective wholeness.
A counterfactual probe uses a centrally calculated Jacobian; distributed implementation
is untested. No result-dependent hyperparameter tuning.
"""
import os, time, math, json, csv, argparse, hashlib, zipfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import networkx as nx
from sklearn.metrics import adjusted_rand_score
import circumpunct_experiment_19 as base19
import circumpunct_experiment_17 as base17

OUT=Path(__file__).resolve().parent
N=base19.N; DT=base19.DT; K=base19.K; BASE=base19.BASE
TRI=base19.TRI
E=len(TRI[0]); EU,EV=TRI
SEEDS=tuple(range(1300,1320))
PILOT_SEEDS=(1290,1291,1292)
SCENARIOS=('frequency_swap','frequency_drift')
ARMS=('frozen','fast','strength_only','overlap','functional_fixed',
      'functional_online','identity_only','joint_online','joint_shuffled')
FOLLOW=420; RECOVERY=210; UPDATE_INTERVAL=42
PROBE_BATCH=54; PROBE_HORIZON=10; PROBE_PULSE=.25; PROBE_EDGE_DELTA=.18
PROBE_LEARN=.38
MIX_FAST=.40; MIX_SLOW=.35; MIX_PROTECT=.25; TAU_S=35.; RATE=1.1; TAU_H=3.5
IDENTITY_SHARE=.5
EPS=1.e-12

@dataclass
class State:
    theta:np.ndarray
    omega:np.ndarray
    W:np.ndarray
    H:np.ndarray
    mem:np.ndarray
    budgets:np.ndarray
    W0:np.ndarray
    initial_identity:np.ndarray
    shuffled_identity:np.ndarray
    original_active:np.ndarray
    rank:np.ndarray
    fixed_rank:np.ndarray
    overlap:np.ndarray
    formed_labels:np.ndarray
    t:int

def copy_state(s):
    return State(*(v.copy() if isinstance(v,np.ndarray) else v for v in vars(s).values()))

def sym_pair(vals):
    mat=np.zeros((N,N),float)
    mat[EU,EV]=vals;mat[EV,EU]=vals
    return mat

def allocate(raw,B):
    return base19.rowalloc(raw,B)

def to_target(raw,B):
    return base19.effective_weights(allocate(raw,B))

def active(W):
    a=np.maximum(W-BASE,0.)
    np.fill_diagonal(a,0.)
    return a

def initial_rank(s):
    # A common cold-start, based on original connection strength, not the groups.
    # The same randomized initialization is supplied to both functional arms.
    a=s.original_active[TRI]
    return sym_pair((np.argsort(np.argsort(a,kind='mergesort'),kind='mergesort')+.5)/E)

@lru_cache(maxsize=44)
def start(seed,scenario):
    s,lab=base19.create(seed,scenario)
    # A fixed post-shock interval is applied identically to all controllers.
    for _ in range(45):base19.step(s,'frozen')
    W0=s.W.copy();a=active(W0)
    # Existing phase coactivity, measured by each link BEFORE the shock, is an
    # observer-independent node-pair memory, not supplied community labels.
    prest=base17.formed(seed)
    phi0=np.maximum(prest.H,0.)**2
    identity=phi0.copy();np.fill_diagonal(identity,0)
    rng=np.random.default_rng(21000+seed+(0 if scenario=='frequency_swap' else 5000))
    shuffled=sym_pair(rng.permutation(identity[TRI]))
    overlap=base19.local_overlap(a)
    rank=sym_pair((np.argsort(np.argsort(a[TRI],kind='mergesort'),kind='mergesort')+.5)/E)
    ss=State(s.theta.copy(),s.omega.copy(),W0.copy(),s.H.copy(),a.copy(),a.sum(axis=1),
             W0,identity,shuffled,a,rank.copy(),rank.copy(),overlap,lab.copy(),0)
    # A full, one-time local response probe is the common functional baseline.
    # Online arms refresh these actual measured scores; functional_fixed retains them.
    initial_gains=local_probe_scores(ss,np.arange(E))
    measured_rank=(np.argsort(np.argsort(initial_gains,kind='mergesort'),kind='mergesort')+.5)/E
    ss.rank=sym_pair(measured_rank)
    ss.fixed_rank=ss.rank.copy()
    return ss

def local_probe_scores(s,indices):
    """Resource-neutral change of edge strength, score only endpoint pulse recovery.
    Other incident edges at each endpoint pay for added edge. Full-network Jacobian
    simulates propagation, so this is not demonstrably a fully decentralized probe.
    """
    i=EU[indices];j=EV[indices];M=len(indices)
    a=active(s.W)
    aug=np.broadcast_to(s.W,(M,N,N)).copy()
    for r,(u,v) in enumerate(zip(i,j)):
        inc=a[u].copy();inc[[u,v]]=0.
        jnc=a[v].copy();jnc[[u,v]]=0.
        if inc.sum()<PROBE_EDGE_DELTA/2 or jnc.sum()<PROBE_EDGE_DELTA/2:
            continue
        ru=.5*PROBE_EDGE_DELTA*inc/inc.sum()
        rv=.5*PROBE_EDGE_DELTA*jnc/jnc.sum()
        aug[r,u,:]-=ru;aug[r,:,u]-=ru
        aug[r,v,:]-=rv;aug[r,:,v]-=rv
        aug[r,u,v]+=PROBE_EDGE_DELTA;aug[r,v,u]+=PROBE_EDGE_DELTA
    # computational guardrails
    if not np.allclose(aug.sum(axis=(1,2)),s.W.sum(),atol=2e-7):
        raise AssertionError('Probe violated total coupling budget')
    if aug.min() < -1e-8:
        raise AssertionError('Probe introduced negative connection')
    c=np.cos(s.theta[:,None]-s.theta[None,:]);np.fill_diagonal(c,0)
    C=s.W*c
    L=np.diag(C.sum(axis=1))-C
    CP=aug*c[None,:,:]
    LP=np.eye(N)[None,:,:]*CP.sum(axis=2)[:,:,None]-CP
    pulse=np.zeros((M,N));pulse[np.arange(M),i]=PROBE_PULSE;pulse[np.arange(M),j]=-PROBE_PULSE
    x=pulse.copy();y=pulse.copy();e_old=np.zeros(M);e_new=np.zeros(M)
    dt=(K/N)*DT
    for _ in range(PROBE_HORIZON):
        x-=dt*(x@L.T)
        y-=dt*np.einsum('mij,mj->mi',LP,y,optimize=True)
        e_old+=x[np.arange(M),i]**2+x[np.arange(M),j]**2
        e_new+=y[np.arange(M),i]**2+y[np.arange(M),j]**2
    return (e_old-e_new)/np.maximum(e_old,EPS)

def refresh(s,seed,scenario):
    """Batch of 54 edge probes, 1 in ~5 candidate edges per update, deterministic.
    Both online learning policies sample same edge IDs at each update time.
    """
    epoch=s.t//UPDATE_INTERVAL
    rng=np.random.default_rng(seed*10000+epoch+(100000 if scenario=='frequency_drift' else 0))
    idx=rng.choice(E,PROBE_BATCH,replace=False)
    gain=local_probe_scores(s,idx)
    order=(np.argsort(np.argsort(gain,kind='mergesort'),kind='mergesort')+.5)/len(idx)
    ranks=s.rank[TRI].copy()
    ranks[idx]=(1-PROBE_LEARN)*ranks[idx]+PROBE_LEARN*order
    s.rank=sym_pair(ranks)
    return dict(gain_mean=float(gain.mean()),positive_fraction=float(np.mean(gain>0)),rank_delta=float(np.mean(np.abs(order-ranks[idx]))))

def protection(s,arm):
    a=s.original_active
    i=s.initial_identity
    # Identity maintenance is continuously informed by recent pair coactivity,
    # while always anchored to pre-shock connection-specific learned association.
    online_identity=i*(0.70+0.30*np.maximum(s.H,0))
    if arm=='strength_only':raw=a
    elif arm=='overlap':raw=a*(.05+(1-s.overlap)**2)
    elif arm=='identity_only':raw=a*(.05+online_identity**2)
    elif arm in ('functional_fixed','functional_online'):
        rank=s.fixed_rank if arm=='functional_fixed' else s.rank
        raw=a*(.05+rank**2)
    elif arm=='joint_online':
        raw=a*(.05+IDENTITY_SHARE*online_identity**2+(1-IDENTITY_SHARE)*s.rank**2)
    elif arm=='joint_shuffled':
        shuffled=s.shuffled_identity*(.70+.30*np.maximum(s.H,0))
        raw=a*(.05+IDENTITY_SHARE*shuffled**2+(1-IDENTITY_SHARE)*s.rank**2)
    else:raise ValueError(arm)
    return allocate(raw,s.budgets)

def step(s,arm,seed,scenario):
    if arm in ('functional_online','joint_online','joint_shuffled') and s.t%UPDATE_INTERVAL==0:
        refresh(s,seed,scenario)
    d=s.theta[None,:]-s.theta[:,None]
    s.theta=(s.theta+DT*(s.omega+(K/N)*(s.W*np.sin(d)).sum(axis=1))+np.pi)%(2*np.pi)-np.pi
    s.H+=DT*(np.cos(d)-s.H)/TAU_H
    s.H=(s.H+s.H.T)*.5;np.fill_diagonal(s.H,0)
    if arm!='frozen':
        fast=allocate(np.maximum(s.H,0)**2+.001,s.budgets)
        s.mem+=DT*(fast-s.mem)/TAU_S
        if arm=='fast':target=base19.effective_weights(fast)
        else:target=base19.effective_weights(MIX_FAST*fast+MIX_SLOW*s.mem+MIX_PROTECT*protection(s,arm))
        s.W+=DT*RATE*(target-s.W)
        np.fill_diagonal(s.W,0)
    s.t+=1

def measures(s,orig,history):
    A=active(s.W)
    communities=nx.community.louvain_communities(nx.from_numpy_array(A),weight='weight',seed=0)
    current=np.zeros(N,dtype=int)
    for ind,part in enumerate(communities):current[list(part)]=ind
    Q=float(nx.community.modularity(nx.from_numpy_array(A),communities,weight='weight'))
    lam=float(max(0,np.linalg.eigvalsh(np.diag(A.sum(axis=1))-A)[1]))
    z=np.exp(1j*np.array(history))
    coherence=np.abs(np.mean(z[:,:,None]*np.conj(z[:,None,:]),axis=0))
    same=(orig[:,None]==orig[None,:]) & ~np.eye(N,dtype=bool)
    distinct=(orig[:,None]!=orig[None,:])
    return dict(modularity=Q,group_retention=float(adjusted_rand_score(orig,current)),groups=len(communities),
                active_lambda2=lam,within_coherence=float(coherence[same].mean()),
                between_coherence=float(coherence[distinct].mean()),
                cross_weight_fraction=float(A[distinct].sum()/max(A.sum(),EPS)),
                active_budget=float(A[TRI].sum()),
                budget_error=float(A[TRI].sum()-s.original_active[TRI].sum()),
                rank_dispersion=float(np.std(s.rank[TRI])))

def run(seed,scenario,arm,trace=False):
    s=copy_state(start(seed,scenario))
    orig=s.formed_labels.copy()
    history=[];series=[];rank_start=s.rank.copy()
    for t in range(FOLLOW):
        step(s,arm,seed,scenario)
        if t>=FOLLOW-120 and t%5==0:history.append(s.theta.copy())
        if trace and t%21==0:
            A=active(s.W);lap=np.diag(A.sum(axis=1))-A
            series.append((t*DT,float(np.linalg.eigvalsh(lap)[1]),float(np.linalg.norm(s.rank-rank_start))))
    rec=measures(s,orig,history)
    clean=copy_state(s);kick=copy_state(s)
    rng=np.random.default_rng(510000+seed+(0 if scenario=='frequency_swap' else 7000))
    kick.theta=(kick.theta+rng.normal(0,.25,N)+np.pi)%(2*np.pi)-np.pi
    e0=base17.phase_error(kick.theta,clean.theta)
    ratios=[]
    for it in range(RECOVERY):
        step(clean,arm,seed,scenario)
        step(kick,arm,seed,scenario)
        if (it+1)%10==0:ratios.append(base17.phase_error(kick.theta,clean.theta)/max(e0,EPS))
    rec.update(seed=seed,scenario=scenario,arm=arm,
               recovery_final=float(np.mean(ratios[-5:])),recovery_auc=float(np.mean(ratios)),
               rank_learning=float(np.mean(abs(s.rank[TRI]-rank_start[TRI]))))
    return rec,np.array(series),s.W.copy(),np.array(ratios)

def write_rows(filename,rows):
    with (OUT/filename).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def paired_stats(xs,bs,key,seed):
    xs=np.asarray(xs);bs=np.asarray(bs)
    d=xs-bs
    rng=np.random.default_rng(seed)
    draws=np.mean(d[rng.integers(0,len(d),(4000,len(d)))],axis=1)
    return dict(metric=key,n=len(d),mean_delta=float(np.mean(d)),median_delta=float(np.median(d)),
                ci_low=float(np.quantile(draws,.025)),ci_high=float(np.quantile(draws,.975)),
                wins=int(np.sum(d>0)))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--pilot',action='store_true');args=parser.parse_args()
    seeds=PILOT_SEEDS if args.pilot else SEEDS
    begin=time.time();rows=[];plots={};traces={};curves={}
    for ss,seed in enumerate(seeds):
        for sc in SCENARIOS:
            for arm in ARMS:
                trace=not args.pilot and seed==seeds[0] and sc==SCENARIOS[0]
                r,t,W,c=run(seed,sc,arm,trace)
                rows.append(r)
                if trace:plots[arm]=W;traces[arm]=t;curves[arm]=c
        if (ss+1)%4==0 or args.pilot:
            print('progress',ss+1,'/',len(seeds),'sec',round(time.time()-begin,1),flush=True)
    if args.pilot:
        print('PILOT',json.dumps([{k:r[k] for k in ('seed','scenario','arm','modularity','group_retention','active_lambda2','recovery_final','budget_error')} for r in rows],indent=1))
        return
    write_rows('circumpunct_experiment_21_trials.csv',rows)
    metrics=('modularity','group_retention','active_lambda2','within_coherence','between_coherence','cross_weight_fraction','recovery_final','recovery_auc','active_budget','budget_error','rank_learning')
    summary=[]
    for sc in SCENARIOS:
        for arm in ARMS:
            data=[r for r in rows if r['scenario']==sc and r['arm']==arm]
            summary.append(dict(scenario=sc,arm=arm,n=len(data),**{'median_'+key:float(np.median([r[key] for r in data])) for key in metrics}))
    write_rows('circumpunct_experiment_21_summary.csv',summary)
    per={(r['scenario'],r['seed'],r['arm']):r for r in rows}
    paired=[];dominance=[]
    for scenario in SCENARIOS:
        for ref in ('functional_online','functional_fixed','identity_only','strength_only','overlap','joint_shuffled','frozen','fast'):
            a=[per[scenario,seed,'joint_online'] for seed in SEEDS]
            b=[per[scenario,seed,ref] for seed in SEEDS]
            jointwins=sum(x['group_retention']>y['group_retention'] and x['active_lambda2']>y['active_lambda2'] and x['recovery_final']<y['recovery_final'] for x,y in zip(a,b))
            dominance.append(dict(scenario=scenario,comparison='joint_online_vs_'+ref,n=len(SEEDS),strict_three_way_wins=jointwins,
                                  both_identity_and_connectivity=sum(x['group_retention']>y['group_retention'] and x['active_lambda2']>y['active_lambda2'] for x,y in zip(a,b))))
            for key in ('group_retention','modularity','active_lambda2','recovery_final','within_coherence'):
                paired.append(dict(scenario=scenario,comparison='joint_online_minus_'+ref,
                                   **paired_stats([r[key] for r in a],[r[key] for r in b],key,seed=3100+len(paired))))
    write_rows('circumpunct_experiment_21_paired.csv',paired)
    write_rows('circumpunct_experiment_21_dominance.csv',dominance)
    fig,axes=plt.subplots(2,4,figsize=(16.5,8.5),constrained_layout=True)
    labels={'frozen':'Frozen','fast':'Fast','strength_only':'Old strength','overlap':'2-hop shape',
            'functional_fixed':'Single probe','functional_online':'Online function','identity_only':'Old coactivity',
            'joint_online':'Joint learning','joint_shuffled':'Joint shuffled'}
    for ri,sc in enumerate(SCENARIOS):
        for ax,key,title in zip(axes[ri],('group_retention','modularity','active_lambda2','recovery_final'),
                         ('Original-group retention ↑','Network modularity ↑','Active connectivity λ₂ ↑','Kick recovery residual ↓')):
            ax.boxplot([[r[key] for r in rows if r['scenario']==sc and r['arm']==arm] for arm in ARMS],showfliers=False)
            ax.set_xticks(range(1,len(ARMS)+1));ax.set_xticklabels([labels[a] for a in ARMS],rotation=50,ha='right',fontsize=7)
            ax.set_title(sc.replace('_',' ')+' | '+title,fontsize=9);ax.grid(axis='y',alpha=.2)
    fig.suptitle('Experiment 21 | 20 held-out seeds × 2 shocks × 9 controllers')
    fig.savefig(OUT/'circumpunct_experiment_21_comparison.png',dpi=150);plt.close(fig)
    fig,axes=plt.subplots(3,3,figsize=(11,9),constrained_layout=True)
    vmax=max(w.max() for w in plots.values())
    for ax,arm in zip(axes.flat,ARMS):
        im=ax.imshow(plots[arm],vmin=BASE,vmax=vmax,origin='lower')
        ax.set_title(labels[arm]);ax.set_xticks([]);ax.set_yticks([])
    fig.colorbar(im,ax=list(axes.flat),fraction=.02,pad=.015)
    fig.suptitle('One held-out example, matched original states and coupling budgets')
    fig.savefig(OUT/'circumpunct_experiment_21_networks.png',dpi=150);plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(11.5,4.1),constrained_layout=True)
    for arm in ('frozen','functional_online','identity_only','joint_online','joint_shuffled'):
        t=traces[arm];cv=curves[arm]
        ax[0].plot(t[:,0],t[:,1],label=labels[arm]);ax[1].plot(np.arange(1,len(cv)+1)*10*DT,cv,label=labels[arm])
    ax[0].set_title('Global coupling through adaptation');ax[0].set_xlabel('Model time')
    ax[1].set_title('Out-of-sample kick recovery');ax[1].set_xlabel('Time after kick')
    for q in ax:q.grid(alpha=.2)
    ax[1].legend(fontsize=7)
    fig.savefig(OUT/'circumpunct_experiment_21_dynamics.png',dpi=150);plt.close(fig)
    assert max(abs(r['budget_error']) for r in rows)<1.e-7
    manifest={'experiment':21,'network_N':N,'dt':DT,'K':K,'base':BASE,'formation':base17.FORMATION,
              'warmup_frozen':45,'adaptation_steps':FOLLOW,'kick_steps':RECOVERY,
              'probe':{'batch':PROBE_BATCH,'interval':UPDATE_INTERVAL,'horizon':PROBE_HORIZON,
                       'delta':PROBE_EDGE_DELTA,'pulse':PROBE_PULSE,'learning_rate':PROBE_LEARN},
              'mix':{'fast':MIX_FAST,'slow':MIX_SLOW,'protected':MIX_PROTECT,'identity_share':IDENTITY_SHARE},
              'pilot_seeds':PILOT_SEEDS,'heldout_seeds':SEEDS,'scenarios':SCENARIOS,'arms':ARMS,
              'primary_outcome':'strict paired improvement in group retention, active lambda2, and phase kick recovery',
              'note':'Exploratory synthetic model; global Jacobian used in virtual local probes.'}
    (OUT/'circumpunct_experiment_21_manifest.json').write_text(json.dumps(manifest,indent=2))
    print('SUMMARY',json.dumps(summary,indent=1),flush=True)
    print('DOMINANCE',json.dumps(dominance,indent=1),flush=True)
    print('elapsed',round(time.time()-begin,1),flush=True)

if __name__=='__main__':main()
