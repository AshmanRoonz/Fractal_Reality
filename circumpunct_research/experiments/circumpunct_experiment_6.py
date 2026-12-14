"""Experiment 6: symmetry-protected and symmetry-broken membrane excitation.

Numerically solves eigenmodes for a fixed-boundary square, 23x23 mass-spring
lattice (units: masses=1, nominal neighboring spring constant=1).
All numerical results are simulations, not physical experiments.

Run: python circumpunct_experiment_6.py
Requires numpy, scipy, matplotlib.
"""
from pathlib import Path
import csv
import numpy as np
import matplotlib.pyplot as plt
from scipy import sparse
from scipy.sparse.linalg import eigsh

OUT = Path(__file__).resolve().parent
N = 23
NODES = N*N
rng = np.random.default_rng(20261104)
center = (12,12) # 1-based indices at x=y=12/24=1/2
quarter = (6,6) # x=y=6/24=1/4
x_positions = (np.arange(N)+1)/(N+1)
index = lambda i,j : i*N+j
ci,cj = center[0]-1, center[1]-1
qi,qj = quarter[0]-1, quarter[1]-1
C = index(ci,cj)
Q = index(qi,qj)
xx, yy = np.meshgrid(x_positions, x_positions, indexing='ij')
phi11 = (np.sin(np.pi*xx)*np.sin(np.pi*yy)).ravel()
phi22 = (np.sin(2*np.pi*xx)*np.sin(2*np.pi*yy)).ravel()
phi11 /= np.linalg.norm(phi11)
phi22 /= np.linalg.norm(phi22)

# Model (discrete divergence-form tension operator): bonds connect nearest
# neighbors; missing neighbors are fixed anchors at the membrane boundary.
# Perturb each bond stiffness independently using N(1,sigma), clipped positive.
def build_K(sigma: float):
    diag = np.zeros(NODES)
    rows=[]; cols=[]; data=[]
    for i in range(N):
        for j in range(N):
            idx=index(i,j)
            for di,dj in ((1,0),(0,1)):
                ii,jj=i+di,j+dj
                if ii<N and jj<N:
                    other=index(ii,jj)
                    w=max(0.2,1.0+sigma*rng.standard_normal()) if sigma else 1.0
                    diag[idx]+=w; diag[other]+=w
                    rows.extend((idx,other)); cols.extend((other,idx)); data.extend((-w,-w))
            # Boundary anchors at four sides. Two interior neighbors
            # are already counted via bonds, so only missing ones are added.
            for is_boundary in (i==0,i==N-1,j==0,j==N-1):
                if is_boundary:
                    w=max(0.2,1.0+sigma*rng.standard_normal()) if sigma else 1.0
                    diag[idx]+=w
    rows.extend(range(NODES)); cols.extend(range(NODES)); data.extend(diag)
    return sparse.coo_matrix((data,(rows,cols)),shape=(NODES,NODES)).tocsr()

def get_target_mode(K):
    values, vectors=eigsh(K,k=7,which='SM',tol=1e-10,maxiter=5000)
    overlaps=np.abs(vectors.T @ phi22)
    idx=int(np.argmax(overlaps))
    vec=vectors[:,idx]
    if vec[Q] < 0: vec=-vec
    return float(values[idx]), vec, float(overlaps[idx])

baseK=build_K(0)
lambda22, base_mode, base_overlap = get_target_mode(baseK)
assert base_overlap > 0.99999999
assert np.isclose(base_mode[C],0,atol=1e-11)
assert np.isclose(lambda22,8*np.sin(np.pi/24)**2,rtol=1e-10)

# Use resonant single-mode projection: for unit point-force input at site i,
# amplitude of mode (2,2) proportional to modal value phi22(i).
# In a forced damped system, modal response is q22=phi22(i) F /D22(omega).
# At the same resonance and damping, the |q22|^2 ratios are phi22(i)^2 ratios.
ideal_sites=[('center',0.5,0.5),('shift_x_only',0.5+1/24,0.5),
             ('shift_both_one_grid',0.5+1/24,0.5+1/24),
             ('shift_both_two_grids',0.5+2/24,0.5+2/24),
             ('quarter_point',0.25,0.25)]
rows=[]
for label,x,y in ideal_sites:
    val=float(np.sin(2*np.pi*x)*np.sin(2*np.pi*y))
    numerical=val**2
    rows.append({'case':'ideal_positions','disorder_pct':0,'site':label,
                 'x_fraction':x,'y_fraction':y,'relative_mode22_energy':numerical,
                 'relative_amplitude':abs(val),'overlap_with_ideal':1.0})

# Numerical symmetry-breaking: spatial random variation in bond stiffness.
trials=60
statistics={}
examples={}
for sigma in [0.01,0.03,0.05,0.10]:
    amp_ratios=[]
    intensity_ratios=[]
    overlaps=[]
    for trial in range(trials):
        K=build_K(sigma)
        lam,mode,ov=get_target_mode(K)
        ratio=abs(mode[C]/mode[Q])
        amp_ratios.append(float(ratio))
        intensity_ratios.append(float(ratio**2))
        overlaps.append(ov)
        rows.append({'case':'random_tension','disorder_pct':sigma*100,'site':f'trial_{trial+1}',
                     'x_fraction':0.5,'y_fraction':0.5,
                     'relative_mode22_energy':float(ratio**2),
                     'relative_amplitude':float(ratio),'overlap_with_ideal':ov})
        if sigma == 0.10 and trial==0:
            examples['perturbed_mode']=mode.reshape(N,N)
    statistics[sigma]={
        'median_amp_ratio':float(np.median(amp_ratios)),
        'p90_amp_ratio':float(np.percentile(amp_ratios,90)),
        'median_intensity_ratio':float(np.median(intensity_ratios)),
        'p90_intensity_ratio':float(np.percentile(intensity_ratios,90)),
        'median_overlap':float(np.median(overlaps)),
        'max_intensity_ratio':float(max(intensity_ratios)),
    }

assert all(v['median_overlap']>0.90 for v in statistics.values())
with (OUT/'circumpunct_experiment_6_results.csv').open('w',newline='') as fh:
    writer=csv.DictWriter(fh,fieldnames=list(rows[0].keys()))
    writer.writeheader();writer.writerows(rows)

# Image 1: ideal modal coupling intensity across excitation locations.
ideal_map=np.sin(2*np.pi*xx)**2*np.sin(2*np.pi*yy)**2
fig,ax=plt.subplots(figsize=(6.2,5.5))
im=ax.imshow(ideal_map.T,origin='lower',extent=[0,1,0,1],vmin=0,vmax=1,interpolation='nearest')
ax.axvline(0.5,linestyle='--',lw=1.5,color='white')
ax.axhline(0.5,linestyle='--',lw=1.5,color='white')
ax.plot(0.5,0.5,'o',color='white',mec='black',markersize=8,label='Geometric center (node)')
ax.plot(0.25,0.25,'x',color='white',markersize=10,mew=2,label='Quarter point (antinode)')
ax.set_title('Ideal membrane (2,2): mode coupling vs force location')
ax.set_xlabel('Excitation location: x/L');ax.set_ylabel('Excitation location: y/L')
fig.colorbar(im,ax=ax,label='Relative resonant modal response (squared)')
ax.legend(loc='upper center',bbox_to_anchor=(0.5,-0.15),fontsize=8)
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_6_symmetry.png',dpi=180,bbox_inches='tight')
plt.close(fig)

# Image 2: how symmetry-breaking increases leakage to the ideally forbidden mode.
fig,ax=plt.subplots(figsize=(6.2,4.5))
xs=np.array([0,1,3,5,10])
med=np.array([0]+[statistics[s]['median_intensity_ratio'] for s in [0.01,0.03,0.05,0.10]])
p90=np.array([0]+[statistics[s]['p90_intensity_ratio'] for s in [0.01,0.03,0.05,0.10]])
ax.plot(xs,med*100,marker='o',label='Median across 60 membranes')
ax.plot(xs,p90*100,marker='s',linestyle='--',label='90th percentile')
ax.set_xlabel('Random bond-stiffness variation (standard deviation, %)')
ax.set_ylabel('Center excitation / quarter excitation (mode energy, %)')
ax.set_title('Symmetry breaking unlocks coupling to mode (2,2)')
ax.legend()
ax.grid(alpha=0.2)
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_6_disorder.png',dpi=180)
plt.close(fig)

print('N=',N,'lambda22=',lambda22,'overlap=',base_overlap)
for row in rows[:5]:print('ideal',row['site'],round(row['relative_mode22_energy'],8))
for s,v in statistics.items():print('DISORDER',s, v)
print('Outputs:',[(p.name,p.stat().st_size) for p in OUT.glob('circumpunct_experiment_6*')])
