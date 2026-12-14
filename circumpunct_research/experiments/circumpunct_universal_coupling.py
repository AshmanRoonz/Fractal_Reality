import numpy as np, json
from scipy.linalg import eigh
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).resolve().parent
rng=np.random.default_rng(3801)
n=8
# Each sector has an onsite oscillator; assign half of each spring energy to each endpoint.
# dE_i/dt = sum_j B_ij f_j, f_(i,j)=-k/2 (q_i-q_j)(v_i+v_j).
base=[(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4)]
bridge=(3,4)
cases={'disconnected':0.,'weak bridge':0.001,'connected':1.}
rows={}; trial_count=24; samples=512
for label,bridge_strength in cases.items():
    metrics=[]
    for s in range(trial_count):
        edges=base+([bridge] if bridge_strength else [])
        k=np.ones(len(edges)); k[:8]=rng.uniform(.5,1.5,8)
        if bridge_strength:k[-1]=bridge_strength
        B=np.zeros((n,len(edges)))
        for e,(i,j) in enumerate(edges):B[i,e]=1; B[j,e]=-1
        q=rng.normal(size=(samples,n)); v=rng.normal(size=(samples,n))
        flux=-.5*(q@B)*(v@abs(B))*k
        dE=flux@B.T
        # Verify analytic energy derivative directly from oscillator equations
        mass2=rng.uniform(.5,1.5,n)
        acc=-q*mass2-(q@B*k)@B.T
        dedirect=v*acc+mass2*q*v+(.5*(q@B)*(v@B)*k)@abs(B).T
        sing=np.linalg.svd(dE/np.sqrt(samples),compute_uv=False)
        rank=int(np.sum(sing>sing[0]*1e-10))
        split=np.array([.8]*4+[1.2]*4)
        residual=np.sqrt(np.mean((dE@split)**2))
        universal=np.sqrt(np.mean((dE@np.ones(n))**2))
        metrics.append(dict(rank=rank, nullity=n-rank, smallest_nonzero=float(sing[rank-1]), split_rms=float(residual), universal_rms=float(universal), derivative_check=float(np.max(abs(dE-dedirect)))))
    rows[label]={key:float(np.mean([m[key] for m in metrics])) for key in metrics[0]}
    rows[label]['ranks']=sorted(set(m['rank'] for m in metrics)); rows[label]['max_derivative_error']=max(m['derivative_check'] for m in metrics)
# Dynamical test: one trajectory per graph, exact oscillator solution, no external forcing
traj={}
for label,strength in cases.items():
    edges=base+([bridge] if strength else []); B=np.zeros((n,len(edges)))
    for e,(i,j) in enumerate(edges):B[i,e]=1;B[j,e]=-1
    k=np.ones(len(edges));
    if strength:k[-1]=strength
    K=np.eye(n)+(B*k)@B.T
    lam,V=eigh(K); w=np.sqrt(lam)
    q0=np.array([1.,.6,-.4,.8,0,0,0,0]); v0=np.zeros(n)
    t=np.linspace(0,100,2001)
    q=(np.cos(t[:,None]*w)*(V.T@q0)+np.sin(t[:,None]*w)*(V.T@v0)/w)@V.T
    v=(-np.sin(t[:,None]*w)*w*(V.T@q0)+np.cos(t[:,None]*w)*(V.T@v0))@V.T
    E=.5*(q*q+v*v)+(.25*(q@B)**2*k)@abs(B).T
    total=E.sum(axis=1); weighted=E@np.array([.8]*4+[1.2]*4)
    traj[label]={'max_relative_total_energy_error':float(np.max(abs(total-total[0]))/total[0]), 'max_relative_weighted_energy_change':float(np.max(abs(weighted-weighted[0]))/weighted[0]), 'max_energy_fraction_right':float(np.max(E[:,4:].sum(axis=1)/total))}
# Scattering benchmark: on-shell elastic two-species CM momenta before/after, arbitrary scattering directions.
# Ward residual = sum incoming/outgoing signed kappa*p = (kappa_A-kappa_B) delta p_A.
scat=[]
for _ in range(1024):
    p=rng.normal(size=3); r=np.linalg.norm(p); direction=rng.normal(size=3); out=r*direction/np.linalg.norm(direction)
    m1,m2=rng.uniform(.1,3,2); e1=np.sqrt(m1*m1+r*r);e2=np.sqrt(m2*m2+r*r)
    A=np.r_[e1,p]; Ap=np.r_[e1,out]; C=np.r_[e2,-p]; Cp=np.r_[e2,-out]
    scat.append([Ap-A,Cp-C])
scat=np.array(scat)
ratios=[0,.5,.8,.99,1.,1.01,1.2,1.5,2.]
ward={str(r):float(np.sqrt(np.mean(np.sum((scat[:,0]+r*scat[:,1])**2,axis=1)))/np.sqrt(np.mean(np.sum(scat[:,0]**2,axis=1)))) for r in ratios}
result={'seed':3801,'sectors':n,'random_networks_per_case':trial_count,'states_per_network':samples,'network_results':rows,'dynamical_results':traj,'scattering_events':len(scat),'normalized_ward_residual':ward,'notes':'Classical network checks only energy component; elastic scattering checks leading soft spin-2 Ward kinematics, assuming Lorentz-invariant on-shell momenta. No microscopic gravity derived.'}
(OUT/'circumpunct_universal_coupling_results.json').write_text(json.dumps(result,indent=2))
fig,ax=plt.subplots(figsize=(7,4.3)); labels=list(rows); x=np.arange(len(labels));ax.bar(x,[rows[l]['split_rms'] for l in labels]); ax.set_xticks(x,labels);ax.set_ylabel('RMS weighted energy derivative');ax.set_title('Unequal coupling across two groups');ax.set_yscale('symlog',linthresh=1e-5);fig.tight_layout();fig.savefig(OUT/'circumpunct_universal_coupling.png',dpi=160);plt.close(fig)
print(json.dumps(result,indent=2))
