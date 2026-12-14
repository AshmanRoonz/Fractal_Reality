"""Radial effective model: no prescribed integer d, but radial symmetry and angular mechanics assumed."""
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import minimize_scalar
import csv
from pathlib import Path
OUT=Path(__file__).parent
# Local conductance density C(r)=r**a. Exact shell resistances are integrals of 1/C.
# In log radius x, R = integral exp(-(a-1)x) dx.
def resistance(a,R):
    t=np.log(R); z=a-1
    return -np.expm1(-z*t)/z if abs(z)>1e-10 else t

def derivative(a,R):
    t=np.log(R); z=a-1
    if abs(z*t)<1e-4: return -t*t/2+z*t**3/3-z*z*t**4/8
    return ((1+z*t)*np.exp(-z*t)-1)/z**2

def cost(a,R,w): return resistance(a,R)+w/(3-a)
def grad(a,R,w): return derivative(a,R)+w/(3-a)**2

def adapt(a,R,w):
    # Gradient descent with monotone line search; constrained only to positive restoring curvature.
    for n in range(10000):
        g=grad(a,R,w)
        if abs(g)<1e-9: break
        h=1.
        while h>1e-14:
            b=np.clip(a-h*g,0.,2.999999)
            if cost(b,R,w)<=cost(a,R,w)-1e-4*g*(a-b): break
            h*=.5
        if abs(a-b)<1e-12: break
        a=b
    return a,n+1
rows=[]
for R in [16,256,65536,1e12]:
    for w in [.25,1.,4.]:
        res=minimize_scalar(lambda a:cost(a,R,w),bounds=(0,2.999999),method='bounded',options={'xatol':1e-12})
        for initial in [.2,.8,1.4,2.,2.6,2.9]:
            a,n=adapt(initial,R,w)
            rows.append((R,w,initial,a,a+1,n,res.x,1+(3+np.sqrt(w))/(1+np.sqrt(w)),cost(a,R,w)))
with open(OUT/'fractal_adaptive_radial_selection.csv','w') as f:
    w=csv.writer(f);w.writerow(['outer_radius','orbital_cost_weight','initial_a','final_a','effective_d','iterations','scalar_minimizer_a','infinite_limit_d','cost']);w.writerows(rows)
for R in [16,256,65536,1e12]:
    print(R,[(w,round(np.mean([r[4] for r in rows if r[0]==R and r[1]==w]),7)) for w in [.25,1.,4.]])
print('max difference from independent optimizer',max(abs(r[3]-r[6]) for r in rows))
# Independent local adaptation, flux fixed to one in every radial shell. Cost per unit length 1/C+C.
# Let y=log C; dy/dt=exp(-y)-exp(y). No explicit shell exponent or orbital cost.
rng=np.random.default_rng(621); r=np.arange(1,129,dtype=float); y0=rng.normal(0,.4,(32,len(r)))+rng.uniform(.1,2.8,(32,1))*np.log(r)
# Exact solution tanh(y/2)=tanh(y0/2)*exp(-2t), with numeric integration cross-check.
yn=2*np.arctanh(np.tanh(y0/2)*np.exp(-20))
sol=solve_ivp(lambda t,y:np.exp(-y)-np.exp(y),(0,10),y0[0],rtol=1e-9,atol=1e-11,first_step=1e-8)
print('local check',np.max(abs(sol.y[:,-1]-yn[0])))
slopes=(yn@ (np.log(r)-np.log(r).mean()))/np.sum((np.log(r)-np.log(r).mean())**2)
print('local mean slope',np.mean(slopes),'max C difference',np.max(abs(np.exp(yn)-1)))
# Same radial law yields attractive force -1/C(r); near circular orbit at r=1, J=m=1.
# Test small perturbations and recover oscillation frequency by successive maxima.
from scipy.signal import find_peaks
orows=[]
for a in [.5,1.,1.5,2.,2.5,2.9,3.,3.1]:
    def rhs(t,z):return [z[1],z[0]**-3-z[0]**-a]
    def stop(t,z):return 4-z[0]
    stop.terminal=True
    t=np.linspace(0,100,20001)
    sol=solve_ivp(rhs,(0,100),[1.0001,0],t_eval=t,events=stop,rtol=1e-11,atol=1e-13,max_step=.05)
    idx=find_peaks(sol.y[0])[0]
    freq=2*np.pi/np.mean(np.diff(sol.t[idx])) if a<3 and len(idx)>1 else np.nan
    orows.append((a,a+1,resistance(a,65536),3-a,freq,np.sqrt(3-a) if a<3 else np.nan,sol.y[0].min(),sol.y[0].max(),sol.t[-1]))
with open(OUT/'fractal_adaptive_radial_orbits.csv','w') as f:
    w=csv.writer(f);w.writerow(['a','effective_d','resistance_R65536','restoring_curvature','measured_frequency','linear_frequency','min_radius','max_radius','time']);w.writerows(orows)
print('orbits',orows)
