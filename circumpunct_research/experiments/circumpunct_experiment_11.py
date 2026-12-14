#!/usr/bin/env python3
"""Circumpunct Physics · Experiment 11: cross-system nonlinear mediation.

Predeclared prediction: g_ABC = sum_l t_l prod_{i=A,B,C}(r_l^T K^{-1} c_i)
Effective U(q) = min_y [.5 y^T K y + sum_l (t_l/6)(r_l^T y)^3
             + sum_j (u_j/24)y_j^4 - y^T C q].

This is a conventional third-order static response identity; it does NOT establish
new physics. All data are deterministic, synthetic, dimensionless. Dependencies:
numpy, scipy, matplotlib. Run: python circumpunct_experiment_11.py
"""
from __future__ import annotations
import csv
import pathlib
import zipfile
from dataclasses import dataclass
import numpy as np
from scipy.optimize import root
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = pathlib.Path(__file__).resolve().parent
SEED = 20261104 + 11
rng = np.random.default_rng(SEED)

@dataclass
class Model:
    kind: str
    K: np.ndarray
    R: np.ndarray
    t: np.ndarray
    u: np.ndarray
    C: np.ndarray
    index: int

    def v(self, y):
        return .5*y@self.K@y + np.sum(self.t*(self.R@y)**3)/6 + np.sum(self.u*y**4)/24

    def grad(self, y):
        Ry = self.R@y
        return self.K@y + self.R.T@(self.t*Ry**2/2) + self.u*y**3/6

    def H(self, y):
        Ry = self.R@y
        return self.K + self.R.T@((self.t*Ry)[:,None]*self.R)+np.diag(self.u*y**2/2)

    def ystar(self, q):
        s = self.C@np.asarray(q,float)
        guess = np.linalg.solve(self.K, s)
        sol=root(lambda y: self.grad(y)-s, guess, jac=self.H, method='hybr',
                 options={'xtol':1e-12,'maxfev':250})
        if np.linalg.norm(self.grad(sol.x)-s, np.inf)>2e-10:
            raise RuntimeError(f'Equilibrium solve failed {self.kind} #{self.index}')
        return sol.x

    def eff_energy(self, q):
        q=np.asarray(q,float)
        y=self.ystar(q)
        return self.v(y)-y@self.C@q

    def ab_stiffness(self, c_state):
        y=self.ystar([0,0,c_state])
        return -self.C[:,0] @ np.linalg.solve(self.H(y),self.C[:,1])

    def predicted_g(self):
        v=np.linalg.solve(self.K,self.C)
        w=self.R@v
        return float(np.sum(self.t*np.prod(w,axis=1)))


def write_csv(filename, rows):
    with (OUT/filename).open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0].keys()))
        writer.writeheader();writer.writerows(rows)


def build(kind,index,rand):
    if kind=='single_cubic':
        k=rand.uniform(1.7,3.0)
        K=np.array([[k]])
        R=np.ones((1,1))
        t=np.array([rand.choice([-1,1])*rand.uniform(.45,1.15)])
        u=np.array([rand.uniform(1.5,3.1)])
        C=rand.uniform(.5,1.2,size=(1,3))*rand.choice([-1,1],size=(1,3))
    elif kind=='edge_nonlinearity':
        base=rand.uniform(1.6,2.5,size=2)
        spring=rand.uniform(.35,.95)
        K=np.diag(base)+spring*np.array([[1,-1],[-1,1]])
        # One cubic nonlinearity belongs to a 1D connection, one to a node.
        R=np.array([[1.,-1.],[1.,0.]])
        t=rand.choice([-1,1],size=2)*rand.uniform(.4,1.0,size=2)
        u=rand.uniform(1.9,3.2,size=2)
        C=np.array([[rand.uniform(.7,1.3),0,rand.uniform(.7,1.2)],
                    [0,rand.uniform(.7,1.3),rand.uniform(.2,.8)]])
    elif kind=='spatial_network':
        n=9
        edges=[]
        for i in range(3):
            for j in range(3):
                a=3*i+j
                if i<2: edges.append((a,a+3))
                if j<2: edges.append((a,a+1))
        K=np.diag(rand.uniform(1.65,2.5,size=n))
        for a,b in edges:
            e=np.zeros(n);e[a]=1;e[b]=-1
            K+=rand.uniform(.25,.85)*np.outer(e,e)
        r=[]
        for a,b in edges:
            e=np.zeros(n);e[a]=1;e[b]=-1;r.append(e)
        for i in [0,4,8]:
            e=np.zeros(n);e[i]=1;r.append(e)
        R=np.stack(r)
        t=rand.choice([-1,1],size=len(r))*rand.uniform(.45,.8,size=len(r))
        u=rand.uniform(1.7,2.6,size=n)
        C=rand.uniform(-.35,.35,size=(n,3))
        for p,i in enumerate([0,4,8]):
            C[i,p]+=rand.choice([-1,1])*rand.uniform(.65,1.15)
    elif kind=='quartic_control':
        k=rand.uniform(1.7,3.0)
        K=np.array([[k]])
        R=np.ones((1,1))
        t=np.array([0.0])
        u=np.array([rand.uniform(1.3,3.0)])
        C=rand.uniform(.55,1.2,size=(1,3))
    elif kind=='biased_quartic':
        baseline=rand.uniform(1.5,2.7)
        mu=rand.uniform(.2,.5)
        y0=rand.choice([-1,1])*rand.uniform(.25,.60)
        K=np.array([[baseline+3*mu*y0*y0]])
        R=np.ones((1,1))
        t=np.array([6*mu*y0])
        u=np.array([6*mu])
        C=rand.uniform(.55,1.25,size=(1,3))
    else: raise ValueError(kind)
    return Model(kind,np.asarray(K,float),np.asarray(R,float),
                 np.asarray(t,float),np.asarray(u,float),
                 np.asarray(C,float),index)


def measured_response(model, h):
    return (model.ab_stiffness(h)-model.ab_stiffness(-h))/(2*h)


def measured_energy(model,h):
    total=0.0
    for a in (-1,1):
        for b in (-1,1):
            for c in (-1,1):
                total+=(a*b*c)*model.eff_energy([a*h,b*h,c*h])
    return total/(8*h**3)


def richardson(v_h,v_h2):
    # Cancel leading O(h^2) error for centered finite differences.
    return (4*v_h2-v_h)/3

kinds=['single_cubic','edge_nonlinearity','spatial_network','quartic_control','biased_quartic']
models=[]
for kind in kinds:
    for index in range(20):
        models.append(build(kind,index,rng))

rows=[]
for m in models:
    pred=m.predicted_g()
    resp=richardson(measured_response(m,.06),measured_response(m,.03))
    energ=richardson(measured_energy(m,.12),measured_energy(m,.06))
    rows.append(dict(model=m.kind,replicate=m.index,field_nodes=len(m.K),nonlinear_paths=len(m.t),
                     predicted_g=pred,measured_response_g=resp,measured_energy_g=energ,
                     response_abs_error=abs(resp-pred),energy_abs_error=abs(energ-pred),
                     difference_between_checks=abs(resp-energ)))
write_csv('circumpunct_experiment_11_results.csv',rows)

# Single nonrandom calibration case checks, for a proper, human-readable cross-system table.
refs=[]
for kind in kinds:
    m=next(z for z in models if z.kind==kind)
    entry=next(row for row in rows if row['model']==kind)
    refs.append((m,entry))

# Bias reversal: choose ONE underlying quartic potential with fixed k, mu, couplings;
# vary its equilibria by applying a static force F0=k y0+mu y0**3.
bias_rows=[]
mu=.4;k0=2.0;couplings=np.array([[.9,.8,1.1]])
for y0 in np.linspace(-.6,.6,49):
    k_eff=k0+3*mu*y0*y0
    m=Model('bias_sweep',np.array([[k_eff]]),np.ones((1,1)),
            np.array([6*mu*y0]),np.array([6*mu]),couplings,0)
    pred=m.predicted_g()
    obs=richardson(measured_response(m,.06),measured_response(m,.03))
    bias_rows.append(dict(bias=float(y0),applied_static_force=float(k0*y0+mu*y0**3),
                          predicted_g=pred,observed_g=obs))
write_csv('circumpunct_experiment_11_bias_sweep.csv',bias_rows)

# Frequency / finite-amplitude sensitivity check: report both suitable small h and large h.
error_rows=[]
for m,_ in refs:
    for h in [.01,.02,.04,.08,.16,.28,.44]:
        g=measured_response(m,h)
        error_rows.append(dict(kind=m.kind,probe_halfwidth=h,predicted=m.predicted_g(),
                               centered_finite_difference=g,
                               abs_error=abs(g-m.predicted_g())))
write_csv('circumpunct_experiment_11_probe_sizes.csv',error_rows)

# Figures
plt.rcParams.update({'font.size':10})
fig,ax=plt.subplots(figsize=(8.5,6.0))
palette={'single_cubic':'#1871ad','edge_nonlinearity':'#b07725','spatial_network':'#398863',
         'quartic_control':'#986eb3','biased_quartic':'#c45158'}
for kind in kinds:
    rr=[r for r in rows if r['model']==kind]
    ax.scatter([r['predicted_g'] for r in rr],[r['measured_response_g'] for r in rr],
               s=28,alpha=.78,label=kind.replace('_',' ').title(),color=palette[kind])
vals=[r['predicted_g'] for r in rows]+[r['measured_response_g'] for r in rows]
lo,hi=min(vals),max(vals);span=hi-lo
ax.plot([lo-.05*span,hi+.05*span],[lo-.05*span,hi+.05*span],
        ls='--',c='black',lw=1,label='Exact agreement')
ax.set(xlabel='Predicted third-order coupling',ylabel='Independent finite-difference measurement',
       title='Experiment 11: one formula, five nonlinear model classes')
ax.grid(alpha=.2)
ax.legend(loc='best',fontsize=8)
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_11_cross_system.png',dpi=175)
plt.close(fig)

fig,ax=plt.subplots(figsize=(8.6,4.8))
ax.plot([r['bias'] for r in bias_rows],[r['predicted_g'] for r in bias_rows],
        lw=2.5,label='Predicted coupling')
ax.scatter([r['bias'] for r in bias_rows][::4],
           [r['observed_g'] for r in bias_rows][::4],s=22,marker='o',label='Numerical measurement')
ax.axhline(0,color='black',lw=.8)
ax.axvline(0,color='black',lw=.8,alpha=.4)
ax.set(xlabel='Static mediator bias / equilibrium y₀',ylabel='Third-order effective coupling',
       title='Symmetry control: quartic mediator, sign-changing three-way coupling')
ax.grid(alpha=.2);ax.legend()
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_11_bias_control.png',dpi=175)
plt.close(fig)

fig,ax=plt.subplots(figsize=(8.6,5.0))
for m,_ in refs:
    rr=[r for r in error_rows if r['kind']==m.kind]
    ax.plot([r['probe_halfwidth'] for r in rr],
            [max(r['abs_error'],1e-14) for r in rr],marker='o',
            label=m.kind.replace('_',' ').title(),color=palette[m.kind])
ax.set(xlabel='Finite-difference probe half-width',ylabel='Absolute error in third derivative',
       title='Finite-amplitude limitation of the leading-order prediction',yscale='log')
ax.grid(alpha=.2);ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(OUT/'circumpunct_experiment_11_probe_error.png',dpi=175)
plt.close(fig)

# Summary
nonzero=[r for r in rows if r['model']!='quartic_control']
control=[r for r in rows if r['model']=='quartic_control']
scale=max(abs(r['predicted_g']) for r in rows)
max_response=max(r['response_abs_error'] for r in rows)
max_energy=max(r['energy_abs_error'] for r in rows)
max_control=max(abs(r['measured_response_g']) for r in control)
max_rel_for_significant=max(r['response_abs_error']/abs(r['predicted_g']) for r in nonzero
                            if abs(r['predicted_g'])>=1e-3*scale)
print('MODEL CLASS | N | MEAN ABS ERR RESPONSE | MEAN ABS ERR ENERGY | MAX ABS ERR RESPONSE')
for kind in kinds:
    rr=[r for r in rows if r['model']==kind]
    print(kind,len(rr),f'{np.mean([r["response_abs_error"] for r in rr]):.8g}',
          f'{np.mean([r["energy_abs_error"] for r in rr]):.8g}',
          f'{max(r["response_abs_error"] for r in rr):.8g}')
print('ALL N',len(rows),'MAX RESP ERR',max_response,'MAX ENERGY ERR',max_energy,
      'MAX QUARTIC CONTROL',max_control,'MAX REL RESPONSE SIGNIFICANT',max_rel_for_significant)
for m,r in refs:
    print('REFERENCE',m.kind,'prediction',r['predicted_g'],'response',r['measured_response_g'],
          'energy',r['measured_energy_g'])

report=f'''# Circumpunct Physics · Experiment 11
## Does a common whole–part coupling law transfer across nonlinear systems?

**Status:** completed numerical experiment; deterministic synthetic models, no laboratory data.\
**Seed:** {SEED} | **Cases:** {len(rows)} | **Units:** dimensionless.

### Predeclared prediction (no fitted three-way parameters)

Let y be the field's internal coordinates, q=(q_A,q_B,q_C) the three parts' displacements,
K a positive-definite linear stiffness matrix, C the three pathways from the parts to the field,
R a matrix whose rows r_l describe nonlinear internal paths or coordinates, and t_l their cubic
potential coefficients. The mediator potential is

    V(y,q) = 1/2 y^T K y + sum_l (t_l/6)(r_l^T y)^3
             + sum_j (u_j/24)y_j^4 - y^T C q.

Eliminate y by minimizing V(y,q) near equilibrium. With G=K^{-1}, the *leading third mixed
potential derivative* (third-order effective coupling) is

    g_ABC = d^3 V_eff / dq_A dq_B dq_C at q=0
          = sum_l t_l (r_l^T G c_A)(r_l^T G c_B)(r_l^T G c_C).

This is the same formula for all model classes. In the local nonlinear case, each r_l is a
coordinate vector. In the edge-nonlinear case it is a difference of endpoint coordinates.
The result is a standard static perturbation identity, NOT a newly discovered law.

The model predicts a definite **sign**, **magnitude**, and **zero** in inversion-symmetric
systems. The values of K, R, t, and C were specified independently of any measured
three-way coefficient. There was no fitting against held-out g measurements.

### Three independent calculation paths

1. **Prediction:** contract independently specified linear responses and local nonlinearities.
2. **Measurement A:** measure change in effective A–B stiffness as q_C is varied, using
   the full nonlinear equilibrium and a centered finite difference (h=.06 and .03;
   Richardson extrapolation).
3. **Measurement B:** calculate eight fully minimized energies at all sign combinations
   of (q_A,q_B,q_C), with h=.12 and .06 and independent extrapolation.

These are independent numerical algorithms applied to the same stated physical models.
They are not independent empirical observations.

### Tested model classes

- Single nonlinear mediator: one cubic potential and stabilizing quartic term (20 cases).
- Two-node mediator with a nonlinear connecting edge (20 cases).
- 3x3 connected lattice with nonlinear edges and sites (20 cases).
- Inversion-symmetric, unbiased quartic mediator with t=0, a **zero-coupling control** (20 cases).
- Biased quartic mediator with nonzero effective cubic response (20 cases).

All 100 cases were generated with a fixed random seed and evaluated by the same untouched
prediction formula. The finite-displacement measurement is expected to differ slightly
because it probes a neighborhood, while g is the derivative at exactly q=0.

### Numerical results

- Cases: **{len(rows)}**, including 20 zero-coupling controls.
- Maximum absolute discrepancy, response-method estimate vs prediction: **{max_response:.7g}**.
- Maximum absolute discrepancy, eight-corner energy estimate vs prediction: **{max_energy:.7g}**.
- Largest spurious measured response in symmetric quartic controls: **{max_control:.7g}**.
- Maximum relative response discrepancy where |g| >= 0.1% of the largest |g|:
  **{100*max_rel_for_significant:.5g}%**.

| Model | Predicted g (reference case) | Independent response estimate | Energy estimate |
|---|---:|---:|---:|
'''
for m,r in refs:
    report+=f'| {m.kind.replace("_"," ")} | {r["predicted_g"]:.8g} | {r["measured_response_g"]:.8g} | {r["measured_energy_g"]:.8g} |\n'
report+='''
### Bias reversal control

For a **single physical quartic potential** V(y)=k0 y²/2 + mu y⁴/4, a static force
F0=k0*y0+mu*y0³ shifts the equilibrium to y0. Measured about that new equilibrium,

    k_eff = k0 + 3 mu*y0²,   t_eff=6 mu*y0,
    g(y0) = (6 mu*y0 c_A c_B c_C) / (k0+3 mu*y0²)^3.

Thus a symmetric quartic system gives g(0)=0, whereas an applied bias produces a
predictable effective three-way coupling. Reversing the bias reverses the sign.
This is a stronger control than simply fitting an unconstrained cubic coefficient.

### Interpretation

Supported: the one **specified mathematical relation** transfers across the five tested
static potential classes, including a nonlinear edge/network field and a zero-response
control, within their shared assumptions.

Not supported: a new force; a universal *numerical constant*; a validated physical law
beyond conventional nonlinear response; quantum gravitational singularities;
consciousness or souls as physical points; or any empirical result.

The universal quantity here is not a new constant. It is a tensor-contraction **rule**.
Its success is expected because it follows from the stipulated potential and standard
implicit differentiation. Systems with retardation, dissipation, strong nonlinearities,
multiple metastable states, genuinely nonconservative feedback, or quantum correlations
require a separate derivation and can violate this static formula.

### Falsifiable laboratory prediction

Build three controllable resonators connected via a nonlinear mediating element. Independently
measure the mediator's **linear response**, its **local cubic potential coefficient**,
and each part-to-mediator coupling at small signal. Hold direct A–B coupling fixed.

Pre-register the **absolute predicted sign and magnitude** of dK_AB/dq_C at zero bias
from the contraction rule. For a symmetric quartic mediator predict zero; applying a
known positive or negative static bias predicts equal-and-opposite signs at matched
bias magnitude. Compare actual measurements to pre-registered measurement uncertainty.

This experiment can falsify the effective model. Success still confirms known nonlinear
mechanics, not unique circumpunct physics. To claim genuinely new physics, the
circumpunct framework must predict a reproducible residual that *fully specified*
conventional descriptions cannot account for.

### Files

- `circumpunct_experiment_11.py` complete reproduction
- `circumpunct_experiment_11_results.csv` 100 individual numerical tests
- `circumpunct_experiment_11_bias_sweep.csv` symmetry-breaking sweep
- `circumpunct_experiment_11_probe_sizes.csv` finite-amplitude sensitivity
- `circumpunct_experiment_11_cross_system.png` predicted versus measured coefficients
- `circumpunct_experiment_11_bias_control.png` symmetry and bias reversal
- `circumpunct_experiment_11_probe_error.png` breakdown at larger probe size
'''
(OUT/'circumpunct_experiment_11_REPORT.md').write_text(report,encoding='utf-8')
files=['circumpunct_experiment_11.py','circumpunct_experiment_11_REPORT.md',
       'circumpunct_experiment_11_results.csv','circumpunct_experiment_11_bias_sweep.csv',
       'circumpunct_experiment_11_probe_sizes.csv',
       'circumpunct_experiment_11_cross_system.png','circumpunct_experiment_11_bias_control.png',
       'circumpunct_experiment_11_probe_error.png']
with zipfile.ZipFile(OUT/'circumpunct_experiment_11_complete.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
    for name in files:z.write(OUT/name,arcname=name)
print('Saved archive',OUT/'circumpunct_experiment_11_complete.zip')
