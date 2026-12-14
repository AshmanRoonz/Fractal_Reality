#!/usr/bin/env python3
"""Circumpunct Physics — Experiment 8: Cross-space spectral identity.

Tests, across pre-specified Dirichlet mass-spring graphs, the exact identity
    I_i = ||K^{-1} e_i||^2 = (K^{-2})_ii = sum_n phi_n(i)^2/lambda_n^2
and the uniform-stiffness-scale invariant C_i = lambda_min^2 I_i.

Independently tests summed response under random unit-variance forcing and asks
how well truncated low-frequency modes locate the static influence maximum.

All predictions are consequences of linear mechanics / the spectral theorem,
NOT a new physical law. Masses are all one, frequencies^2 are K eigenvalues.
Fixed boundary sites are represented by ground springs at missing neighbors.

Requires numpy, scipy, matplotlib. Outputs next to this script.
"""
from __future__ import annotations
from pathlib import Path
import csv
import json
import zipfile
import numpy as np
import scipy.linalg as la
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path(__file__).resolve().parent
RNG=np.random.default_rng(20261104)
KS=(1,2,3,5,10,20,30,50)


def rectangular(nx,ny):
    return {(x,y) for y in range(ny) for x in range(nx)}


def make_model(name,coords,dimension=2,changed=None,random_weight=False):
    coords=sorted(coords,key=lambda z:(z[1],z[0]))
    where={p:i for i,p in enumerate(coords)}
    dim=2 if dimension==2 else 1
    D=len(coords)
    K=np.eye(D)*(2*dim)
    edges=[]
    for (x,y),i in where.items():
        for delta in ([(1,0),(0,1)] if dim==2 else [(1,0)]):
            nbr=x+delta[0],y+delta[1]
            if nbr not in where: continue
            j=where[nbr]
            w=1.0
            if random_weight:
                w=float(RNG.uniform(.7,1.3))
            if changed is not None and frozenset(((x,y),nbr))==frozenset(changed):
                w=.1
            K[i,i]+=w-1
            K[j,j]+=w-1
            K[i,j]=K[j,i]=-w
            edges.append((i,j,w))
    return {'name':name,'coords':coords,'K':K,'edges':edges, 'dim':dim,'nx':max(x for x,y in coords)+1,'ny':max(y for x,y in coords)+1}


models=[
    make_model('1D chain (101)',rectangular(101,1),dimension=1),
    make_model('Square 17x17',rectangular(17,17)),
    make_model('Rectangle 23x11',rectangular(23,11)),
    make_model('L-shape', {(x,y) for x,y in rectangular(17,17) if x<9 or y<9}),
    make_model('Dumbbell / narrow link',
        {(x,y) for x in range(21) for y in range(1,12) if x<=6 or x>=14 or (7<=x<=13 and y==6)}),
    make_model('Square / 1 weak bond',rectangular(17,17),changed=((8,7),(9,7))),
    make_model('Square / random bonds',rectangular(17,17),random_weight=True),
]

summary=[]
trunc=[]
maps={}
for model in models:
    name=model['name']
    K=model['K']; N=K.shape[0]
    eigenvalues,V=la.eigh(K,check_finite=False)
    assert np.min(eigenvalues)>1e-9
    G=la.solve(K,np.eye(N),assume_a='pos',check_finite=False)
    I_direct=np.sum(G*G,axis=0)
    modal_terms=(V*V)/(eigenvalues[np.newaxis,:]**2)
    I_modal=modal_terms.sum(axis=1)
    abs_err=float(np.max(np.abs(I_direct-I_modal)))
    rel_err=float(np.max(np.abs(I_direct-I_modal))/I_direct.max())
    assert rel_err<2e-9,(name,rel_err)

    # Validate stiffness scale invariance of the dimensionless local response.
    scale=2.7
    K2=scale*K
    G2=la.solve(K2,np.eye(N),assume_a='pos',check_finite=False)
    C=(eigenvalues[0]**2)*I_direct
    C2=((scale*eigenvalues[0])**2)*np.sum(G2*G2,axis=0)
    scale_err=float(np.max(np.abs(C-C2)))
    assert scale_err<1e-8

    # Independent empirical probe of total static susceptibility:
    # E[||K^-1 f||^2] = Tr(K^-2) for E[f f^T] = identity.
    nsim=3000
    forcing=RNG.choice([-1.,1.],size=(N,nsim))
    q=la.solve(K,forcing,assume_a='pos',check_finite=False)
    measured=np.sum(q*q,axis=0)
    predicted_total=float(I_direct.sum())
    mc_mean=float(measured.mean())
    mc_se=float(measured.std(ddof=1)/np.sqrt(nsim))
    mc_pct=(mc_mean/predicted_total-1)*100
    center_indices=np.flatnonzero(np.abs(I_direct-I_direct.max())<max(1e-9,1e-9*I_direct.max()))
    cx,cy=model['coords'][int(center_indices[0])]
    n95=int(np.searchsorted(np.cumsum(1/eigenvalues**2),.95*np.sum(1/eigenvalues**2))+1)
    srow={
        'system':name,'dimension_of_graph':model['dim'],'nodes':N,'internal_edges':len(model['edges']),
        'lambda_min':float(eigenvalues[0]),
        'center_count_exact_ties':len(center_indices),'center_sites':' '.join(str(model['coords'][i]) for i in center_indices),
        'max_static_influence':float(I_direct.max()),
        'max_dimless_influence':float(C.max()),
        'total_static_influence_direct':predicted_total,
        'total_modal_influence':float(np.sum(1/eigenvalues**2)),
        'max_local_identity_error':abs_err,
        'max_relative_identity_error':rel_err,
        'global_scale_invariance_error':scale_err,
        'mc_mean_sq_displacement':mc_mean,
        'mc_standard_error':mc_se,
        'mc_deviation_percent':float(mc_pct),
        'n_modes_for_95pct_global_static_influence':n95,
    }
    summary.append(srow)
    maps[name]=(model,I_direct.copy(),C.copy(),V.copy(),eigenvalues.copy(),center_indices.copy())
    for k in KS:
        k=min(k,N)
        approx=modal_terms[:,:k].sum(axis=1)
        approx_ix=int(np.argmax(approx))
        true_ix=int(np.argmax(I_direct))
        # Fraction of true maximal influence captured AT candidate picked by reduced model
        quality=float(I_direct[approx_ix]/I_direct.max())
        corr=float(np.corrcoef(approx,I_direct)[0,1])
        trunc.append({
            'system':name,'modes_used':k,'nodes':N,
            'captured_global_response_percent':float(100*np.sum(1/eigenvalues[:k]**2)/np.sum(1/eigenvalues**2)),
            'pearson_correlation_local_profile':corr,
            'predicted_center':str(model['coords'][approx_ix]),
            'true_center':str(model['coords'][true_ix]),
            'exact_center_hit':int(approx_ix in center_indices),
            'relative_quality_at_predicted_center':quality,
            'distance_grid_units_from_nearest_true_center':float(min(np.linalg.norm(np.array(model['coords'][approx_ix])-np.array(model['coords'][j])) for j in center_indices)),
        })
    print(name, 'nodes',N,'center',[model['coords'][int(i)] for i in center_indices],
          'maxrelerr',f'{rel_err:.1e}', 'modes95',n95,'MCerr',f'{mc_pct:.2f}%',
          'k5quality',f'{[r for r in trunc if r["system"]==name and r["modes_used"]==5][0]["relative_quality_at_predicted_center"]:.5f}')


def write_csv(filename,rows):
    with open(OUT/filename,'w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
write_csv('circumpunct_experiment_8_summary.csv',summary)
write_csv('circumpunct_experiment_8_modal_predictions.csv',trunc)

# Map full static influence vs 5-mode prediction, including two irregular domains.
fig,axs=plt.subplots(2,3,figsize=(12.2,7.8),dpi=165,constrained_layout=True)
for col,name in enumerate(['Square 17x17','L-shape','Dumbbell / narrow link']):
    model,I,C,V,eig,center_inds=maps[name]
    approx=np.sum((V[:,:5]**2)/(eig[None,:5]**2),axis=1)
    for row,(data,label) in enumerate([(I,'All modes: actual static influence'),(approx,'First five modes: prediction')]):
        image=np.full((model['ny'],model['nx']),np.nan)
        for coord,val in zip(model['coords'],data):
            x,y=coord;image[y,x]=val
        ax=axs[row,col]
        im=ax.imshow(image,origin='lower')
        ci=int(np.argmax(data))
        x,y=model['coords'][ci]
        ax.scatter([x],[y],marker='*',s=110,edgecolor='white',linewidth=.6,facecolor='black')
        ax.set_title(name+'\n'+label,fontsize=10)
        ax.set_xticks([]);ax.set_yticks([])
        fig.colorbar(im,ax=ax,fraction=.047,pad=.018)
fig.suptitle('Experiment 8: Can low modes reconstruct the center?',fontsize=15)
fig.savefig(OUT/'circumpunct_experiment_8_center_maps.png',bbox_inches='tight')
plt.close(fig)

# Cross-space equality: modal vs direct site-by-site, normalized by each system's max for fair overlay.
fig,ax=plt.subplots(figsize=(7.2,6.2),dpi=160)
for name,(model,I,C,V,eig,ci) in maps.items():
    modal=(V**2/eig[np.newaxis,:]**2).sum(axis=1)
    ax.scatter(I/I.max(),modal/I.max(),s=5,alpha=.3,label=name)
ax.plot([0,1.03],[0,1.03],linewidth=1.7,linestyle='--',color='black',label='Exact agreement')
ax.set(xlabel='Physical-space static influence (normalized)',ylabel='Modal-space prediction (same units)',title='Exact cross-space identity on seven different networks')
ax.grid(alpha=.16)
ax.legend(markerscale=2.6,fontsize=7,loc='upper left')
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_8_cross_space_identity.png')
plt.close(fig)

# Global fraction captured by first k modes, response sum invariant.
fig,ax=plt.subplots(figsize=(8,5.5),dpi=160)
for name,(_,I,C,V,eig,ci) in maps.items():
    cumulative=np.cumsum(1/eig**2)/np.sum(1/eig**2)
    indices=np.arange(1,len(eig)+1)
    ax.plot(indices,cumulative*100,label=name,linewidth=1.7)
ax.axhline(95,linestyle=':',color='black',linewidth=1.3,label='95% of total response')
ax.set(xlim=(1,90),ylim=(0,101),xlabel='Number of lowest-frequency modes included',ylabel='Total static influence recovered (%)',title='Does a small number of modes explain static influence?')
ax.grid(alpha=.18)
ax.legend(fontsize=7,loc='lower right')
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_8_low_modes.png')
plt.close(fig)

# Plot error of MC total squared response with standard error.
fig,ax=plt.subplots(figsize=(8,4.5),dpi=160)
names=[r['system'] for r in summary]
err=[r['mc_deviation_percent'] for r in summary]
se=[100*r['mc_standard_error']/r['total_static_influence_direct'] for r in summary]
ax.errorbar(np.arange(len(summary)),err,yerr=2*np.array(se),fmt='o',capsize=4)
ax.axhline(0,color='black',linestyle='--')
ax.set(xticks=np.arange(len(summary)),xticklabels=names,ylabel='Random-force mean minus exact prediction (%)',title='Independent random-forcing check (± 2 standard errors)')
ax.tick_params(axis='x',rotation=30,labelsize=8)
ax.grid(axis='y',alpha=.2)
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_8_random_forcing.png')
plt.close(fig)

# Additional deterministic checks: cross-identity true per site and trace globally.
maxerr=max(r['max_relative_identity_error'] for r in summary)
maxscale=max(r['global_scale_invariance_error'] for r in summary)
k5=[r for r in trunc if r['modes_used']==5]
k20=[r for r in trunc if r['modes_used']==20]
misses5=[r['system'] for r in k5 if not r['exact_center_hit']]
misses20=[r['system'] for r in k20 if not r['exact_center_hit']]
report=f'''# Circumpunct Physics — Experiment 8\n\n## Predefined question\nCan one zero-fit formula link the local force-response (physical-space), the network connections and boundary, and its normal modes (modal space) across different 1D and 2D geometries? Can a few low-frequency modes locate the true maximum of static influence?\n\n## Model and assumption\nScalar out-of-plane displacement of identical unit masses; nearest-neighbor linear springs; zero-displacement exterior ground springs, including at notched edges; positive-definite K. Seven cases: chain, square, rectangle, L, dumbbell, weakened bond, and deterministic-seed randomized bonds. Eigenvectors satisfy K phi_n=lambda_n phi_n and are Euclidean orthonormal; all masses are 1.\n\n## Exact cross-space identity (established spectral theorem)\nFor unit force at i: I_i=||K^-1 e_i||^2 = (K^-2)ii = sum_n phi_n(i)^2 / lambda_n^2.\nFor the integrated system: sum_i I_i = Tr(K^-2)=sum_n 1/lambda_n^2.\nUnder uniform K -> a K with a>0: C_i=lambda_min^2 I_i is unchanged. The same FORMULA holds across systems; the numeric value of C_i is NOT universal across shapes.\n\n## Independent check\nFor each network, inverse-based local I is compared with modal recombination, and 3000 independent Rademacher unit-variance random force patterns are applied. E||K^-1 f||^2=Tr(K^-2). A separate K-rescaling test compares normalized profiles at scaling factor 2.7.\n\n## Results\nSeven models tested. Maximum relative deviation (modal vs direct): {maxerr:.3e}. Maximum absolute error of scale-invariant local profile under 2.7x stiffness: {maxscale:.3e}. At k=5 low modes, {len(misses5)} of seven systems failed exact-site center prediction: {', '.join(misses5) if misses5 else 'none'}. At k=20 low modes, {len(misses20)} of seven failed exact-site center prediction: {', '.join(misses20) if misses20 else 'none'}.\n\n### Important distinction\nThe identity is true by linear algebra and is not a new physical law. Reduced-mode reconstruction is approximate. Failed site predictions are reported, not suppressed. A shifted maximum in modal reconstruction is not a failure of the full identity.\n\n## Falsifiable follow-up prediction\nFor any stable linear mass-normalized network with independently measured K, M, damping and mode shapes, the correctly normalized static response must match the spectral sum within experimental measurement uncertainty. In real systems, unmeasured modes and damping/viscoelasticity cause systematic discrepancies: these must be modeled rather than called new physics. A new circumpunct-specific prediction would require a separately specified law giving an effect beyond the mechanics baseline.\n\n## Reproduction\npython circumpunct_experiment_8.py\nDependencies: numpy, scipy, matplotlib. Random seed 20261104.\n'''
(OUT/'circumpunct_experiment_8_README.md').write_text(report,encoding='utf-8')

# Exploratory out-of-sample challenge. k=10 was chosen from seven baseline
# systems before generating these 60 additional randomly varied systems.
holdout=[]
for family in ('rectangle_random','square_weak_bond','L_random','dumbbell_random'):
    for trial in range(15):
        if family=='rectangle_random':
            nx=int(RNG.integers(11,21)); ny=int(RNG.integers(8,15))
            m=make_model('holdout',rectangular(nx,ny),random_weight=True)
        elif family=='square_weak_bond':
            nx=15; ny=15
            x=int(RNG.integers(0,nx-1)); y=int(RNG.integers(0,ny))
            m=make_model('holdout',rectangular(nx,ny),changed=((x,y),(x+1,y)))
        elif family=='L_random':
            a=int(RNG.integers(6,12)); b=int(RNG.integers(6,12))
            mask={(x,y) for x,y in rectangular(17,17) if x<a or y<b}
            m=make_model('holdout',mask,random_weight=True)
        else:
            y0=int(RNG.integers(4,8)); width=int(RNG.integers(1,4))
            mask={(x,y) for x in range(19) for y in range(1,12)
                if x<=5 or x>=13 or (6<=x<=12 and y0<=y<y0+width)}
            m=make_model('holdout',mask,random_weight=True)
        K=m['K']; n=len(K)
        ev,V=la.eigh(K,check_finite=False)
        G=la.solve(K,np.eye(n),assume_a='pos',check_finite=False)
        I=(G*G).sum(axis=0)
        winners=np.flatnonzero(np.isclose(I,I.max(),rtol=1e-9,atol=1e-9))
        row={'family':family,'trial':trial+1,'nodes':n,'exact_center':str(m['coords'][int(winners[0])])}
        for k in (5,10,20):
            partial=(V[:,:k]**2/(ev[None,:k]**2)).sum(axis=1)
            pred=int(np.argmax(partial))
            row[f'pred_center_{k}']=str(m['coords'][pred])
            row[f'exact_center_hit_{k}']=int(pred in winners)
            row[f'quality_{k}']=float(I[pred]/I.max())
        holdout.append(row)
write_csv('circumpunct_experiment_8_holdout.csv',holdout)

fig,ax=plt.subplots(figsize=(7.4,4.8),dpi=160)
family_names=['rectangle_random','square_weak_bond','L_random','dumbbell_random']
for k in (5,10,20):
    rates=[100*np.mean([r[f'exact_center_hit_{k}'] for r in holdout if r['family']==fm]) for fm in family_names]
    ax.plot(range(4),rates,marker='o',label=f'{k} low modes')
ax.set(ylim=(0,105),xticks=range(4),xticklabels=['Random rectangles','Random weak bonds','Random L-shapes','Random dumbbells'],
       ylabel='Exact organizing-center location predicted (%)',
       title='Out-of-sample center prediction on 60 new networks')
ax.grid(axis='y',alpha=.2)
ax.legend()
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_8_holdout.png')
plt.close(fig)

hit10=sum(r['exact_center_hit_10'] for r in holdout)
q10=min(r['quality_10'] for r in holdout)
report_extra=(f'\n## Additional exploratory hold-out challenge\n\n'
    f'The 10-mode rule, selected after observing the original seven cases, was checked on '
    f'60 additional randomly varied networks across four graph families (15 each). '
    f'Exact-center hit rate: {hit10}/60. '
    f'The lowest quality (true influence at predicted center divided by true maximal influence) '
    f'was {q10:.6f}. This tests how far the low-mode shortcut generalizes within '
    f'the chosen sampling distribution. It does NOT validate a new law.\n')
with (OUT/'circumpunct_experiment_8_README.md').open('a',encoding='utf-8') as f:
    f.write(report_extra)

stem='circumpunct_experiment_8_'
files=[p for p in OUT.iterdir() if p.is_file() and (p.name.startswith(stem) or p.name=='circumpunct_experiment_8.py') and p.suffix in ('.png','.csv','.md','.py')]
with zipfile.ZipFile(OUT/'circumpunct_experiment_8_complete.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
    for p in files:z.write(p,arcname=p.name)

print('\nSUMMARY:')
for r in summary:
    print(f"{r['system']:<26} N={r['nodes']:3} 95% modes={r['n_modes_for_95pct_global_static_influence']:2} center={r['center_sites']:<20} MCerr={r['mc_deviation_percent']:+.2f}%")
print('max_rel_error',maxerr)
print('low5 misses',misses5)
print('low20 misses',misses20)
print('low5 mean quality',np.mean([r['relative_quality_at_predicted_center'] for r in k5]))
print('low20 mean quality',np.mean([r['relative_quality_at_predicted_center'] for r in k20]))
print('holdout hits',hit10,'/60','min_quality',q10)
print('created',len(files)+1,'files')
