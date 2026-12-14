"""Experiment 37. Classical relative locking and published one-loop RG benchmark.
Roy, Juricic, Herbut arXiv:1510.07650, velocity equations and eqs. 13-14;
charged bosons and fermions, g=0, D=3, NF=NB=1. Fixed-alpha is a diagnostic,
not a self-consistent RG flow. Dimensionless speeds, alpha=0.02 initially.
"""
import numpy as np, json
from scipy.integrate import solve_ivp
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
out=Path(__file__).parent
c0=np.array([0.8,1.2,1.0]); alpha0=.02
# use s=log(1+ell) so we can resolve very large RG times.
def rhs(s,y,mode):
    f,b,c,a=y; r=f/c; t=b/c
    if mode=='free': return np.zeros(4)
    df=4*a*f/(3*(1+r)**2)*(1+2*r+r*r-4*r**3)
    db=4*a*f/(15*(1+t)**2)*(23-14*t-21*t*t+12*t**3)
    dc=-2/3*a*c*((1-r*r)+c*f/b**2*(c*c/b**2-1))
    da=-4/3*a*a*(1+c**3*f/b**4) if mode=='running' else 0.
    return np.exp(s)*np.array([df,db,dc,da])
# fixed-alpha needs only moderate scales to avoid stiffness
ells=np.array([0,10,30,60,100,140,1e3,1e4,1e6]); curves={}
for mode in ['running','fixed','free']:
    e=ells if mode!='fixed' else ells[:6]
    sol=solve_ivp(lambda s,y:rhs(s,y,mode),(0,np.log1p(e[-1])),[*c0,alpha0],t_eval=np.log1p(e),rtol=1e-10,atol=1e-12,method='Radau')
    assert sol.success
    curves[mode]=[dict(ell=float(t),speeds=v[:3].tolist(),alpha=float(v[3]),relative_spread=float(np.ptp(v[:3])/np.mean(v[:3]))) for t,v in zip(e,sol.y.T)]
# Robustness over 6 initial orderings of three initial velocities
from itertools import permutations
rob=[]
for start in permutations(c0):
    sol=solve_ivp(lambda s,y:rhs(s,y,'running'),(0,np.log1p(140)),[*start,alpha0],rtol=1e-10,atol=1e-12,method='Radau')
    assert sol.success
    end=sol.y[:3,-1]; rob.append(dict(start=list(start),end=end.tolist(),spread=float(np.ptp(end)/np.mean(end))))
# Classical action: 1/2 dot phi^2 -1/2 grad phi C^2 grad phi -1/2 phi^T M phi
# common mediator x0 (speed 1.0), two local sectors speeds .8,1.2.
# relative springs through mediator preserve common shift but gap relative modes.
C=np.diag(c0**2); B=np.array([[1,0,-1],[0,1,-1]],float); M=.25*B.T@B
ks=np.logspace(-3,1,180)
vals=np.array([np.linalg.eigvalsh(k*k*C+M) for k in ks]); omega=np.sqrt(np.maximum(vals,0))
cl=dict(bare_speeds=c0.tolist(),gap_frequencies=np.sqrt(np.maximum(np.linalg.eigvalsh(M),0)).tolist(),predicted_acoustic_speed=float(np.sqrt(np.mean(c0**2))),measured_acoustic_speed=float(omega[0,0]/ks[0]))
# derivative-only coupling preserves all three gapless modes, but generally distinct speeds.
Cder=C+.25*B.T@B; cl['derivative_coupled_speeds']=np.sqrt(np.linalg.eigvalsh(Cder)).tolist()
res=dict(model='published one-loop charged boson/fermion/gauge velocity flow with g=0; independent classical Gaussian comparison',curves=curves,permutations=rob,classical=cl)
(out/'circumpunct_common_speed_results.json').write_text(json.dumps(res,indent=2))
fig,ax=plt.subplots(1,2,figsize=(11,4.4))
for i,n in enumerate(['Fermion','Boson','Gauge']): ax[0].plot([p['ell'] for p in curves['running']],[p['speeds'][i] for p in curves['running']],'.-',label=n)
ax[0].set(xscale='symlog',xlabel='RG time ln(L/L0)',ylabel='Dimensionless speed',title='One-loop interacting benchmark');ax[0].legend();ax[0].grid(alpha=.2)
for j in range(3):ax[1].loglog(ks,omega[:,j],label=f'Mode {j+1}')
ax[1].loglog(ks,ks*cl['predicted_acoustic_speed'],'k:',label='Acoustic limit');ax[1].set(xlabel='Wave number',ylabel='Frequency',title='Classical shared mediator');ax[1].legend();ax[1].grid(alpha=.2)
fig.tight_layout();fig.savefig(out/'circumpunct_common_speed.png',dpi=180)
print(json.dumps(res,indent=2))
