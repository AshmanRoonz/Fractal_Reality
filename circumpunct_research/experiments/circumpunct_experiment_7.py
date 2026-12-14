#!/usr/bin/env python3
"""Circumpunct Physics - Experiment 7: one altered connection, fixed boundary.

Deterministic numerical experiment on a fixed-edge square network of 17x17
scalar out-of-plane degrees of freedom. Every interior point has unit mass;
unit-strength springs connect nearest neighbors, with fixed-zero boundary
nodes supplying any missing neighbors. Only the stiffness of the horizontal
bond (8,7)<->(9,7) is varied. Coordinates are zero-based (x,y).

Prediction 1: first-order eigenvalue shift of a NONDEGENERATE mode n:
    delta_lambda_n = delta_k * (phi_n[p]-phi_n[q])**2
where mode phi_n is unit Euclidean norm and mass M=I.

Prediction 2: a static influence center can move as a result of altering
one connection, with identical outer boundary and geometry. The influence
metric is I(i) = sum_j (K^{-1}[j,i])**2 (squared static displacement norm
under a unit point force at i).

These are predictions of ordinary linear network mechanics, not evidence
for a new fundamental physical law.

Dependencies: numpy, scipy, matplotlib. Run: python circumpunct_experiment_7.py
Outputs are written alongside this script.
"""
from pathlib import Path
import csv
import numpy as np
from scipy import sparse
from scipy.linalg import eigh
from scipy.optimize import brentq
from scipy.sparse.linalg import splu
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

N = 17
D = N*N
OUT = Path(__file__).resolve().parent


def ix(x, y):
    return y*N + x


def make_K():
    """Nearest-neighbor spring stiffness with zero-displacement boundary."""
    k = sparse.lil_matrix((D,D), dtype=float)
    for y in range(N):
        for x in range(N):
            i=ix(x,y)
            # All four springs exist; missing interior neighbors end at a
            # fixed displacement-zero outer boundary.
            k[i,i] = 4.0
            if x + 1 < N:
                j = ix(x+1,y)
                k[i,j] = -1.0
                k[j,i] = -1.0
            if y + 1 < N:
                j = ix(x,y+1)
                k[i,j] = -1.0
                k[j,i] = -1.0
    return k.tocsc()


K0 = make_K()
K0_dense = K0.toarray()
p, q = ix(8,7), ix(9,7)
center = ix(8,8)
b = np.zeros(D)
b[p], b[q] = 1.0, -1.0
BB = np.outer(b,b)
G0 = splu(K0).solve(np.eye(D))
I0 = np.sum(G0**2, axis=1)
Gb = G0 @ b
bGb = b @ Gb
G0Gb = G0 @ Gb
Gb2 = Gb @ Gb


def green_updated(k):
    """Exact rank-one inverse update (Sherman-Morrison)."""
    delta = k-1.0
    alpha = delta/(1.0+delta*bGb)
    return G0 - alpha*np.outer(Gb,Gb)


def influence_updated(k):
    """Exact static influence under one edge-stiffness update."""
    delta=k-1.0
    alpha=delta/(1.0+delta*bGb)
    return I0-2.0*alpha*Gb*G0Gb+(alpha**2)*(Gb**2)*Gb2


def phi(n,m):
    """Analytic fixed-edge network eigenmode (unit Euclidean norm)."""
    v=np.array([
        2.0/(N+1)*np.sin(n*np.pi*(x+1)/(N+1))*np.sin(m*np.pi*(y+1)/(N+1))
        for y in range(N) for x in range(N)
    ])
    return v / np.linalg.norm(v)


MODES = {(1,1):phi(1,1), (2,2):phi(2,2)}
EIG0 = {key: float(vec @ (K0_dense@vec)) for key,vec in MODES.items()}
SENS = {key:float((b@vec)**2) for key,vec in MODES.items()}


def exact_mode(k, key):
    """Identify the perturbed normal mode by maximal overlap, not rank."""
    evals, evecs=eigh(K0_dense+(k-1.0)*BB, subset_by_index=(0, 13), check_finite=False)
    overlaps=np.abs(evecs.T@MODES[key])
    j=int(np.argmax(overlaps))
    return float(evals[j]),float(overlaps[j])


def winner(k):
    value=influence_updated(k)
    j=int(np.argmax(value))
    return j%N,j//N,float(value[j])


critical_k=brentq(lambda k:influence_updated(k)[p]-influence_updated(k)[center],0.1,1.0,xtol=1e-13)
# Independent numerical checks: low-rank inverse and direct factorization
verification=[]
for k in (1.0,0.9,0.4,0.1):
    Kd=K0+(k-1.0)*sparse.csc_matrix(BB)
    direct=splu(Kd).solve(np.eye(D))
    sm=green_updated(k)
    err=float(np.max(np.abs(direct-sm)))
    residual=float(np.max(np.abs(Kd@sm-np.eye(D))))
    verification.append((k,err,residual))
    assert err < 1e-10 and residual < 1e-10
    assert np.allclose(np.sum(direct**2,axis=1),influence_updated(k),atol=1e-10)

# Sweep spring strength: 1 -> 0.1 (90% weakening). Leave all geometry fixed.
k_values=np.array(sorted(set([*np.linspace(.1,1.0,46), critical_k, .4, .42, .5, .9])))
rows=[]
for k in k_values:
    I=influence_updated(k)
    wx,wy,winf=winner(k)
    r={'spring_stiffness':round(float(k),12),
       'fraction_of_original':round(float(k),12),
       'delta_k':round(float(k-1),12),
       'peak_x':wx,'peak_y':wy,
       'peak_influence':winf,
       'central_influence':float(I[center]),
       'adjacent_influence':float(I[p]),
       'adjacent_minus_center':float(I[p]-I[center])}
    for key, vec in MODES.items():
        label=f'{key[0]}{key[1]}'
        eig,ov=exact_mode(k,key)
        r[f'lambda_{label}']=eig
        r[f'delta_lambda_{label}_exact']=eig-EIG0[key]
        r[f'delta_lambda_{label}_first_order']=(k-1.0)*SENS[key]
        r[f'mode_overlap_{label}']=ov
    rows.append(r)

with (OUT/'circumpunct_experiment_7_results.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

# Plot original and weakened static influence maps, separately.
for k,label in [(1.0,'original'),(.1,'weakened')]:
    field=influence_updated(k).reshape((N,N))
    fig,ax=plt.subplots(figsize=(6,5.2),dpi=150)
    im=ax.imshow(field,origin='lower',extent=[-.5,N-.5,-.5,N-.5])
    fig.colorbar(im,ax=ax,label='Static influence  ||K$^{-1}$ e$_i$||$^2$')
    ax.plot([8,9],[7,7],linewidth=3,marker='o',label='Altered bond')
    ax.scatter([8],[8],s=95,marker='x',label='Geometric center')
    wx,wy,_=winner(k)
    ax.scatter([wx],[wy],s=155,marker='*',label=f'Influence maximum ({wx}, {wy})')
    ax.set(xlabel='x grid index',ylabel='y grid index',title=f'Static influence map | bond stiffness k={k:.1f}')
    ax.legend(loc='upper left',fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT/f'circumpunct_experiment_7_{label}_map.png')
    plt.close(fig)

# Plot change in static influence as path stiffness changes.
curve_k=np.linspace(.1,1.,250)
cent=np.array([influence_updated(k)[center] for k in curve_k])
neighbor=np.array([influence_updated(k)[p] for k in curve_k])
fig,ax=plt.subplots(figsize=(7,4.5),dpi=160)
ax.plot(curve_k,cent,label='Original center (8,8)',linewidth=2.2)
ax.plot(curve_k,neighbor,label='Bond-adjacent site (8,7)',linewidth=2.2)
ax.axvline(critical_k,linestyle=':',label=f'Predicted crossover: {critical_k:.4f}')
ax.set(xlabel='Remaining stiffness of the one changed connection (original = 1)',
       ylabel='System-wide squared static displacement',
       title='One internal connection changes the influence center')
ax.legend()
ax.grid(alpha=.2)
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_7_center_transition.png')
plt.close(fig)

# Frequency shift: exact versus first-order predictions. For clarity show
# separate normalized sensitivities (relative changes of squared frequencies).
fig,ax=plt.subplots(figsize=(7,4.5),dpi=160)
for key in ((1,1),(2,2)):
    tag=f'{key[0]}{key[1]}'
    exact=np.array([r[f'delta_lambda_{tag}_exact']/EIG0[key] for r in rows])*100
    approx=np.array([r[f'delta_lambda_{tag}_first_order']/EIG0[key] for r in rows])*100
    ax.plot(k_values,exact,label=f'Mode ({key[0]},{key[1]}), exact')
    ax.plot(k_values,approx,'--',label=f'Mode ({key[0]},{key[1]}), first-order')
ax.set(xlabel='Remaining stiffness of changed bond',
       ylabel='Change in squared frequency, Δω²/ω₀² (%)',
       title='Connectivity affects different modes by different amounts')
ax.legend(fontsize=8)
ax.grid(alpha=.2)
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_7_mode_shifts.png')
plt.close(fig)

print('EXPERIMENT 7: ONE-BOND REORGANIZATION')
print('nodes:',D,' changed bond:',(8,7),(9,7),' original center:',(8,8))
print('critical k:',f'{critical_k:.12f}')
print('stiffness 1.0 winner',winner(1.0),'stiffness 0.1 winner',winner(0.1))
print('baseline Icenter:',f'{I0[center]:.9f}','baseline Iadjacent:',f'{I0[p]:.9f}')
print('weak Icenter:',f'{influence_updated(.1)[center]:.9f}','weak Iadjacent:',f'{influence_updated(.1)[p]:.9f}')
for key in ((1,1),(2,2)):
    eig,overlap=exact_mode(.9,key)
    print('mode',key,'lambda0=',f'{EIG0[key]:.10f}','small delta exact=',f'{eig-EIG0[key]:.10g}',
          'first order=',f'{-.1*SENS[key]:.10g}','overlap=',f'{overlap:.10f}')
for k,err,res in verification:
    print('verify k=',k,'max inverse difference=',f'{err:.3e}', 'max residual=',f'{res:.3e}')
print('files:')
for file in sorted(OUT.glob('circumpunct_experiment_7_*')):
    print(' ',file.name,round(file.stat().st_size/1024,1),'KiB')
