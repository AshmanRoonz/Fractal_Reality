"""Synthetic Bayesian experiment selection and correction. Run with Python 3 + numpy."""
import numpy as np
import csv
from pathlib import Path
OUT=Path(__file__).resolve().parent
N=512; H=64; EPS=.05; T=80
rng=np.random.default_rng(20261213)
models=np.arange(H)
# 16 parity tests (including all six individual bits), 48 rare equality tests.
masks=np.array([1,2,4,8,16,32,3,5,9,17,33,6,10,18,34,12])
A=np.array([[int(int(h&m).bit_count()%2) for m in masks]+[int(h==j) for j in range(48)] for h in models],dtype=float)
# Pre-generate paired environments and observation errors; no policy sees truth.
truth0=rng.integers(H,size=N); truth1=truth0^(1<<rng.integers(6,size=N))
noise=rng.random((T,N))<EPS
idx=np.arange(N); neighbors=models[:,None]^(1<<np.arange(6))
def h2(x):
    x=np.clip(x,1e-15,1-1e-15)
    return -x*np.log2(x)-(1-x)*np.log2(1-x)
def run(name,policy,drift=False,hazard=0.,freeze=False):
    r=np.random.default_rng(777); p=np.full((N,H),1/H); rows=[]; first=np.full(N,T+1); recover=np.full(N,T+1)
    for t in range(T):
        truth=truth1 if drift and t>=40 else truth0
        if hazard: p=(1-hazard)*p+hazard*p[:,neighbors].mean(axis=2)
        if policy=='active':
            q=EPS+(1-2*EPS)*(p@A)
            score=h2(q)-h2(EPS)
            # Random tie-breaking at floating point precision.
            j=np.argmax(score+1e-12*r.random(score.shape),axis=1)
        elif policy=='parity': j=r.integers(16,size=N)
        elif policy=='cycle': j=np.full(N,t%6)
        else: j=r.integers(A.shape[1],size=N)
        if not(freeze and t>=40):
            y=A[truth,j].astype(bool)^noise[t]
            likelihood=np.where(A[:,j].T==y[:,None],1-EPS,EPS)
            p*=likelihood; p/=p.sum(axis=1,keepdims=True)
        pred=p.argmax(axis=1); confidence=p.max(axis=1); correct=pred==truth
        good=correct&(confidence>=.95)
        if t<40: first[(first==T+1)&good]=t+1
        if t>=40: recover[(recover==T+1)&good]=t-39
        rows.append(dict(experiment='change' if drift else 'stationary',policy=name,step=t+1,accuracy=correct.mean(),confident_wrong=((~correct)&(confidence>=.95)).mean(),correct_confident=good.mean(),entropy=(-p*np.log2(np.maximum(p,1e-300))).sum(axis=1).mean()))
    print(name,'change' if drift else 'stationary','first95 median',np.median(first),'recovery median',np.median(recover),'first95 count',sum(first<=40),'recover count',sum(recover<=40))
    for t in [8,12,20,40,41,45,50,60,80]:
        z=rows[t-1]; print(t,*(round(z[k],3) for k in ['accuracy','correct_confident','confident_wrong','entropy']))
    return rows
if __name__=='__main__':
    rows=[]
    for n,p in [('Curiosity','active'),('Random all','random'),('Random parity','parity'),('Systematic bits','cycle')]: rows+=run(n,p)
    for n,p,h,f in [('Frozen','active',0,True),('Static Bayesian','active',0,False),('Revisable random','random',.02,False),('Revisable curiosity','active',.02,False),('Revisable parity','parity',.02,False)]: rows+=run(n,p,True,h,f)
    with open(OUT/'recursive_curiosity.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
