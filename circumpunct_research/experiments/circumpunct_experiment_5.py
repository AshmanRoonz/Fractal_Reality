"""Circumpunct experiment 5: two-dimensional membrane, modal response,
and a position/velocity focusing demonstration.

Dependencies: numpy scipy matplotlib
Run: python circumpunct_experiment_5.py
All values use normalized lattice units; no laboratory measurements.
"""
from pathlib import Path
import csv
import numpy as np
import matplotlib.pyplot as plt
from scipy import sparse
from scipy.sparse.linalg import spsolve

OUT = Path(__file__).resolve().parent
N = 21
GAMMA = 0.003
n = np.arange(1, N + 1)
S1 = np.sqrt(2.0 / (N + 1)) * np.sin(np.pi * np.outer(n, n) / (N + 1))
U = np.einsum('im,jn->ijmn', S1, S1).reshape(N*N, N*N)
lam1 = 4.0 * np.sin(n*np.pi / (2*(N+1)))**2
lam = (lam1[:, None] + lam1[None, :]).reshape(-1)
weights = U**2
static_scores = (weights / lam[None,:]**2).sum(axis=1).reshape(N,N)

def modal_frequency(m, n):
    return float(np.sqrt(lam[(m-1)*N+(n-1)]))

def dynamical_scores(omega, gamma=GAMMA):
    return (weights / ((lam[None,:]-omega**2)**2 + (gamma*omega)**2)).sum(axis=1).reshape(N,N)

center = (10,10) # 11th grid point on either axis, x=y=0.5
quarter = (5,5) # 6th grid point, x=y=6/22 ~0.273
omega11, omega22 = modal_frequency(1,1), modal_frequency(2,2)
dyn11 = dynamical_scores(omega11)
dyn22 = dynamical_scores(omega22)

E = np.ones(N)
L1 = sparse.diags((-E[:-1], 2*E, -E[:-1]), (-1,0,1), format='csr')
K = sparse.kronsum(L1,L1, format='csc')

def direct_score(site, omega=None):
    j = site[0]*N+site[1]
    f = np.zeros(N*N)
    f[j] = 1
    if omega is None:
        z = spsolve(K, f)
    else:
        H = K + (-omega**2 + 1j*GAMMA*omega)*sparse.eye(N*N, format='csc')
        z = spsolve(H,f)
    return float(np.vdot(z,z).real)

rows = []
for label, site in [('center',center),('quarter_point',quarter)]:
    for test, predicted, omega in [('static',static_scores[site],None),
                                   ('mode_11',dyn11[site],omega11),
                                   ('mode_22',dyn22[site],omega22)]:
        validated=direct_score(site,omega)
        assert np.isclose(predicted,validated,rtol=1e-8)
        rows.append((label,test,float(predicted),validated))

with (OUT/'circumpunct_experiment_5_results.csv').open('w',newline='') as fh:
    writer=csv.writer(fh)
    writer.writerow(['source','test','modal_expansion_response','direct_solver_response'])
    writer.writerows(rows)

for title, data, filename in [
    ('Static influence: spatial map',static_scores,'circumpunct_static_influence.png'),
    ('Mode (2,2): source-location response',dyn22,'circumpunct_mode22_response.png')
]:
    plt.figure(figsize=(6.2,5.7))
    # Each heatmap is a distinct figure, not a multi-panel subplot.
    plt.imshow(data.T,origin='lower',extent=(1,N,1,N),interpolation='nearest')
    plt.scatter([11],[11],marker='x',label='Geometric center')
    plt.scatter([6],[6],marker='o',facecolors='none',label='Quarter-region test site')
    plt.colorbar(label='Squared displacement response (model units)')
    plt.title(title)
    plt.xlabel('Grid coordinate x')
    plt.ylabel('Grid coordinate y')
    plt.legend(loc='upper center',bbox_to_anchor=(0.5,-0.14),ncol=2,fontsize=8)
    plt.tight_layout(rect=(0,0.07,1,1))
    plt.savefig(OUT/filename,dpi=175)
    plt.close()

# Exact focusing identity, with independent 1D initial states.
# x0 in [-1,1], v0 = -x0/T; at t=T every x=0 but velocities remain distinct.
T=1.0
x0=np.linspace(-1,1,9)
v0=-x0/T
assert np.allclose(x0+v0*T,0)
assert np.ptp(v0)==2
assert np.isclose(np.linalg.det(np.array([[1,T],[0,1]])),1)

print('Validated numerical rows:')
for row in rows:
    print(row)
print('D22 quarter/center:',dyn22[quarter]/dyn22[center])
print('Nonzero normal-mode overlaps at center:',int((weights[center[0]*N+center[1]]>1e-18).sum()))
print('Nonzero normal-mode overlaps at quarter:',int((weights[quarter[0]*N+quarter[1]]>1e-18).sum()))
print('Focusing test: positions at T:',x0+v0*T)
print('Focusing test: final velocities:',v0)
print('Phase-space Jacobian determinant: 1')
