"""Experiment 39: numerical tests of the soft-spin-2 conservation constraint.
Reproduces restricted consequences of Hertzberg & Sandora (2017), arXiv:1704.05071.
All quantities dimensionless. No GR/QFT derivation or amplitude calculation.
"""
import numpy as np, json
from scipy.optimize import brentq
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).resolve().parent
rng=np.random.default_rng(3917)
N=512
# m parameter denotes rest energy; c is limiting velocity only if beta=0.
def z(p,par):
    m,c,b=par; s=p@p
    return np.r_[np.sqrt(m*m+c*c*s+b*s*s),(c*c+2*b*s)*p]
def energy(p,par): return z(p,par)[0]
def scatter(a,b,n):
    events=[]; attempts=0
    while len(events)<n:
        attempts+=1
        p,q=rng.normal(size=(2,3)); P=p+q; E=energy(p,a)+energy(q,b)
        d=rng.normal(size=3); d/=np.linalg.norm(d)
        def f(r): return energy(P/2+r*d,a)+energy(P/2-r*d,b)-E
        if f(0)>=0: continue
        hi=2.
        while f(hi)<0: hi*=2
        r=brentq(f,0,hi,xtol=1e-13)
        p2=P/2+r*d; q2=P/2-r*d
        events.append((p,q,p2,q2))
    return events

def scenario(params,pairs):
    blocks=[]; errors=[]
    for i,j in pairs:
        for p,q,p2,q2 in scatter(params[i],params[j],N):
            row=np.zeros((4,len(params)))
            row[:,i]=z(p2,params[i])-z(p,params[i]); row[:,j]=z(q2,params[j])-z(q,params[j]); blocks.append(row)
            errors.append([abs(row[0].sum()),np.linalg.norm(p2+q2-p-q)])
    blocks=np.array(blocks); train=blocks[::2].reshape(-1,len(params)); test=blocks[1::2]
    # Fit constant couplings with mean=1 (exclude trivial zero solution).
    # For N species, last coupling = N - sum(others).
    n=len(params); base=np.ones(n); B=np.vstack([np.eye(n-1),-np.ones(n-1)])
    theta=np.linalg.lstsq(train@B,-train@base,rcond=None)[0]; k=base+B@theta
    def rms(k): return float(np.sqrt(np.mean(np.sum((test@k)**2,axis=1))))
    scale=float(np.sqrt(np.mean(np.sum(test**2,axis=(1,2)))))
    return dict(events=len(blocks),couplings=k.tolist(),relative_rms_equal=rms(base)/scale,relative_rms_fitted=rms(k)/scale,energy_error=float(np.max(np.array(errors)[:,0])),momentum_error=float(np.max(np.array(errors)[:,1])))
# The massless species has c=1. Rest energies A,B = 0.7, 1.3.
base=[(.7,1.,0.),(1.3,1.,0.),(0.,1.,0.)]
configs={'common speed':base,'different speeds':[(.7,.8,0.),(1.3,1.2,0.),base[2]],'quartic deformation':[(.7,1.,.05),(1.3,1.,.08),base[2]],'different speeds + quartic':[(.7,.8,.05),(1.3,1.2,.08),base[2]]}
results={name:scenario(par,[(0,1),(0,2),(1,2)]) for name,par in configs.items()}
# Independent symbolic test: (kappa/2) dK/dp = kappa*c_g^2*p; for K=b+sum a_n p^(2n), n a_n must vanish except n=1.
import sympy as sp
p=sp.symbols('p'); coeff=sp.symbols('a1:6'); K=sum(c*p**(2*(i+1)) for i,c in enumerate(coeff)); eq=sp.Poly(sp.diff(K,p)/2-p,p); sol=sp.solve(eq.all_coeffs(),coeff)
# Newtonian counterexample with elastic scattering constructed in COM frame, preserving kinetic energy and momentum.
newt=[]; M1,M2=.7,1.3
for _ in range(1024):
    p,q=rng.normal(size=(2,3)); P=p+q; rel=p-M1/(M1+M2)*P; d=rng.normal(size=3); d/=np.linalg.norm(d); rel2=np.linalg.norm(rel)*d
    p2=M1/(M1+M2)*P+rel2; q2=M2/(M1+M2)*P-rel2
    # kappa=0, g_i=M_i/E_i, zeta=(E_i,E_i*v_i) -> (M_i,p_i)
    def weighted(p,M):
        E=1+p@p/(2*M); v=p/M
        return (M/E)*np.r_[E,E*v]
    residual=weighted(p2,M1)+weighted(q2,M2)-weighted(p,M1)-weighted(q,M2)
    newt.append(np.linalg.norm(residual))
# Galilean branch with a=2, Q=M; hard massless mode E=p cannot satisfy 2Q E=p²+b for all p.
ps=np.linspace(.1,3,256); coeff_fit=np.linalg.lstsq(np.c_[2*ps,np.ones_like(ps)],ps**2,rcond=None)[0]; hard_resid=np.sqrt(np.mean((np.c_[2*ps,np.ones_like(ps)]@coeff_fit-ps**2)**2))/np.sqrt(np.mean(ps**4))
report=dict(seed=3917,events_per_pair=N,scenarios=results,polynomial_solution={str(k):str(v) for k,v in sol.items()},newtonian=dict(events=1024,max_residual=float(max(newt)),hard_massless_best_relative_rms=float(hard_resid)),assumptions='isotropic dispersion, elastic scattering, neutral constant-coupling soft Ward test; no full scattering amplitudes; mean coupling fixed to one; Galilean branch uses conserved mass charge')
(OUT/'circumpunct_soft_gravity_results.json').write_text(json.dumps(report,indent=2))
fig,ax=plt.subplots(figsize=(9,4.8)); labels=list(results); x=np.arange(len(labels)); w=.34
ax.bar(x-w/2,[max(results[k]['relative_rms_equal'],1e-16) for k in labels],w,label='Equal coupling'); ax.bar(x+w/2,[max(results[k]['relative_rms_fitted'],1e-16) for k in labels],w,label='Best fitted coupling'); ax.set_yscale('log'); ax.set_xticks(x,labels,rotation=12,ha='right'); ax.set_ylabel('Held-out relative RMS residual'); ax.set_title('Soft spin-2 consistency: dispersion and coupling'); ax.legend(); ax.grid(axis='y',alpha=.2); fig.tight_layout(); fig.savefig(OUT/'circumpunct_soft_gravity_test.png',dpi=180)
print(json.dumps(report,indent=2))
