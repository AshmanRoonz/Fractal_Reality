"""Experiment 25: algebraic symmetry, interpolation identifiability and Newtonian sanity check.
Run with Python 3, numpy, scipy, matplotlib. No fitting to physical observations.
"""
import json
from pathlib import Path
import numpy as np
from scipy.constants import G,c,hbar,m_e
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
out=Path(__file__).resolve().parent
mp=np.sqrt(hbar*c/G); lp=np.sqrt(hbar*G/c**3); ms=mp/np.sqrt(2); L=np.sqrt(2)*lp
# Masses spanning 60 orders of magnitude; dimensionless lengths avoid SI underflow.
x=np.linspace(-30*np.log(10),30*np.log(10),12001)
g=np.exp(x); q=np.exp(-x)
ps=[0.5,1.,2.,4.,8.]
def R(x,p): return np.exp(np.logaddexp(p*x,-p*x)/p)
def deform(x,a): return R(x,1)*(1+a/np.cosh(x)**2)
h=1e-3
models={}
for p in ps:
    y=R(x,p)
    models[f'p={p:g}']={'minimum_Lstar':float(R(0,p)), 'duality_max_relative_error':float(np.max(np.abs(y-R(-x,p))/y)), 'normalized_crossover_curvature_numeric':float((R(h,p)+R(-h,p)-2*R(0,p))/h**2/R(0,p)), 'normalized_crossover_curvature_exact':p, 'asymptote_relative_error_at_30_decades':float(abs(y[-1]/g[-1]-1))}
for a in [-.25,.25]:
    y=deform(x,a)
    models[f'deformation a={a:g}']={'minimum_Lstar':float(deform(0,a)), 'duality_max_relative_error':float(np.max(np.abs(y-deform(-x,a))/y)), 'normalized_crossover_curvature_numeric':float((deform(h,a)+deform(-h,a)-2*deform(0,a))/h**2/deform(0,a)), 'normalized_crossover_curvature_exact':(1-a)/(1+a), 'asymptote_relative_error_at_30_decades':float(abs(y[-1]/g[-1]-1))}
# Gaussian trial energy E(a)=A/a^2-B/a in units of mc^2, a in reduced Compton wavelengths.
# A=3/4, B=(m/mp)^2/sqrt(2pi). Stable minimum in weak gravity only.
mu=np.logspace(-6,2,161)
B=mu/(2*np.sqrt(2*np.pi)); a=1.5/B
energy=.75/a**2-B/a
# Numeric minimization in log radius, independent check of stationarity.
from scipy.optimize import minimize_scalar
errs=[]
for b,aa in zip(B,a):
    fit=minimize_scalar(lambda z: .75*np.exp(-2*z)-b*np.exp(-z),bounds=(-20,35),method='bounded',options={'xatol':1e-10})
    errs.append(abs(np.exp(fit.x)/aa-1))
res={'mass_samples':len(x),'mass_range_m_over_mstar':[1e-30,1e30], 'mstar_kg':ms,'Lstar_m':L,'planck_mass_kg':mp,'planck_length_m':lp,'max_normalized_product_error':float(np.max(abs(g*q-1))),'max_exchange_relative_error':float(np.max(abs(np.exp(-x)-q)/q)), 'models':models,'gaussian_check':{'samples':len(mu),'max_relative_minimizer_error':max(errs),'a_over_lambda_at_mu_1':3*np.sqrt(2*np.pi),'rs_over_a_at_mu_1':1/(3*np.sqrt(2*np.pi)),'formal_rs_equals_a_mu':np.sqrt(3*np.sqrt(2*np.pi)),'warning':'Newtonian Gaussian variational ansatz, not valid near relativistic collapse; equality is not a horizon prediction.'},'electron':{'mu':2*(m_e/mp)**2,'dual_mass_kg':ms**2/m_e}}
(out/'circumpunct_duality_results.json').write_text(json.dumps(res,indent=2))
xx=np.linspace(-2.5,2.5,501); fig,ax=plt.subplots(figsize=(7.5,4.1),layout='constrained')
ax.plot(xx,np.exp(xx),'--',label='Schwarzschild scale'); ax.plot(xx,np.exp(-xx),'--',label='Reduced Compton scale')
for p in [1,2,4]: ax.plot(xx,R(xx,p),label=f'Power sum, p = {p}')
ax.plot(xx,deform(xx,.25),':',lw=2,label='Deformed additive law')
ax.axvline(0,color='gray',lw=.8); ax.set_yscale('log');ax.set(xlabel='Log mass x = ln(m/m*)',ylabel='Characteristic length / L*',title='Mass inversion does not determine the crossover law');ax.legend(fontsize=8,ncol=2);ax.grid(alpha=.2); fig.savefig(out/'circumpunct_duality_test.png',dpi=190);plt.close(fig)
print(json.dumps(res,indent=2))
