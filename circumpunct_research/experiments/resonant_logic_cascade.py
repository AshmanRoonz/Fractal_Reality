"""Reduced driven two-port resonator, not a vortex PDE simulation.
Unit total amplitude decay; equal input/drop coupling (0.5 each).
Control intensity held over each stage; cross-phase shift assumed. No thresholding between stages.
"""
import numpy as np, csv
from pathlib import Path
P=Path(__file__).parent
K=10.; T=12.; rng=np.random.default_rng(20261213)
def gate(x,y=0,link=1.,noise=False,pump=True):
    x,y=np.broadcast_arrays(x,y); shape=x.shape
    s=(rng.uniform(.98,1.02,shape) if noise else np.ones(shape)) if pump else np.zeros(shape)
    # each input experiences independent 0-10% link loss, and each resonator a small detuning error
    l1=link*(rng.uniform(.9,1,shape) if noise else 1); l2=link*(rng.uniform(.9,1,shape) if noise else 1)
    d=K*(l1*x+l2*y)+(rng.uniform(-.05,.05,shape) if noise else 0)
    a0=(rng.uniform(0,1,shape)*np.exp(1j*rng.uniform(0,2*np.pi,shape)) if noise else np.zeros(shape,complex))
    a=s/(1+1j*d); b=a0-a
    out=abs(a+b*np.exp(-(1+1j*d)*T))**2
    # analytic integral of |a(t)|^2 = drop-port energy; normalized power and time
    ed=abs(a)**2*T+abs(b)**2*(1-np.exp(-2*T))/2+2*np.real(np.conj(a)*b*(1-np.exp(-(1+1j*d)*T))/(1+1j*d))
    ep=s*s*T
    er=ep-ed+abs(a0)**2-out
    return out,ep,ed,er
rows=[]
def record(kind,stage,out,truth,link,noise,ep,ed,er):
    low=out[~truth];high=out[truth]
    rows.append(dict(test=kind,stage=stage,link=link,noise=noise,comparisons=out.size,errors=int(np.count_nonzero((out>.3)!=truth)),low_max=float(max(low,default=float('nan'))),high_min=float(min(high,default=float('nan'))),pump_energy=float(np.sum(ep)),drop_energy=float(np.sum(ed)),reflected_energy=float(np.sum(er))))
for noise in [False,True]:
 for link in [1.,.5,.25]:
    x=np.tile([0.,1.],1000); truth=x.astype(bool)
    for i in range(1,65):
      x,ep,ed,er=gate(x,link=link,noise=noise); truth=~truth;record('inverter_chain',i,x,truth,link,noise,ep,ed,er)
    x=rng.integers(0,2,(256,256)).astype(float); truth=x.astype(bool)
    for i in range(1,9):
      x,ep,ed,er=gate(x[:,::2],x[:,1::2],link,noise); truth=~(truth[:,::2]|truth[:,1::2]);record('NOR_tree',i,x,truth,link,noise,ep,ed,er)
# previous measured escaping fraction times data packet norm; illustrative adapter ONLY.
# For the seed test, normalize intensity to an assumed pulse-to-held-power conversion
# so high=1. This is not a physical link from vortex to cavity.
seed=np.tile([.1847/.5408,1.],1000); truth=np.tile([False,True],1000)
# sweep calibration factor (attenuation/amplification before first stage)
for factor in [.1,.3,1.,2.]:
 x,ep,ed,er=gate(seed*factor,noise=True);record('vortex_seed_calibration',1,x,~truth,factor,True,ep,ed,er)
# Seed the cascade with the previous measured output ratio and assumed scale conversion.
x,ep,ed,er=gate(seed*.3,noise=True); truth=~truth
record('vortex_seed_cascade',1,x,truth,.3,True,ep,ed,er)
for i in range(2,65):
    x,ep,ed,er=gate(x,noise=True); truth=~truth; record('vortex_seed_cascade',i,x,truth,1,True,ep,ed,er)
# no-pump controls: stored amplitude decays even if input high or low
x,ep,ed,er=gate(np.tile([0.,1.],1000),noise=True,pump=False); record('no_pump',1,x,np.tile([True,False],1000),1,True,ep,ed,er)
with open(P/'resonant_logic_cascade.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
for kind in ['inverter_chain','NOR_tree']:
 for link in [1.,.5,.25]:
  a=[r for r in rows if r['test']==kind and r['noise'] and r['link']==link]; print(kind,link,'errors',sum(r['errors'] for r in a),'of',sum(r['comparisons'] for r in a),'last',a[-1], 'all extremes', max(r['low_max'] for r in a),min(r['high_min'] for r in a))
print('seed', [r for r in rows if r['test']=='vortex_seed_calibration']); print('no pump',rows[-1])
