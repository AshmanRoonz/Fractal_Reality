import numpy as np
from scipy.linalg import solve
from scipy.optimize import minimize_scalar
from scipy.integrate import solve_ivp
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import json
from pathlib import Path
OUT=Path(__file__).parent
N=16
I=np.eye(N); L=2*I-np.roll(I,1,axis=0)-np.roll(I,-1,axis=0)
# outer boundary b, internal field x; unit masses, positive onsite stiffness and damping
kr=.35; kb=.25; kx=.60; wb=1.4; wx=1.; db=.25; dx=.06
K=np.block([[(wb**2+kr)*I+kb*L,-kr*I],[-kr*I,(wx**2+kr)*I+kx*L]])
D=np.diag(np.r_[np.full(N,db),np.full(N,dx)])
In=np.eye(2*N)
# Each forcing vector has unit Euclidean norm.
u=np.ones(N)/np.sqrt(N); alt=(-1.)**np.arange(N)/np.sqrt(N)
w2=np.exp(2j*np.pi*2*np.arange(N)/N)/np.sqrt(N)
def response(w,f):
    z=solve(K-w*w*In+1j*w*D,np.r_[f,np.zeros(N)],assume_a='gen')
    return z[:N],z[N:]
def stats(w,f):
    b,x=response(w,f)
    return dict(inner_power=float(dx*w*w*np.vdot(x,x).real/2),boundary_power=float(db*w*w*np.vdot(b,b).real/2),target_power=float(dx*w*w*abs(np.vdot(u,x))**2/2),inner_rms=float(np.linalg.norm(x)/np.sqrt(2*N)),target_fraction=float(abs(np.vdot(u,x))**2/np.vdot(x,x).real))
w0=minimize_scalar(lambda w:-stats(w,u)['inner_power'],bounds=(.85,1.3),method='bounded').x
rng=np.random.default_rng(52)
random=[np.exp(1j*rng.uniform(0,2*np.pi,N))/np.sqrt(N) for _ in range(256)]
base=stats(w0,u)
conditions={'resonant_uniform':base,'off_frequency_low':stats(.6,u),'off_frequency_high':stats(2.6,u),'same_frequency_alternating':stats(w0,alt),'same_frequency_mode2':stats(w0,w2),'same_frequency_opposite_phase':stats(w0,-u)}
random_stats=[stats(w0,f) for f in random]
# two independent signals with identical carrier and spatial mode, varying relative phase
phase=np.linspace(0,2*np.pi,181)
phase_ratio=[stats(w0,u+np.exp(1j*p)*u)['target_power']/base['target_power'] for p in phase[:-1]]+[4.0]
# time domain check, two input frequencies with normalized drive vectors
wbad=2.6; T=480.; sample=np.linspace(0,T,24001)
def rhs(t,y):
    q=y[:2*N]; v=y[2*N:]; f=np.r_[u*(np.cos(w0*t)+np.cos(wbad*t)),np.zeros(N)]
    return np.r_[v,f-K@q-D@v]
checks=[]
for tol in [1e-7,1e-9]:
    sol=solve_ivp(rhs,(0,T),np.zeros(4*N),t_eval=sample,rtol=tol,atol=tol*.01,method='DOP853')
    mask=sample>320; t=sample[mask]; v=sol.y[3*N:,mask]; vmode=u@v
    A=np.column_stack([np.cos(w0*t),np.sin(w0*t),np.cos(wbad*t),np.sin(wbad*t)])
    c=np.linalg.lstsq(A,vmode,rcond=None)[0]; powers=dx/2*np.array([np.sum(c[:2]**2),np.sum(c[2:]**2)])
    expect=np.array([base['inner_power'],conditions['off_frequency_high']['inner_power']])
    # Exact energy balance of steady periodic response: power in = dissipation
    checks.append(dict(tolerance=tol,measured_powers=powers.tolist(),expected_powers=expect.tolist(),max_relative_error=float(np.max(abs(powers-expect)/expect))))
# verify phasor power balance across frequency sweep and modes
freq=np.linspace(.35,3.1,401)
curves={name:[stats(w,f)['inner_power'] for w in freq] for name,f in [('uniform',u),('alternating',alt),('mode2',w2)]}
residual=[]
for w in freq:
    for f in [u,alt,w2]:
        b,x=response(w,f); pin=np.real(np.vdot(1j*w*b,f))/2; pd=w*w*(db*np.vdot(b,b).real+dx*np.vdot(x,x).real)/2
        residual.append(abs(pin-pd))
result=dict(model=dict(N=N,kr=kr,kb=kb,kx=kx,wb=wb,wx=wx,db=db,dx=dx),resonance=w0,conditions=conditions,random_phase={key:{'mean':float(np.mean([s[key] for s in random_stats])),'median':float(np.median([s[key] for s in random_stats])),'min':float(np.min([s[key] for s in random_stats])),'max':float(np.max([s[key] for s in random_stats]))} for key in ['inner_power','target_power','target_fraction']},phase_cases={str(deg):float(stats(w0,u+np.exp(1j*np.deg2rad(deg))*u)['target_power']/base['target_power']) if deg!=180 else 0. for deg in [0,90,180,270]},time_domain_checks=checks,max_power_balance_residual=float(max(residual)))
(OUT/'circumpunct_resonance_52_results.json').write_text(json.dumps(result,indent=2))
fig,ax=plt.subplots(1,3,figsize=(15,4.4),layout='constrained')
for name,vals in curves.items(): ax[0].plot(freq,np.array(vals)/base['inner_power'],label=name)
ax[0].axvline(w0,ls=':',color='gray');ax[0].set(xlabel='Drive angular frequency',ylabel='Internal dissipation / target peak',title='Frequency and spatial selectivity');ax[0].legend()
names=['Target','Off low','Off high','Alternating','Mode 2','Random phase','Opposite phase']
vals=[conditions[k]['inner_power']/base['inner_power'] for k in ['resonant_uniform','off_frequency_low','off_frequency_high','same_frequency_alternating','same_frequency_mode2']]+[result['random_phase']['inner_power']['mean']/base['inner_power'],1.]
ax[1].barh(names[::-1],vals[::-1]);ax[1].set(xlabel='Internal dissipation / target peak',title='Equal drive norm')
ax[2].plot(phase*180/np.pi,phase_ratio);ax[2].set(xlabel='Relative phase (degrees)',ylabel='Target-mode power / single drive',title='Same mode: interference, not discernment',xticks=[0,90,180,270,360]);ax[2].grid(alpha=.25)
fig.suptitle('Experiment 52 | Passive resonant interface, 16 boundary + 16 inner oscillators',fontsize=14)
fig.savefig(OUT/'circumpunct_resonance_52.png',dpi=160)
print(json.dumps(result,indent=2))
