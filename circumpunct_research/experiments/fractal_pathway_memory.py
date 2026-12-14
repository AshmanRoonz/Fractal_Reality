import numpy as np, csv
from scipy.optimize import brentq
from pathlib import Path
OUT=Path(__file__).resolve().parent
rng=np.random.default_rng(20261212)
q=.1; rate=.02; trials=2000; steps=4000
rows=[]
for beta in [0,1,2,2.5,4,6]:
    m=np.zeros(trials)
    for t in range(steps):
        p=(1+(1-q)*np.tanh(beta*m/2))/2
        action=np.where(rng.random(trials)<p,1.,-1.)
        m+=(rate*(action-m))
    fixed=brentq(lambda z:(1-q)*np.tanh(beta*z/2)-z,1e-8,1) if beta>2/(1-q) else 0.
    rows.append(dict(beta=beta,mean_abs_m=np.mean(abs(m)),mean_preference=(1+np.mean(abs(m)))/2,frac_abs_m_gt_half=np.mean(abs(m)>.5),deterministic_fixed_m=fixed,mean_signed_m=m.mean()))
with open(OUT/'fractal_pathway_memory_results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
for row in rows: print(row)
# Forced traversals establish a memory; silence causes exact geometric decay.
m=0.
for _ in range(100): m+=rate*(1-m)
print('forced memory',m,'half-life',np.log(.5)/np.log(1-rate))
for t in [0,25,50,100,200]:
    v=m*(1-rate)**t
    print(t,v,(1+(1-q)*np.tanh(4*v/2))/2)
# New external preference favors B; each trial starts in established A state.
rows2=[]
for h in [0,.2,.5,1,2]:
    m=np.full(trials,brentq(lambda z:(1-q)*np.tanh(2*z)-z,1e-8,1))
    for t in range(1000):
        p=(1+(1-q)*np.tanh(2*m-h))/2
        m+=rate*(np.where(rng.random(trials)<p,1.,-1.)-m)
    rows2.append(dict(bias_toward_B=h,mean_m=m.mean(),fraction_switched_to_B=np.mean(m<0)))
with open(OUT/'fractal_pathway_switch_results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows2[0]);w.writeheader();w.writerows(rows2)
print('switching',rows2)
