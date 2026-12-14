"""Experiment 35: exact spatial decimation of harmonic chains.
Run with Python 3, NumPy, Matplotlib. Dimensionless units k=m=a=1.
The disordered test is STATIC homogenization, not wave propagation.
"""
import numpy as np
import json
from pathlib import Path
import matplotlib.pyplot as plt
OUT=Path(__file__).resolve().parent
rng=np.random.default_rng(35035)
# D(q)=d-2*t*cos(q), decimation d'=d-2*t^2/d,t'=t^2/d.
blocks=2**np.arange(11)
q=np.linspace(0.1,2.8,51)
nu=np.linspace(0.05,2.8,60) # below first eliminated continuum mode at pi
Q,V=np.meshgrid(q,nu)
limit=2*V*(np.cos(V)-np.cos(Q))/np.sin(V)
def rel(a,b): return float(np.linalg.norm(a-b)/np.linalg.norm(b))
rows=[]
for b in blocks:
    theta=2*np.arcsin(V/(2*b)) if b>1 else None
    # b=1 has frequencies >2; use recursion valid over entire range.
    d=2-(V/b)**2; t=np.ones_like(V)
    for _ in range(int(np.log2(b))):
        tnew=t*t/d; d=d-2*tnew; t=tnew
    exact=b*(d-2*t*np.cos(Q))
    # local mass approximation (coarse spring 1/b; mass b)
    local=2*(1-np.cos(Q))-V**2
    static_d=2.; static_t=1.
    for _ in range(int(np.log2(b))):
        new=static_t**2/static_d; static_d-=2*new; static_t=new
    rows.append(dict(block=int(b),fixed_point_error=rel(exact,limit),local_error=rel(local,exact),static_k=float(b*static_t),static_diagonal=float(b*static_d)))
# continuum fixed point versus small-frequency local approximation for varying range
local_rows=[]
for vmax in [.1,.25,.5,1.,2.,2.8]:
    u=np.linspace(vmax/100,vmax,100); x=np.linspace(vmax/100,vmax,101); X,U=np.meshgrid(x,u)
    E=2*U*(np.cos(U)-np.cos(X))/np.sin(U); L=2*(1-np.cos(X))-U**2
    local_rows.append(dict(max_q_nu=vmax,relative_error=rel(L,E)))
# Gap: static decimation via d,t. ratio x = d/(2t), stable via logcosh(b*arccosh(x0)).
gap_rows=[]
for gamma in [0,.0001,.01,.1]:
    kappa=np.arccosh(1+gamma/2)
    for b in blocks:
        z=b*kappa
        logcosh=np.logaddexp(z,-z)-np.log(2)
        gap_rows.append(dict(gamma=gamma,block=int(b),coupling_to_diagonal_ratio=float(np.exp(-logcosh))))
# Disordered springs, using compliance r=1/k. Nested series blocks.
# finite mean+variance lognormal compliance with mean 1; infinite mean Pareto alpha=.65.
# 512 independent chains of length 4096 each; same draws reused across scales.
disorder=[]
for kind in ['lognormal','pareto']:
    n=512; nmax=4096
    r=np.exp(rng.normal(-.5,1.,(n,nmax))) if kind=='lognormal' else 1+rng.pareto(.65,(n,nmax))
    for b in 2**np.arange(13):
        # use first block in each independent chain for equal sample count
        k=b/r[:,:b].sum(axis=1)
        lo,mid,hi=np.quantile(k,[.1,.5,.9])
        disorder.append(dict(kind=kind,block=int(b),median=float(mid),p10=float(lo),p90=float(hi),relative_spread=float((hi-lo)/mid)))
# exponent of median stiffness over b>=64, an empirical finite-size fit
fits={}
for kind in ['lognormal','pareto']:
    rr=[r for r in disorder if r['kind']==kind and r['block']>=64]
    fits[kind]=float(np.polyfit(np.log([r['block'] for r in rr]),np.log([r['median'] for r in rr]),1)[0])
# Independent check: compare recursion on dense cyclic matrices for several frequencies.
checks=[]
N=128
for w in [.001,.007,.019,.043]:
    D=(2-w*w)*np.eye(N)-np.roll(np.eye(N),1,axis=0)-np.roll(np.eye(N),-1,axis=0)
    for b in [2,4,8,16]:
        keep=np.arange(0,N,b); drop=np.setdiff1d(np.arange(N),keep)
        S=D[np.ix_(keep,keep)]-D[np.ix_(keep,drop)]@np.linalg.solve(D[np.ix_(drop,drop)],D[np.ix_(drop,keep)])
        d=2-w*w;t=1.
        for _ in range(int(np.log2(b))):
            new=t*t/d;d-=2*new;t=new
        P=d*np.eye(len(keep))-t*(np.roll(np.eye(len(keep)),1,axis=0)+np.roll(np.eye(len(keep)),-1,axis=0))
        checks.append(rel(P,S))
results=dict(uniform=rows,local_limit=local_rows,gap=gap_rows,disorder=disorder,median_scaling_exponents=fits,dense_schur_max_error=max(checks),seeds=35035,independent_chains_per_distribution=512,notes='Static random-spring test only; no claim of dynamic homogenization. Dimensionless q, nu with nu=b*omega. Frequency grid below pi, except microscopic b=1 can exceed its band; response remains well defined.')
(OUT/'circumpunct_renormalization_results.json').write_text(json.dumps(results,indent=2))
fig,ax=plt.subplots(1,3,figsize=(14,4.4),layout='constrained')
ax[0].loglog(blocks,[r['fixed_point_error'] for r in rows],'o-',label='Exact vs fixed-point kernel');ax[0].loglog(blocks,[r['local_error'] for r in rows],'s--',label='Local vs exact');ax[0].set(xlabel='Block size',ylabel='Relative L2 error',title='Dynamic coarse-graining');ax[0].legend(fontsize=8)
for gamma in [0,.0001,.01,.1]:
    rr=[r for r in gap_rows if r['gamma']==gamma];ax[1].semilogx(blocks,[r['coupling_to_diagonal_ratio'] for r in rr],'o-',label=f'gap²={gamma:g}')
ax[1].set(xlabel='Block size',ylabel='2t / d',title='Gap suppresses connectivity');ax[1].legend(fontsize=8)
for kind in ['lognormal','pareto']:
    rr=[r for r in disorder if r['kind']==kind];x=[r['block'] for r in rr];ax[2].loglog(x,[r['median'] for r in rr],'o-',label=kind);ax[2].fill_between(x,[r['p10'] for r in rr],[r['p90'] for r in rr],alpha=.18)
ax[2].set(xlabel='Block size',ylabel='Rescaled stiffness',title='Disorder: median and 10–90%');ax[2].legend(fontsize=8)
fig.savefig(OUT/'circumpunct_renormalization_test.png',dpi=180)
print(json.dumps(dict(uniform=[rows[i] for i in [0,2,4,6,8,10]],local=local_rows,gap=[r for r in gap_rows if r['block'] in [16,256]],disorder=[r for r in disorder if r['block'] in [1,16,256,4096]],fits=fits,dense=max(checks)),indent=2))
