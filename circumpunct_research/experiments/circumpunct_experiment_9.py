#!/usr/bin/env python3
"""Circumpunct Physics, Experiment 9: cross-mechanism influence centers.

Reproducible offline numerical experiments; dependencies numpy/scipy/matplotlib.
Tests established self-adjoint spectral mechanics, NOT a new law or real lab data.
"""
from __future__ import annotations
import csv, json, zipfile
from pathlib import Path
import numpy as np
from scipy.linalg import eigh, solve
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path('/mnt/data')
SEED=20261104
rng=np.random.default_rng(SEED)


def beam_fem(nel=20, bending=None):
    """Clamped-free Euler-Bernoulli beam; Hermite FE, transverse disp/rotation DOFs."""
    if bending is None: bending=np.ones(nel)
    dx=1/nel
    K=np.zeros((2*(nel+1),2*(nel+1)))
    M=np.zeros_like(K)
    ke=np.array([[12,6*dx,-12,6*dx],
                 [6*dx,4*dx**2,-6*dx,2*dx**2],
                 [-12,-6*dx,12,-6*dx],
                 [6*dx,2*dx**2,-6*dx,4*dx**2]]) / dx**3
    me=np.array([[156,22*dx,54,-13*dx],
                 [22*dx,4*dx**2,13*dx,-3*dx**2],
                 [54,13*dx,156,-22*dx],
                 [-13*dx,-3*dx**2,-22*dx,4*dx**2]]) * dx/420
    for i in range(nel):
        idx=np.arange(2*i,2*i+4)
        K[np.ix_(idx,idx)] += bending[i]*ke
        M[np.ix_(idx,idx)] += me
    K=K[2:,2:]; M=M[2:,2:]
    force=np.arange(0,2*nel,2)
    pos=np.arange(1,nel+1)/nel
    return K,M,force,pos,'beam',None


def acoustic(nx=12,ny=9, weights=None):
    """Rigid-wall acoustic pressure-mode Laplacian, Neumann; uniform mode removed."""
    N=nx*ny
    K=np.zeros((N,N))
    edges=[]
    for y in range(ny):
        for x in range(nx):
            a=y*nx+x
            if x+1<nx: edges.append((a,a+1))
            if y+1<ny: edges.append((a,a+nx))
    if weights is None: weights=np.ones(len(edges))
    for (a,b),w in zip(edges,weights):
        K[a,a]+=w; K[b,b]+=w; K[a,b]-=w; K[b,a]-=w
    return K,np.eye(N),np.arange(N),np.array([(x/(nx-1),y/(ny-1)) for y in range(ny) for x in range(nx)]),'acoustic',(nx,ny)


def em_tm(nx=12,ny=9,permittivity=None):
    """2D TM_z PEC Dirichlet eigenoperator for rectangular guide cross-section."""
    N=nx*ny
    K=np.diag(np.full(N,4.0));
    for y in range(ny):
        for x in range(nx):
            a=y*nx+x
            if x+1<nx:
                K[a,a+1]=-1;K[a+1,a]=-1
            if y+1<ny:
                K[a,a+nx]=-1;K[a+nx,a]=-1
    if permittivity is None:permittivity=np.ones(N)
    M=np.diag(permittivity)
    return K,M,np.arange(N),np.array([((x+1)/(nx+1),(y+1)/(ny+1)) for y in range(ny) for x in range(nx)]),'em_tm',(nx,ny)


def test_system(spec,label,condition='reference'):
    K,M,force,pos,kind,shape=spec
    n=len(K)
    lam,V=eigh(K,M,check_finite=False)
    if kind=='acoustic':
        assert abs(lam[0])<1e-9
        valid=lam>1e-9
        lam,V=lam[valid],V[:,valid]
        # Mean-zero Neumann forcing: every forcing projection onto constant mode removed.
        E=np.eye(n)[:,force]-np.ones((n,len(force)))/n
        # Numerically invert K in the mean-zero subspace, independently of spectral sum.
        Kinv=K+np.ones((n,n))/n
    else:
        assert min(lam)>1e-10
        E=np.eye(n)[:,force]
        Kinv=K
    phi=V[force,:]
    contributions=(phi/lam[None,:])**2
    exact=np.sum(contributions,axis=1)
    static_u=solve(Kinv,E,assume_a='sym',check_finite=False)
    direct=np.sum(static_u*(M@static_u),axis=0)
    error=np.max(np.abs(exact-direct))/np.max(exact)
    assert error<1.0e-5,(kind,label,error)
    i_full=int(np.argmax(exact)); fullmax=float(np.max(exact))
    norm=exact/fullmax
    geom_distance=(np.abs(pos-0.5) if pos.ndim==1 else np.linalg.norm(pos-0.5,axis=1))
    geometric_candidates=np.where(geom_distance <= np.min(geom_distance)+1e-12)[0]
    geom_response=float(np.max(exact[geometric_candidates])/fullmax)
    record={'system':label,'mechanism':kind,'condition':condition,'n_dof':n,'n_force':len(force),
            'lowest_eigenvalue':float(lam[0]),'organizing_center':str(np.round(pos[i_full],5).tolist()),
            'max_response':fullmax,'spectral_identity_relerror':float(error),
            'geometric_midpoint_quality':geom_response,
            'geometric_midpoint_is_best':int(geom_response >= 1-1e-8),
            'number_tied_maxima':int(np.sum(exact>=fullmax*(1-1e-8))),
            'center_coord_1':float(pos[i_full][0] if pos.ndim==2 else pos[i_full]),
            'center_coord_2':float(pos[i_full][1]) if pos.ndim==2 else float('nan')}
    for k in (1,3,5,10,20):
        use=min(k,len(lam))
        pred=np.sum(contributions[:,:use],axis=1)
        idx=int(np.argmax(pred))
        is_correct=exact[idx] >= fullmax * (1-1e-8)
        record[f'top{k}_exact_center']=int(is_correct)
        record[f'top{k}_quality']=float(exact[idx]/fullmax)
        record[f'top{k}_captured']=float(np.sum(contributions[i_full,:use])/exact[i_full])
    # Predict response location at two driven frequencies from zero-frequency model
    for f_tag, a in [('low',0.4),('nearfirst',0.95)]:
        den=(lam-a*a*lam[0])**2+(0.04*lam[0])**2
        dyn=np.sum(phi**2/den[None,:],axis=1)
        j=int(np.argmax(dyn))
        record[f'{f_tag}_center_static_correct']=int(dyn[i_full] >= np.max(dyn)*(1-1e-8))
        record[f'{f_tag}_center_static_quality']=float(dyn[i_full]/np.max(dyn))
    if len(lam)>1:
        # Near mode two, the source-to-field center may be mode-dependent.
        den=(lam-lam[1])**2+(0.025*lam[0])**2
        dyn2=np.sum(phi**2/den[None,:],axis=1)
        j2=int(np.argmax(dyn2))
        record['mode2_center_same']=int(dyn2[i_full]>=np.max(dyn2)*(1-1e-8))
        record['mode2_static_quality']=float(dyn2[i_full]/np.max(dyn2))
        record['mode2_center_coord_1']=float(pos[j2][0] if pos.ndim==2 else pos[j2])
        record['mode2_center_coord_2']=float(pos[j2][1]) if pos.ndim==2 else float('nan')
    return record,{'values':norm,'pos':pos,'kind':kind,'shape':shape,'lambda':lam,'modes':V,'force':force}


def main():
    models=[]
    # Three different physical operators and physical boundary conditions.
    models += [('elastic_cantilever_24',beam_fem(24),'reference'),
               ('elastic_cantilever_16',beam_fem(16),'mesh'),
               ('elastic_cantilever_32',beam_fem(32),'mesh')]
    models += [('acoustic_rigid_12x9',acoustic(12,9),'reference'),
               ('acoustic_rigid_10x8',acoustic(10,8),'geometry'),
               ('acoustic_rigid_12x12',acoustic(12,12),'geometry')]
    models += [('em_TM_PEC_12x9',em_tm(12,9),'reference'),
               ('em_TM_PEC_10x8',em_tm(10,8),'geometry'),
               ('em_TM_PEC_12x12',em_tm(12,12),'geometry')]
    ref={}
    records=[]
    for name,model,condition in models:
        row,data=test_system(model,name,condition)
        records.append(row)
        if condition=='reference':ref[row['mechanism']]=data
    # Unseen heterogeneous versions, fixed operator class and no per-mechanism tuning.
    for j in range(12):
        EI=np.exp(rng.normal(0,.22,24))
        model=beam_fem(24,EI)
        records.append(test_system(model,f'elastic_holdout_{j+1:02d}','heterogeneous')[0])
    acoustic_edges=(12-1)*9+(9-1)*12
    for j in range(12):
        weights=np.exp(rng.normal(0,.24,acoustic_edges))
        model=acoustic(12,9,weights)
        records.append(test_system(model,f'acoustic_holdout_{j+1:02d}','heterogeneous')[0])
    for j in range(12):
        eps=np.exp(rng.normal(0,.23,108))
        model=em_tm(12,9,eps)
        records.append(test_system(model,f'em_TM_holdout_{j+1:02d}','heterogeneous')[0])
    keys=list(records[0].keys())
    csv_file=OUT/'circumpunct_experiment_9_results.csv'
    with csv_file.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(records)
    # Plot physically distinct influence maps without forcing one visualization convention.
    fig,axes=plt.subplots(1,3,figsize=(13,3.8),layout='constrained')
    titles=[('beam','Elastic cantilever · bending'),('acoustic','Rigid acoustic cavity · pressure'),('em_tm','PEC waveguide · TM electric')]
    for ax,(kind,title) in zip(axes,titles):
        data=ref[kind]; val=data['values']; pos=data['pos'];
        if kind=='beam':
            ax.plot(pos,val,lw=2);imax=int(np.argmax(val));ax.scatter([pos[imax]],[val[imax]],s=80,zorder=5)
            ax.set_xlabel('Position / beam length');ax.set_ylabel('Relative global response')
            ax.set_xlim(0,1);ax.set_ylim(0,1.05)
        else:
            nx,ny=data['shape'];arr=val.reshape(ny,nx)
            im=ax.imshow(arr,origin='lower',cmap='viridis',extent=(0,1,0,1),interpolation='nearest',vmin=0,vmax=1)
            imax=int(np.argmax(val)); ax.scatter([pos[imax,0]],[pos[imax,1]],s=100,facecolors='none',edgecolors='red',linewidths=2)
            ax.set_xlabel('x / width');ax.set_ylabel('y / height')
        ax.set_title(title,fontsize=11)
    fig.suptitle('Same organizing-center measure applied to three different physical operators',fontsize=13)
    fig.savefig(OUT/'circumpunct_experiment_9_center_comparison.png',dpi=180,bbox_inches='tight');plt.close(fig)
    # Holdout summary
    hold=[r for r in records if r['condition']=='heterogeneous']
    system_types=['beam','acoustic','em_tm'];labels=['Elastic bending','Acoustic pressure','EM (TM)']
    fig,ax=plt.subplots(figsize=(8.2,4.6),layout='constrained')
    xs=np.arange(3);width=.19
    for j,k in enumerate((1,3,5,10)):
        rates=[np.mean([r[f'top{k}_exact_center'] for r in hold if r['mechanism']==t]) for t in system_types]
        ax.bar(xs+(j-1.5)*width,100*np.array(rates),width,label=f'{k} modes')
    ax.set_xticks(xs,labels);ax.set_ylim(0,110);ax.set_ylabel('Correct exact center prediction (%)')
    ax.set_title('Out-of-sample center prediction (12 heterogeneous systems per mechanism)')
    ax.legend(ncol=4,fontsize=9,loc='upper center');ax.grid(axis='y',alpha=.2)
    fig.savefig(OUT/'circumpunct_experiment_9_holdout.png',dpi=180,bbox_inches='tight');plt.close(fig)
    # Cross-space identity overview and mode-dependent failure
    fig,axes=plt.subplots(1,2,figsize=(12.4,4.2),layout='constrained')
    cats=['Elastic','Acoustic','EM'];
    max_err=[max(r['spectral_identity_relerror'] for r in records if r['mechanism']==t) for t in system_types]
    axes[0].bar(cats,max_err);axes[0].set_yscale('log');axes[0].set_ylabel('Largest relative residual')
    axes[0].set_title('Independent static solve vs spectral identity')
    axes[0].grid(axis='y',alpha=.2)
    freq_stat=np.array([[np.mean([r[f'{tag}_center_static_correct'] for r in records if r['mechanism']==t]) for t in system_types] for tag in ['low','nearfirst']])
    freq_stat=np.vstack([freq_stat,np.array([np.mean([r['mode2_center_same'] for r in records if r['mechanism']==t]) for t in system_types])])
    for j,lab in enumerate(['0.40 ω₁','0.95 ω₁','ω₂']):
        axes[1].bar(xs+(j-1)*.23,100*freq_stat[j],.23,label=lab)
    axes[1].set_xticks(xs,cats);axes[1].set_ylim(0,110);axes[1].set_ylabel('Same influence maximum (%)')
    axes[1].set_title('Does the static center survive changes in excitation frequency?')
    axes[1].legend();axes[1].grid(axis='y',alpha=.2)
    fig.savefig(OUT/'circumpunct_experiment_9_crossspace_tests.png',dpi=180,bbox_inches='tight');plt.close(fig)

    # Analytic benchmark checks of implemented physical operators
    # Uniform beam dimensionless sqrt(lambda)=k_n^2 for L=EI=rho A=1
    beam_lam=ref['beam']['lambda']
    roots=np.array([1.87510406871196,4.69409113297417,7.85475743823761])
    expected=roots**4  # lambda = omega^2, omega=k^2
    beam_rel=np.abs(beam_lam[:3]-expected)/expected
    # Grid Neumann and Dirichlet spectra with unit cell spacing.
    ax,ay=12,9
    eig_neu=sorted(4*np.sin(np.pi*p/(2*ax))**2+4*np.sin(np.pi*q/(2*ay))**2 for p in range(ax) for q in range(ay))[1:]
    eig_dir=sorted(4*np.sin(np.pi*p/(2*(ax+1)))**2+4*np.sin(np.pi*q/(2*(ay+1)))**2 for p in range(1,ax+1) for q in range(1,ay+1))
    acoustic_rel=np.max(np.abs(ref['acoustic']['lambda']-eig_neu))
    em_rel=np.max(np.abs(ref['em_tm']['lambda']-eig_dir))
    benchmark={'beam_first_three_relative_eigenvalue_errors':beam_rel.tolist(),
               'acoustic_full_spectrum_max_abs_error':float(acoustic_rel),
               'em_full_spectrum_max_abs_error':float(em_rel)}
    (OUT/'circumpunct_experiment_9_benchmarks.json').write_text(json.dumps(benchmark,indent=2))
    # Structured JSON summary so README and final answer remain data grounded
    summary={'total_systems':len(records),'baseline_systems':len(models),'heterogeneous_holdouts':len(hold),
             'max_spectral_identity_relative_error':max(r['spectral_identity_relerror'] for r in records),
             'benchmarks':benchmark,'by_mechanism':{}}
    for t in system_types:
        rs=[r for r in records if r['mechanism']==t]
        ht=[r for r in rs if r['condition']=='heterogeneous']
        summary['by_mechanism'][t]={
            'systems':len(rs),'baseline_center':next(r['organizing_center'] for r in rs if r['condition']=='reference'),
            'top_1_holdout_exact':sum(r['top1_exact_center'] for r in ht),
            'top_3_holdout_exact':sum(r['top3_exact_center'] for r in ht),
            'top_5_holdout_exact':sum(r['top5_exact_center'] for r in ht),
            'top_10_holdout_exact':sum(r['top10_exact_center'] for r in ht),
            'top_10_holdout_min_quality':min(r['top10_quality'] for r in ht),
            'median_10mode_captured_fraction':float(np.median([r['top10_captured'] for r in ht])),
            'geometric_midpoint_holdout_successes':sum(r['geometric_midpoint_is_best'] for r in ht),
            'geometric_midpoint_holdout_median_quality':float(np.median([r['geometric_midpoint_quality'] for r in ht])),
            'reference_tied_center_count':next(r['number_tied_maxima'] for r in rs if r['condition']=='reference'),
            'static_center_same_at_low_freq':sum(r['low_center_static_correct'] for r in rs),
            'static_center_same_at_mode2_freq':sum(r['mode2_center_same'] for r in rs)}
    (OUT/'circumpunct_experiment_9_summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))
    return summary

if __name__=='__main__':main()
