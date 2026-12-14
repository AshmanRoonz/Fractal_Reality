"""A toy model of relational boundaries and emergent collective coherence.

Run: python centers_to_wholeness.py
Requires: numpy, matplotlib
Outputs: relational_boundary.png and emergent_coherence.png

This is an illustration of the proposed ontology, not a proof of it.
"""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

ROOT = Path(__file__).resolve().parent

# An unbounded 3D ambient space and seven zero-dimensional centers.
# The six surrounding centers are at distance 2 along the coordinate axes.
centers = np.array([
    [0., 0., 0.],
    [2., 0., 0.], [-2., 0., 0.],
    [0., 2., 0.], [0., -2., 0.],
    [0., 0., 2.], [0., 0., -2.],
])

# Center 0's nearest-center cell is exactly the cube [-1, 1]^3.
# Because each axial neighbor imposes one inequality:
# |x| <= 1, |y| <= 1, |z| <= 1.
volume = 2**3

# Verify the exact cube condition on sampled 3D points.
rng = np.random.default_rng(2026)
test_points = rng.uniform(-3, 3, size=(100_000, 3))
d2 = ((test_points[:, None, :] - centers[None, :, :])**2).sum(axis=2)
assigned_center = np.argmin(d2, axis=1)
in_cube = np.all(np.abs(test_points) <= 1, axis=1)
assert np.array_equal(assigned_center == 0, in_cube), 'Unexpected Voronoi cell'

# Render the boundary cell, its relational neighbors, and convergence vectors.
fig = plt.figure(figsize=(9, 8), constrained_layout=True)
ax = fig.add_subplot(111, projection='3d')
ax.set_title('Relational boundary: seven points define a finite central cell', pad=20)
verts = np.array([
    [-1,-1,-1],[-1,-1,1],[-1,1,-1],[-1,1,1],
    [1,-1,-1],[1,-1,1],[1,1,-1],[1,1,1],
], dtype=float)
faces_idx = [[0,2,3,1], [4,5,7,6], [0,1,5,4], [2,6,7,3], [0,4,6,2], [1,3,7,5]]
faces = [verts[ind] for ind in faces_idx]
poly = Poly3DCollection(faces, alpha=.12, edgecolors='tab:blue', linewidths=1.6)
poly.set_facecolor('tab:cyan')
ax.add_collection3d(poly)
ax.scatter(*centers[0], s=95, label='Central point', color='tab:orange')
ax.scatter(centers[1:,0], centers[1:,1], centers[1:,2],
           s=55, label='Surrounding points', color='tab:blue')
for c in centers[1:]:
    ax.plot([0,c[0]], [0,c[1]], [0,c[2]], linestyle=':', alpha=.6, color='tab:gray')
for p in [[.65,.35,.55],[-.65,.6,-.25],[.55,-.5,-.65]]:
    p=np.array(p)
    ax.quiver(*p, *(-.7*p), color='tab:green', arrow_length_ratio=.25, linewidth=2)
ax.set(xlabel='x',ylabel='y',zlabel='z',xlim=(-2.25,2.25),ylim=(-2.25,2.25),zlim=(-2.25,2.25))
ax.set_box_aspect((1,1,1))
ax.view_init(elev=19,azim=37)
ax.legend(loc='upper left')
fig.savefig(ROOT/'relational_boundary.png', dpi=180)
plt.close(fig)

# Coupled phases model coordination that no center produces in isolation.
# Star graph: central center exchanges signals with each surrounding center.
n = len(centers)
W = np.zeros((n,n))
W[0,1:]=1
W[1:,0]=1
D = W.sum(axis=1)
initial_theta = np.array([0., .9, -1.1, 1.8, -2.0, .5, -.7])
omega = np.array([0.00, .12, -.09, .16, -.12, .06, -.06])
dt, T = .01, 20.
times = np.linspace(0., T, round(T/dt)+1)

def order_parameter(theta):
    return abs(np.exp(1j*theta).mean())

def phase_rate(theta, K):
    return omega + K*(W*np.sin(theta[None,:]-theta[:,None])).sum(axis=1)/D

def run_oscillators(K):
    theta = initial_theta.copy()
    R=np.empty(len(times))
    for k,t in enumerate(times):
        R[k]=order_parameter(theta)
        if k == len(times)-1: break
        k1=phase_rate(theta,K)
        k2=phase_rate(theta+dt*k1/2,K)
        k3=phase_rate(theta+dt*k2/2,K)
        k4=phase_rate(theta+dt*k3,K)
        theta += dt*(k1+2*k2+2*k3+k4)/6
    return R

R_uncoupled = run_oscillators(0.)
R_coupled = run_oscillators(3.)

fig,ax=plt.subplots(figsize=(9,5.2), constrained_layout=True)
ax.plot(times, R_coupled, label='Relational coupling (K=3)', linewidth=2)
ax.plot(times, R_uncoupled, label='No coupling (K=0)', linewidth=2)
ax.set(xlabel='Time (model units)',ylabel='Collective coherence R',
       title='Emergence of collective coordination through interaction',ylim=(0,1.05))
ax.grid(alpha=.2)
ax.legend()
fig.savefig(ROOT/'emergent_coherence.png',dpi=180)
plt.close(fig)

print('Finite central cell: [-1,1]^3')
print('Central cell volume:', volume)
print('Random samples verifying Voronoi cell:', len(test_points))
print('R at t=0: %.6f' % R_coupled[0])
print('R at t=20 with coupling: %.6f' % R_coupled[-1])
print('R at t=20 without coupling: %.6f' % R_uncoupled[-1])
print('Files:',ROOT/'relational_boundary.png', ROOT/'emergent_coherence.png')
