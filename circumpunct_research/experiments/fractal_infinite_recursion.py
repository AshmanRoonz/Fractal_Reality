"""Finite marginals of a rootless binary hierarchy, and local feedback.
Requires numpy and scipy. No sampling; all reported distributions are computed.
"""
import numpy as np
from scipy.stats import binom
from scipy.special import rel_entr
from scipy.integrate import solve_ivp

r = .6

def feedback(t, state, bias):
    x, p = state
    return [p-x, p*(1-p)*2*(r-x+bias)]

for bias in [0,.01]:
    sol=solve_ivp(feedback,[0,100],[.5,.5],args=(bias,),rtol=1e-10,atol=1e-12)
    print('local bias, final activity, allocation:',bias,*sol.y[:,-1])

print('depth, constant-bias TV, decaying-bias Pinsker bound')
for n in [1,10,100,1000,10000,100000]:
    k=np.arange(n+1)
    tv=.5*np.abs(binom.pmf(k,n,r)-binom.pmf(k,n,r+.01)).sum()
    q=r+.01*2.**(-np.arange(n,dtype=float))
    kl=np.sum(rel_entr(r,q)+rel_entr(1-r,1-q))
    print(n,tv,np.sqrt(kl/2))

p=np.array([1.]); q=np.array([1.])
for j in range(18):
    v=r+.01*2.**(-j)
    p=np.concatenate([p*r,p*(1-r)])
    q=np.concatenate([q*v,q*(1-v)])
print('exact decaying-bias TV at depth 18:',.5*np.abs(p-q).sum())
