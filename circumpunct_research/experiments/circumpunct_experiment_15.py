#!/usr/bin/env python3
"""Circumpunct Experiment 15: resource-limited adaptive oscillator network.

An exploratory numerical experiment, NOT proof of a universal circumpunct law.
No target communities, group labels, or desired phase patterns are supplied.

Only NumPy/SciPy/NetworkX/Matplotlib required.
The evaluation seeds (100-135) differ from exploratory calibration seeds (0-7).
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import csv, math, json, zipfile
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
import networkx as nx
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path('/mnt/data')
N=24
K=5.0
DT=.07
FORMATION_STEPS=1350  # t = 94.5
FOLLOWUP_STEPS=1550   # t = 108.5
BASE=.035
GAIN=1.35
ETA=1.1
TAU_H=3.5
FEED=.75
MU=.45
COST=1.1
STRONG=.35
VALIDATION_SEEDS=list(range(100,136))

@dataclass
class State:
    theta:np.ndarray
    W:np.ndarray
    H:np.ndarray
    omega:np.ndarray
    r:float

def init_state(seed:int)->State:
    rng=np.random.default_rng(seed)
    omega=rng.uniform(-1.8,1.8,N)
    theta=rng.uniform(-np.pi,np.pi,N)
    W=np.full((N,N),.045)
    W+=rng.uniform(0,.02,(N,N))
    W=.5*(W+W.T)
    np.fill_diagonal(W,0)
    return State(theta,W,np.zeros((N,N)),omega,.65)

def clone(s:State)->State:
    return State(s.theta.copy(),s.W.copy(),s.H.copy(),s.omega.copy(),s.r)

def advance(s:State,steps:int,mode:str='adaptive',feed:float=FEED,dt:float=DT,samples:bool=False):
    # All variants have identical phase evolution law. Only plasticity and/or supply changes.
    trace=[]; final_phases=[]
    for step in range(steps):
        delta=s.theta[None,:]-s.theta[:,None]
        c=np.cos(delta); v=np.sin(delta)
        deriv=s.omega+(K/N)*(s.W*v).sum(axis=1)
        s.theta=(s.theta+dt*deriv+np.pi)%(2*np.pi)-np.pi
        s.H+=dt*(c-s.H)/TAU_H
        s.H=(s.H+s.H.T)*.5
        np.fill_diagonal(s.H,0.)
        # Resource cost applies to current adaptive links; in frozen arm it is diagnostic
        actual_feed=feed if mode!='starved' else 0.0
        s.r=max(0.,s.r+dt*(actual_feed-MU*s.r-COST*np.mean(np.maximum(s.W-BASE,0))))
        if mode in ('adaptive','starved'):
            target=BASE+GAIN*(s.r/(s.r+.20))*np.maximum(s.H,0)
            s.W+=dt*ETA*(target-s.W)
            np.clip(s.W,BASE,1.5,out=s.W)
            np.fill_diagonal(s.W,0.)
        if step%20==0 or step==steps-1:
            mask=np.triu(np.ones((N,N),dtype=bool),1)
            trace.append((step*dt,s.r,s.W[mask].mean(),np.count_nonzero(s.W[mask]>STRONG)))
        if samples and step>=steps-450 and step%5==0:
            final_phases.append(s.theta.copy())
    return np.array(trace),np.array(final_phases)

def shock_omegas(omega):
    # Permute intrinsic frequencies across eight nodes selected from their initial ranks.
    # Distribution unchanged; prior phase communities are NOT supplied to this operation.
    n=len(omega)
    idx=np.argsort(omega)
    new=omega.copy()
    # exchange four low-frequency and four high-frequency oscillator identities
    low=idx[:4];high=idx[-4:]
    new[low],new[high]=omega[high].copy(),omega[low].copy()
    return new

def shuffled_weights(W,seed):
    rng=np.random.default_rng(seed+10000)
    a,b=np.triu_indices(N,1)
    vals=W[a,b].copy()
    rng.shuffle(vals)
    out=np.zeros_like(W)
    out[a,b]=vals
    out[b,a]=vals
    return out

def score(s:State,phase_samples:np.ndarray):
    W=s.W.copy()
    mask=np.triu(np.ones((N,N),dtype=bool),1)
    edges=W[mask]
    strong=W>STRONG
    nc,lab=connected_components(csr_matrix(strong),directed=False)
    sizes=np.bincount(lab,minlength=nc)
    big=sizes[sizes>=3]
    frac_big=float(big.sum()/N)
    # Weighted community modularity of positive-weight edges; Louvain detects modules
    # without given group labels or target number of modules.
    G=nx.from_numpy_array(W)
    comm=nx.community.louvain_communities(G,weight='weight',resolution=1.0,seed=0)
    q=float(nx.community.modularity(G,comm,weight='weight'))
    # Phase consistency, using an independent late-time time average.
    if len(phase_samples):
        u=np.exp(1j*phase_samples)
        z=(u[:,:,None]*np.conj(u[:,None,:])).mean(axis=0)
        coherence=np.abs(z)
        co_strong=float(np.mean(coherence[mask & strong])) if np.any(mask & strong) else float('nan')
        co_weight=float(np.sum(coherence[mask]*edges)/np.sum(edges))
    else:
        co_strong=float('nan');co_weight=float('nan')
    # Directly measurable force of oscillator identity selection: mean absolute intrinsic-frequency difference among strong links.
    dist=np.abs(s.omega[:,None]-s.omega[None,:])
    mismatch=float(np.mean(dist[mask & strong])) if np.any(mask&strong) else float('nan')
    return dict(resource=float(s.r),mean_weight=float(edges.mean()),strong_edges=int(np.count_nonzero(edges>STRONG)),
                n_strong_groups=int(nc),n_multinode_groups=int(len(big)),fraction_in_groups=frac_big,
                max_group=int(max(sizes)),weighted_modularity=q,coherence_strong=co_strong,
                coherence_weighted=co_weight,frequency_mismatch_strong=mismatch)

def main():
    output=[]; samples={}; seq=[]
    for seed in VALIDATION_SEEDS:
        base=init_state(seed)
        start_trace,_=advance(base,FORMATION_STEPS,samples=False)
        pre_W=base.W.copy()
        for arm in ('unshocked','adaptive_shock','frozen_shock','starved_shock','shuffled_shock'):
            s=clone(base)
            if arm!='unshocked': s.omega=shock_omegas(s.omega)
            if arm=='shuffled_shock':s.W=shuffled_weights(s.W,seed)
            mode='adaptive' if arm in ('unshocked','adaptive_shock') else 'frozen' if arm in ('frozen_shock','shuffled_shock') else 'starved'
            trace,ps=advance(s,FOLLOWUP_STEPS,mode=mode,samples=True)
            result={'seed':seed,'arm':arm,**score(s,ps)}
            output.append(result)
            if seed==100:
                samples[arm]=clone(s)
                seq.append((arm,trace))
        if seed==100:samples['before']=State(base.theta.copy(),pre_W,base.H.copy(),base.omega.copy(),base.r)
    out_csv=OUT/'circumpunct_experiment_15_trials.csv'
    fields=list(output[0].keys())
    with out_csv.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(output)
    # Summary and explicit nontrivial organization criteria (prior to outcome review)
    summary=[]
    for arm in ('unshocked','adaptive_shock','frozen_shock','starved_shock','shuffled_shock'):
        rows=[r for r in output if r['arm']==arm]
        def med(k):
            vals=np.array([r[k] for r in rows],dtype=float)
            return float(np.nanmedian(vals)) if np.any(np.isfinite(vals)) else None
        n_success=sum(r['n_multinode_groups']>=2 and r['fraction_in_groups']>=.65 and r['coherence_strong']>.7 for r in rows)
        summary.append(dict(arm=arm,n=len(rows),nontrivial_sustained=n_success,median_modularity=med('weighted_modularity'),
                            median_resources=med('resource'),median_strong_edges=med('strong_edges'),
                            median_coherence=med('coherence_strong'),median_weighted_coherence=med('coherence_weighted'),
                            median_frequency_mismatch=med('frequency_mismatch_strong'),
                            median_n_multinode_groups=med('n_multinode_groups'),median_fraction_grouped=med('fraction_in_groups')))
    out_sum=OUT/'circumpunct_experiment_15_summary.csv'
    with out_sum.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(summary[0].keys()));w.writeheader();w.writerows(summary)
    # graphs
    fig,axs=plt.subplots(1,4,figsize=(13,3.5),constrained_layout=True)
    for ax,arm in zip(axs,('before','adaptive_shock','frozen_shock','starved_shock')):
        im=ax.imshow(samples[arm].W,vmin=BASE,vmax=1.2,cmap='viridis',origin='lower')
        ax.set_title(arm.replace('_',' '),fontsize=10)
        ax.set_xlabel('oscillator index')
    axs[0].set_ylabel('oscillator index')
    fig.colorbar(im,ax=axs,label='connection strength',shrink=.8)
    fig.savefig(OUT/'circumpunct_experiment_15_networks.png',dpi=160)
    plt.close(fig)
    fig,axs=plt.subplots(2,1,figsize=(9,6),sharex=True,constrained_layout=True)
    for arm,tr in seq:
        axs[0].plot(tr[:,0]+FORMATION_STEPS*DT,tr[:,1],label=arm)
        axs[1].plot(tr[:,0]+FORMATION_STEPS*DT,tr[:,3],label=arm)
    axs[0].set_ylabel('resource pool');axs[1].set_ylabel('strong connections');axs[1].set_xlabel('time after initial formation (absolute units)')
    axs[0].legend(fontsize=8,ncol=3)
    fig.savefig(OUT/'circumpunct_experiment_15_timecourse.png',dpi=160)
    plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(12,3.8),constrained_layout=True)
    names=[s['arm'].replace('_','\n') for s in summary]
    axs[0].bar(names,[s['median_modularity'] for s in summary]);axs[0].set_title('Weighted modularity')
    axs[1].bar(names,[s['median_coherence'] or 0 for s in summary]);axs[1].set_title('Strong-edge phase consistency');axs[1].set_ylim(0,1.02)
    axs[2].bar(names,[s['nontrivial_sustained'] for s in summary]);axs[2].set_title('Runs meeting composite criterion');axs[2].set_ylim(0,len(VALIDATION_SEEDS)+1)
    for ax in axs:ax.tick_params(axis='x',labelsize=7)
    fig.savefig(OUT/'circumpunct_experiment_15_controls.png',dpi=160)
    plt.close(fig)
    # Per-seed paired comparison
    armrows={arm:{r['seed']:r for r in output if r['arm']==arm} for arm in ('adaptive_shock','frozen_shock')}
    fig,axs=plt.subplots(1,2,figsize=(9,4),constrained_layout=True)
    for ax,metric,label in [(axs[0],'coherence_strong','strong-edge phase consistency'),(axs[1],'weighted_modularity','weighted modularity')]:
        x=np.array([armrows['frozen_shock'][i][metric] for i in VALIDATION_SEEDS]);y=np.array([armrows['adaptive_shock'][i][metric] for i in VALIDATION_SEEDS]);valid=np.isfinite(x)&np.isfinite(y)
        ax.scatter(x[valid],y[valid],s=17,alpha=.72)
        ax.plot([0,1],[0,1],linestyle='--',linewidth=1)
        ax.set(xlabel='frozen',ylabel='adaptive',title=label)
        lim=max(np.max(x[valid]) if valid.any() else 1,np.max(y[valid]) if valid.any() else 1)
        ax.set_xlim(0,min(1.05,lim*1.10));ax.set_ylim(0,min(1.05,lim*1.10))
    fig.savefig(OUT/'circumpunct_experiment_15_recovery.png',dpi=160)
    plt.close(fig)
    return output,summary

if __name__=='__main__':
    out,summary=main()
    print(json.dumps(summary,indent=2))
