"""Directed three-way negotiation using advertised resource needs and offers.
Exact repair and individual rationality checked before implementation. Advertising
noise affects discovery only; true terms verified in proposals. Toy model.
"""
import numpy as np,csv
from pathlib import Path
from evolving_agreements import best
rng=np.random.default_rng(20261215); N=1600
rows=[]
for t in range(N):
    active=rng.choice(6,3,replace=False); v=np.zeros((6,3));v[:,2]=-1;v[active,1]=.4
    e=np.zeros((6,3,3))
    for j,i in enumerate(active):e[i,1,j]=-1;e[i,1,(j+1)%3]=1
    noise=rng.normal(size=(6,3));order=rng.permutation(6)
    for sd in [0,.25,.5,1]:
        advertised=e[:,1]+sd*noise
        calls=0;success=False
        for a in order:
            # Seek a supplier for the initiating project's largest deficit,
            # then a supplier for that partner's largest deficit.
            q=np.argmin(advertised[a]);b=max((i for i in range(6) if i!=a),key=lambda i:advertised[i,q])
            q2=np.argmin(advertised[b]);c=max((i for i in range(6) if i not in (a,b)),key=lambda i:advertised[i,q2])
            m=tuple(sorted((a,b,c)));calls+=1;s,_=best(v,e,m)
            if s>1e-9:success=True;break
        rows.append((t,sd,int(success),calls,27*calls))
with Path(__file__).with_suffix('.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['trial','advertisement_noise_sd','successful_agreement','proposals','candidate_evaluations']);w.writerows(rows)
for sd in [0,.25,.5,1]:
    x=np.array([r[2:] for r in rows if r[1]==sd]);print(sd,x.mean(0))
