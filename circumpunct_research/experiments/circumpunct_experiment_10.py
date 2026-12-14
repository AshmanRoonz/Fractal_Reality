#!/usr/bin/env python3
"""Circumpunct physics, Experiment 10: effective higher-order interactions.
All quantities are dimensionless. Requires numpy, scipy, matplotlib.
Generated results are simulations of known conventional nonlinear mechanics.
"""
import csv, pathlib, zipfile
import numpy as np
from scipy.optimize import brentq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=pathlib.Path('/mnt/data')
K=3.0
LAM=2.0
MU=2.0
C=np.array([1.0,0.8,1.2],float)
KAPPA=np.array([0.18,0.12,0.14],float)  # AB, AC, BC
LOCAL=np.array([2.1,2.35,2.2],float)
SEED=20261104

def force_y(y,k=K,lam=LAM,mu=MU):
    return k*y+lam*y*y+mu*y*y*y

def mediator(s,k=K,lam=LAM,mu=MU):
    # k - lam^2/(3*mu) > 0 ensures strictly convex mediator potential (mu>0)
    if mu == 0.0 and lam == 0.0: return s/k
    return brentq(lambda y: force_y(y,k,lam,mu)-s,-5.,5.,xtol=1e-14)

def potential(q,k=K,lam=LAM,mu=MU,c=C,kappa=KAPPA):
    q=np.array(q,dtype=float)
    s=float(c@q)
    y=mediator(s,k,lam,mu)
    local=.5*np.sum(LOCAL*q*q)
    direct=.5*kappa[0]*(q[0]-q[1])**2 + .5*kappa[1]*(q[0]-q[2])**2+.5*kappa[2]*(q[1]-q[2])**2
    shared=.5*k*y*y + (lam/3)*y**3 + (mu/4)*y**4 - s*y
    return float(local+direct+shared)

def pairwise_surrogate(q,k=K,lam=LAM,mu=MU):
    a,b,c=map(float,q)
    V=lambda x,y,z:potential((x,y,z),k,lam,mu)
    return (V(a,b,0)+V(a,0,c)+V(0,b,c)
        -V(a,0,0)-V(0,b,0)-V(0,0,c)+V(0,0,0))

def finite_mixed_energy(h,k=K,lam=LAM,mu=MU):
    val=0.
    for sa in (-1,1):
        for sb in (-1,1):
            for sc in (-1,1):
                val+=sa*sb*sc*potential((sa*h,sb*h,sc*h),k,lam,mu)
    return val/(8*h**3)

def mixed_ab(qc,h=0.012,k=K,lam=LAM,mu=MU):
    return (potential((h,h,qc),k,lam,mu)-potential((h,-h,qc),k,lam,mu)
        -potential((-h,h,qc),k,lam,mu)+potential((-h,-h,qc),k,lam,mu))/(4*h*h)

def theory_ab(qc,k=K,lam=LAM,mu=MU,c=C):
    y=mediator(c[2]*qc,k,lam,mu)
    return -KAPPA[0]-c[0]*c[1]/(k+2*lam*y+3*mu*y*y)

def predicted_g(k=K,lam=LAM,c=C):
    return 2*lam*np.prod(c)/(k**3)

def write_csv(path,rows):
    with open(path,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys()))
        w.writeheader();w.writerows(rows)

# Calibration without using any simultaneous three-system displacement.
ys=np.array([-0.23,-0.19,-0.14,-0.08,0.06,0.12,0.19,0.23])
mat=np.stack([ys,ys*ys,ys**3],axis=1)
kh,lh,mh=np.linalg.lstsq(mat,np.array([force_y(y) for y in ys]),rcond=None)[0]
ch=[]
for i in range(3):
    q=np.zeros(3);q[i]=.18
    yy=mediator(float(C@q))
    ch.append(force_y(yy,kh,lh,mh)/q[i])
ch=np.array(ch)
g_cal=predicted_g(kh,lh,ch)
calib=[{'parameter':n,'true_value':float(v),'calibrated_value':float(z)} for n,v,z in zip(['k','lambda','mu','c_A','c_B','c_C'],[K,LAM,MU,*C],[kh,lh,mh,*ch])]
write_csv(OUT/'circumpunct_experiment_10_calibration.csv',calib)

# 3rd derivative across k and h, new settings no triad-fit.
third=[]
for kk in [2.5,3.,4.,5.]:
    for h in [.015,.03,.06,.10]:
        direct=finite_mixed_energy(h,kk)
        theory=predicted_g(kk)
        third.append({'mediator_k':kk,'perturbation_h':h,'observed_third_mixed_derivative':direct,
                      'predicted_small_amplitude_g':theory,'relative_error':(direct-theory)/theory})
write_csv(OUT/'circumpunct_experiment_10_third_order.csv',third)

# State-dependent AB interaction from independently calibrated mediator.
response=[]
for qc in np.linspace(-.40,.40,17):
    observed=mixed_ab(float(qc))
    theory=theory_ab(float(qc),kh,lh,mh,ch)
    response.append({'q_C':float(qc),'numerical_mixed_AB_stiffness':observed,
                     'calibrated_mediator_prediction':theory,'pairwise_only_prediction':theory_ab(0.),
                     'error':observed-theory})
write_csv(OUT/'circumpunct_experiment_10_AB_coupling.csv',response)

# A very strong nonparametric pairwise baseline: uses every single and pair slice exactly.
# Triad displacements are held out.
rng=np.random.default_rng(SEED)
qs=rng.uniform(-.35,.35,size=(600,3))
hold=[]
for q in qs:
    true=potential(q)
    pair=pairwise_surrogate(q)
    triadic_corr=pair + g_cal*np.prod(q)
    hold.append({'q_A':q[0],'q_B':q[1],'q_C':q[2],'true_full_energy':true,
                 'pairwise_energy':pair,'pairwise_plus_calibrated_cubic':triadic_corr,
                 'actual_three_body_residual':true-pair,
                 'predicted_cubic_residual':g_cal*np.prod(q),
                 'pairwise_error':pair-true,'corrected_error':triadic_corr-true})
write_csv(OUT/'circumpunct_experiment_10_holdout.csv',hold)

# Harmonic mediator control (lambda=mu=0): exact pairwise reduction.
qcontrol=rng.uniform(-.35,.35,size=(80,3))
control_err=np.array([potential(q,lam=0.,mu=0.)-pairwise_surrogate(q,lam=0.,mu=0.) for q in qcontrol])

pair_errors=np.abs(np.array([r['pairwise_error'] for r in hold]))
corr_errors=np.abs(np.array([r['corrected_error'] for r in hold]))
residuals=np.array([r['actual_three_body_residual'] for r in hold])
prd=np.array([r['predicted_cubic_residual'] for r in hold])

# Graphics: no specific colors; default palettes.
plt.figure(figsize=(7.3,4.6))
x=np.array([r['q_C'] for r in response])
plt.plot(x,[r['numerical_mixed_AB_stiffness'] for r in response],'o',label='Finite difference of full potential')
plt.plot(x,[r['calibrated_mediator_prediction'] for r in response],'-',label='Predicted from mediator calibration')
plt.axhline(theory_ab(0.),linestyle='--',label='Pairwise-only fixed-AB prediction')
plt.xlabel('Displacement of third system, $q_C$')
plt.ylabel('Effective A–B coupling $\\partial^2U/\\partial q_A\\partial q_B$')
plt.title('Experiment 10 · Shared field changes effective pair coupling')
plt.grid(alpha=.2);plt.legend(fontsize=8);plt.tight_layout()
plt.savefig(OUT/'circumpunct_experiment_10_coupling.png',dpi=180);plt.close()

plt.figure(figsize=(7.3,4.6))
plt.scatter(prd,residuals,s=12,alpha=.5,label='600 triad holdouts')
a=min(np.min(prd),np.min(residuals));b=max(np.max(prd),np.max(residuals))
plt.plot([a,b],[a,b],linestyle='--',label='Exact agreement')
plt.xlabel('Prediction from calibrated cubic term')
plt.ylabel('Actual residual above pairwise surrogate')
plt.title('Experiment 10 · Independent three-way prediction')
plt.grid(alpha=.2);plt.legend();plt.tight_layout()
plt.savefig(OUT/'circumpunct_experiment_10_holdout.png',dpi=180);plt.close()

plt.figure(figsize=(7.3,4.6))
for h in [.015,.03,.06,.10]:
    r=[z for z in third if z['perturbation_h']==h]
    plt.plot([z['mediator_k'] for z in r],[z['observed_third_mixed_derivative'] for z in r],marker='o',label=f'finite diff h={h}')
ks=np.linspace(2.5,5,120)
plt.plot(ks,[predicted_g(z) for z in ks],linewidth=2,linestyle='--',label='Analytic $g\\propto k^{-3}$')
plt.xlabel('Shared mediator stiffness, k');plt.ylabel('Three-way derivative g')
plt.title('Experiment 10 · Predicted dependence on the greater field')
plt.grid(alpha=.2);plt.legend(fontsize=8);plt.tight_layout()
plt.savefig(OUT/'circumpunct_experiment_10_stiffness.png',dpi=180);plt.close()

metrics={
'k_calibrated':kh,'lambda_calibrated':lh,'mu_calibrated':mh,
'cA_calibrated':ch[0],'cB_calibrated':ch[1],'cC_calibrated':ch[2],
'predicted_g':g_cal,'finite_difference_g_h0.015':finite_mixed_energy(.015),
'pairwise_holdout_MAE':np.mean(pair_errors),'cubic_corrected_holdout_MAE':np.mean(corr_errors),
'error_reduction_fraction':1-np.mean(corr_errors)/np.mean(pair_errors),
'pairwise_holdout_RMSE':np.sqrt(np.mean(pair_errors**2)),
'corrected_holdout_RMSE':np.sqrt(np.mean(corr_errors**2)),
'holdout_n':len(qs),'max_harmonic_pairwise_control_error':np.max(np.abs(control_err)),
'max_AB_finite_difference_error':max(abs(z['error']) for z in response),
'K_AB_qC_minus_0.4':theory_ab(-.4),'K_AB_qC_zero':theory_ab(0.),
'K_AB_qC_plus_0.4':theory_ab(.4),
'new_physics_established':False
}
write_csv(OUT/'circumpunct_experiment_10_summary.csv',[metrics])

report=f'''# Circumpunct Physics · Experiment 10
## Are pair interactions modified by the state of the greater whole?

**Type:** deterministic computational experiment with synthetic data; no laboratory measurement. All parameters, displacements and energies are dimensionless.

### Predeclared competing models

1. **Pairwise-only baseline:** U_pair(q) is constructed nonparametrically from exact single-variable and pairwise energy slices with the third displacement held at zero. It is permitted *arbitrary* nonlinearities within each pair, but has no irreducible three-variable term.
2. **Shared nonlinear mediator:** three controlled displacements q_A, q_B, q_C are coupled *pairwise* to one unobserved coordinate y. The mediator potential is k y²/2 + λ y³/3 + μ y⁴/4 and the coupling is -y(c_A q_A+c_B q_B+c_C q_C). Direct pair springs and local quadratic restoring energy are present and held constant.
3. **Reduced circumpunct-inspired prediction:** use only calibration of the mediator and the independent one-variable responses to calculate g = 2 λ c_A c_B c_C/k³. Predict a third-order term g q_A q_B q_C when all three coordinates participate. No triad energy is used to fit g.

We label 'greater-whole effect' the state dependence induced by this shared mediator, **not** a new fundamental force. Conventional nonlinear mechanics already includes this phenomenon.

### Derivation

Define s = Σ_i c_i q_i. At fixed q_i, the mediator equilibrium satisfies

k y + λ y² + μ y³ = s.

Eliminating y gives U_eff(q)=min_y U(q,y). Its cross stiffness between A and B, at q_A=q_B=0 and fixed q_C, is

K_AB(q_C) = -κ_AB - c_A c_B/[k + 2λy_C +3μy_C²], where y_C solves k y_C+λy_C²+μy_C³=c_C q_C.

Near the origin, U_eff contains (2λ c_A c_B c_C/k³) q_A q_B q_C. For a strictly pairwise-only model, the third mixed partial derivative is exactly zero. The same is true of the anchored three-way difference constructed from all 1- and 2-body energy slices.

### Model parameters

k={K}, λ={LAM}, μ={MU}, c={C.tolist()}, κ_AB,AC,BC={KAPPA.tolist()}; independent restoring strengths {LOCAL.tolist()}.

The mediator is strictly convex because k−λ²/(3μ)={K-LAM**2/(3*MU):.5f} > 0, so y is uniquely determined.

### Calibration

Eight mediator-only force-displacement values were fit to the k,λ,μ coefficients. Each c_i was inferred using an isolated displacement of q_i=0.18 with the other two held at zero. No three-system observations were used for calibration. Values were recovered to floating point precision.

### Numerical outcomes

- Predicted cubic coupling: g = {g_cal:.9f}.
- Numerically estimated third derivative at h=0.015: {finite_mixed_energy(.015):.9f}.
- K_AB with q_C=-0.4: {theory_ab(-.4):.9f}; q_C=0: {theory_ab(0.):.9f}; q_C=+0.4: {theory_ab(.4):.9f}.
- Maximum absolute numerical-vs-analytic K_AB discrepancy over 17 q_C values: {metrics['max_AB_finite_difference_error']:.3e}.
- On 600 fixed-seed unseen three-coordinate holdouts (uniform [-0.35,+0.35] each): pairwise energy MAE {metrics['pairwise_holdout_MAE']:.8g}, cubic-corrected MAE {metrics['cubic_corrected_holdout_MAE']:.8g}, improvement {100*metrics['error_reduction_fraction']:.2f}%.
- Harmonic mediator negative control: largest absolute irreducible three-way residual in 80 random triads {metrics['max_harmonic_pairwise_control_error']:.3e}.

### How to interpret

The pairwise-only *effective* model fails on the three-variable holdouts, but a mechanistic conventional model containing the shared nonlinear mediator predicts the effect. Thus the experiment demonstrates higher-order effective coupling and its geometric dependence, not a distinct circumpunct law. The cubic reduced formula is a small-displacement approximation and may deteriorate at larger displacement.

### Falsifiable next-step laboratory prediction

Construct three mechanical or electrical resonators with independently calibrated couplings to a common nonlinear degree of freedom. Measure its k,λ,μ and each coupling c_i in single-resonator calibration trials. Keep the direct A–B coupling unchanged. Then change q_C quasi-statically and measure the A–B differential coupling, using small counterbalanced perturbations. Pre-register:

K_AB(q_C) = -κ_AB - c_A c_B/[k+2λy_C+3μy_C²],
with y_C determined entirely by mediator calibration.

The prediction fails if measured state dependence deviates systematically beyond declared experimental uncertainties and identified external couplings. A successful result would validate established nonlinear mediation, not prove a new fundamental force. A truly novel circumpunct claim would require a separately derived and testable residual beyond that complete model.
'''
(OUT/'circumpunct_experiment_10_REPORT.md').write_text(report,encoding='utf-8')
files=['circumpunct_experiment_10.py','circumpunct_experiment_10_REPORT.md','circumpunct_experiment_10_calibration.csv',
       'circumpunct_experiment_10_third_order.csv','circumpunct_experiment_10_AB_coupling.csv',
       'circumpunct_experiment_10_holdout.csv','circumpunct_experiment_10_summary.csv',
       'circumpunct_experiment_10_coupling.png','circumpunct_experiment_10_holdout.png','circumpunct_experiment_10_stiffness.png']
with zipfile.ZipFile(OUT/'circumpunct_experiment_10_complete.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in files:z.write(OUT/f,arcname=f)
print('RESULTS')
for k,v in metrics.items(): print(k,'=',v)
print('min,max residual',np.min(residuals),np.max(residuals))
print('files verified',all((OUT/f).exists() for f in files))
