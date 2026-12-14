#!/usr/bin/env python3
"""Experiment 16: autonomy, integration and recovery in a resource-limited adaptive network.

A synthetic study with dimensionless Kuramoto oscillators, not evidence of a new law.
Calibration seeds 100..107; held-out seeds 200..235.
Requires numpy, scipy, networkx, matplotlib. Run: python circumpunct_experiment_16.py
"""
from __future__ import annotations
from pathlib import Path
from dataclasses import dataclass
import csv, json
import numpy as np
import networkx as nx
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path(__file__).resolve().parent
N=24; DT=.07; K=5.0; TAU_H=3.5; ETA=1.1; GAIN=1.35
BASE=.035; FEED=.75; MU=.45; COST=1.1; STRONG=.35
FORMATION=700; FOLLOW=850; SEEDS=range(200,236)
CALIBRATION_SEEDS=range(100,108)
MODES=('frozen','hebbian','balanced','overregulated','starved')

@dataclass
class State:
    theta: np.ndarray
    W: np.ndarray
    H: np.ndarray
    omega: np.ndarray
    resource: float

def init_state(seed):
    rng=np.random.default_rng(seed)
    omega=rng.uniform(-1.8,1.8,N)
    theta=rng.uniform(-np.pi,np.pi,N)
    W=np.full((N,N),.045)+rng.uniform(0,.02,(N,N))
    W=(W+W.T)*.5;np.fill_diagonal(W,0)
    return State(theta,W,np.zeros((N,N)),omega,.65)

def clone(s):
    return State(s.theta.copy(),s.W.copy(),s.H.copy(),s.omega.copy(),s.resource)

def shock_omega(omega):
    idx=np.argsort(omega); new=omega.copy()
    low=idx[:4]; high=idx[-4:]
    new[low]=omega[high];new[high]=omega[low]
    return new

def advance_one(s,mode='hebbian'):
    delta=s.theta[None,:]-s.theta[:,None]
    v=np.sin(delta); c=np.cos(delta)
    s.theta=(s.theta+DT*(s.omega+(K/N)*(s.W*v).sum(axis=1))+np.pi)%(2*np.pi)-np.pi
    s.H+=DT*(c-s.H)/TAU_H
    s.H=(s.H+s.H.T)/2;np.fill_diagonal(s.H,0)
    supply=0.0 if mode=='starved' else FEED
    s.resource=max(0.,s.resource+DT*(supply-MU*s.resource-COST*np.mean(np.maximum(s.W-BASE,0))))
    if mode!='frozen':
        raw=GAIN*(s.resource/(s.resource+.20))*np.maximum(s.H,0)
        if mode in ('balanced','overregulated'):
            B,alpha=(6.0,.25) if mode=='balanced' else (2.0,3.0)
            strength=raw.sum(axis=1)
            scale=1/(1+alpha*(strength/B)**2)
            raw*=np.sqrt(scale[:,None]*scale[None,:])
        target=BASE+raw
        s.W+=DT*ETA*(target-s.W)
        np.clip(s.W,BASE,1.5,out=s.W)
        np.fill_diagonal(s.W,0.)

def simulate(s,steps,mode='hebbian',store=False):
    samples=[];trace=[]
    for j in range(steps):
        advance_one(s,mode)
        if j>=steps-360 and j%12==0:samples.append(s.theta.copy())
        if store and (j%10==0 or j==steps-1):
            trace.append((j*DT,s.resource,s.W[np.triu_indices(N,1)].mean(),np.count_nonzero(s.W[np.triu_indices(N,1)]>STRONG)))
    return np.array(samples),np.array(trace)

def score(s,ps):
    W=s.W; inds=np.triu_indices(N,1); weights=W[inds]
    G=nx.from_numpy_array(W)
    communities=nx.community.louvain_communities(G,weight='weight',seed=0)
    Q=float(nx.community.modularity(G,communities,weight='weight'))
    L=np.diag(W.sum(axis=1))-W
    lam2=float(np.linalg.eigvalsh(L)[1]); meanweight=float(weights.mean())
    conn_eff=lam2/(N*meanweight)
    u=np.exp(1j*ps)
    coh=np.abs((u[:,:,None]*np.conj(u[:,None,:])).mean(axis=0))
    strong=np.triu(W>STRONG,1)
    coh_strong=float(np.mean(coh[strong])) if strong.any() else 0.0
    coh_weighted=float((coh[inds]*weights).sum()/weights.sum())
    _,comp=connected_components(csr_matrix(W>STRONG),directed=False)
    sizes=np.bincount(comp)
    big=sizes[sizes>=3]
    # Optional strong-component measure; tiny fractions cannot count as successful whole.
    frac=float(big.sum()/N)
    return dict(modularity=Q,lambda2=lam2,active_lambda2=max(0.,lam2-N*BASE),normalized_connectivity=conn_eff,
                coherence_strong=coh_strong,coherence_weighted=coh_weighted,
                n_groups=int(len(big)),fraction_in_groups=frac,
                strong_edges=int(strong.sum()), mean_edge_weight=meanweight,resource=float(s.resource))

def phase_error(a,b):
    # Removal of global phase: compare relative positions on a circular manifold.
    d=np.angle(np.exp(1j*(a-b)))
    offset=np.angle(np.exp(1j*d).mean())
    return float(np.sqrt(np.mean(np.angle(np.exp(1j*(d-offset)))**2)))

def probe_resilience(s,seed,mode,steps=260):
    clean=clone(s);kick=clone(s)
    rng=np.random.default_rng(100000+seed)
    kick.theta=(kick.theta+rng.normal(0,.25,N)+np.pi)%(2*np.pi)-np.pi
    errors=[phase_error(kick.theta,clean.theta)]
    for i in range(steps):
        advance_one(clean,mode);advance_one(kick,mode)
        if (i+1)%10==0:errors.append(phase_error(kick.theta,clean.theta))
    init=errors[0]
    return dict(probe_initial_error=init,probe_final_error=errors[-1],
                probe_mean_relative_error=float(np.mean(errors[1:])/init),
                probe_final_relative_error=float(errors[-1]/init)),np.array(errors)

def main():
    rows=[];example={};probe_curves={}
    for seed in SEEDS:
        state=init_state(seed)
        simulate(state,FORMATION,'hebbian')
        for mode in MODES:
            s=clone(state);s.omega=shock_omega(s.omega)
            ps,trace=simulate(s,FOLLOW,mode,store=(seed==200))
            result={'seed':seed,'arm':mode,**score(s,ps)}
            if mode!='starved':
                diag,curve=probe_resilience(s,seed,mode)
                result.update(diag)
                if seed==200:probe_curves[mode]=curve
            else:
                result.update(dict(probe_initial_error=float('nan'),probe_final_error=float('nan'),probe_mean_relative_error=float('nan'),probe_final_relative_error=float('nan')))
            rows.append(result)
            if seed==200:example[mode]=(clone(s),trace)
    cols=list(rows[0])
    with (OUT/'circumpunct_experiment_16_trials.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
    summary=[]
    for mode in MODES:
        sub=[r for r in rows if r['arm']==mode]
        stat={'arm':mode,'trials':len(sub)}
        for field in cols[2:]:
            x=np.array([r[field] for r in sub],dtype=float)
            stat['median_'+field]=float(np.nanmedian(x)) if np.isfinite(x).any() else float('nan')
        stat['groups_2plus']=sum(r['n_groups']>=2 and r['fraction_in_groups']>=.65 for r in sub)
        summary.append(stat)
    with (OUT/'circumpunct_experiment_16_summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    # Fair, paired dominance: normalized connectivity, modularity, post-shock coherent strong edges
    pairs=[]
    index={(r['seed'],r['arm']):r for r in rows}
    for seed in SEEDS:
        z=index[seed,'balanced'];f=index[seed,'frozen'];h=index[seed,'hebbian']
        for label,ref in [('frozen',f),('hebbian',h)]:
            allbetter=all(z[k]>ref[k] for k in ['normalized_connectivity','modularity','coherence_strong'])
            allbetter_absolute=all(z[k]>ref[k] for k in ['lambda2','modularity','coherence_strong'])
            pairs.append({'seed':seed,'reference':label,'joint_improvement_normalized':int(allbetter),
                          'joint_improvement_absolute':int(allbetter_absolute),
                          'better_modularity':int(z['modularity']>ref['modularity']),
                          'better_coherence':int(z['coherence_strong']>ref['coherence_strong']),
                          'better_lambda2':int(z['lambda2']>ref['lambda2']),
                          'joint_improvement_resilience':int(z['lambda2']>ref['lambda2'] and z['modularity']>ref['modularity'] and z['probe_final_relative_error']<ref['probe_final_relative_error']),
                          'better_normalized_connectivity':int(z['normalized_connectivity']>ref['normalized_connectivity']),
                          'better_probe_final_error':int(z['probe_final_relative_error']<ref['probe_final_relative_error'])})
    with (OUT/'circumpunct_experiment_16_pairwise.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(pairs[0]));w.writeheader();w.writerows(pairs)
    # plot comparisons
    mapping={'frozen':'Frozen','hebbian':'Synchronizing','balanced':'Balanced','overregulated':'Overregulated','starved':'Starved'}
    fig,axs=plt.subplots(1,4,figsize=(13.5,3.5),constrained_layout=True)
    for ax,k,label in zip(axs,['modularity','active_lambda2','coherence_strong','probe_final_relative_error'],['Autonomy proxy: modularity','Active whole-network connectivity','Strong-link phase stability','Recovery error after new shock (lower better)']):
        arr=[np.array([r[k] for r in rows if r['arm']==m]) for m in MODES]
        ax.boxplot(arr,showfliers=False,patch_artist=False)
        ax.set_xticks(range(1,len(MODES)+1));ax.set_xticklabels([mapping[m] for m in MODES],rotation=47,ha='right',fontsize=8)
        ax.set_title(label,fontsize=10)
        ax.grid(alpha=.18,axis='y')
    fig.savefig(OUT/'circumpunct_experiment_16_tradeoff.png',dpi=160)
    plt.close(fig)
    # case-specific connection weights. Plotted at final state and same ordering for all
    fig,axs=plt.subplots(1,len(MODES),figsize=(13,2.9),constrained_layout=True)
    for ax,mode in zip(axs,MODES):
        ax.imshow(example[mode][0].W,vmin=BASE,vmax=1.2,cmap='viridis',origin='lower')
        ax.set_title(mapping[mode],fontsize=10)
        ax.set_xticks([]);ax.set_yticks([])
    fig.savefig(OUT/'circumpunct_experiment_16_networks.png',dpi=160)
    plt.close(fig)
    # resilience control: phase kick after first response; norm phase trajectory deviation
    fig,ax=plt.subplots(figsize=(8,4),constrained_layout=True)
    for mode,curve in probe_curves.items():
        ax.plot(np.arange(len(curve))*10*DT,curve/curve[0],label=mapping[mode])
    ax.set(xlabel='Time after phase perturbation (model units)',ylabel='Relative trajectory deviation',title='Resilience probe: recovery from identical phase kicks (seed 200)')
    ax.legend();ax.grid(alpha=.2)
    fig.savefig(OUT/'circumpunct_experiment_16_resilience.png',dpi=160)
    plt.close(fig)
    # resource and strong connections dynamics
    fig,axs=plt.subplots(2,1,figsize=(8,5.4),sharex=True,constrained_layout=True)
    for mode,(s,tr) in example.items():
        axs[0].plot(tr[:,0],tr[:,1],label=mapping[mode]);axs[1].plot(tr[:,0],tr[:,3],label=mapping[mode])
    axs[0].set_ylabel('Resource stock');axs[1].set_ylabel('Strong edges');axs[1].set_xlabel('Time after disturbance (model units)');axs[0].legend(fontsize=8,ncol=3)
    fig.savefig(OUT/'circumpunct_experiment_16_resources.png',dpi=160)
    plt.close(fig)
    # Analytic counterexample: fixed degree budget for two dense clusters of 12 nodes.
    n=12;d=10.;a=np.linspace(d/(2*n-1),d/(n-1),150);b=(d-(n-1)*a)/n
    L2=2*n*b;Q=(n-1)*a/d-.5
    fig,ax=plt.subplots(figsize=(7.1,4.3),constrained_layout=True)
    ax.plot(Q,L2,linewidth=2)
    ax.set(xlabel='Modularity of 2-block partition',ylabel='Algebraic connectivity λ₂',
           title='Fixed coupling budget: autonomy/integration trade-off')
    ax.scatter([Q[0],Q[-1]],[L2[0],L2[-1]])
    ax.grid(alpha=.2)
    fig.savefig(OUT/'circumpunct_experiment_16_analytic_tradeoff.png',dpi=160)
    plt.close(fig)
    return rows,summary,pairs

if __name__=='__main__':
    rows,summary,pairs=main()
    for x in summary:
        print(x['arm'],{k:round(x['median_'+k],4) if np.isfinite(x['median_'+k]) else None for k in ['modularity','active_lambda2','normalized_connectivity','lambda2','coherence_strong','fraction_in_groups','resource','probe_final_relative_error','probe_mean_relative_error']},'groups2=',x['groups_2plus'])
    for ref in ['frozen','hebbian']:
        d=[p for p in pairs if p['reference']==ref]
        print('balanced_vs',ref,{k:sum(x[k] for x in d) for k in ['joint_improvement_normalized','joint_improvement_absolute','joint_improvement_resilience','better_modularity','better_coherence','better_lambda2','better_normalized_connectivity','better_probe_final_error']})
