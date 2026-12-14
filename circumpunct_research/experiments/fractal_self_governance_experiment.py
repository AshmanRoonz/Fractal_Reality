"""Distributed allocation with local feedback; normalized open-system model."""
import csv
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp

N = 8
r = np.array([.24,.20,.16,.12,.09,.08,.06,.05])
I = np.eye(N)
ring = np.roll(I,1,axis=0) + np.roll(I,-1,axis=0)
complete = np.ones((N,N))-I
split = np.zeros((N,N))
for start in (0,4):
    split[start:start+4,start:start+4] = np.ones((4,4))-np.eye(4)
bias = np.zeros(N); bias[-1]=.08
cases = {'fixed':(I*0,np.zeros(N)), 'ring':(ring,np.zeros(N)),
         'complete':(complete,np.zeros(N)), 'split':(split,np.zeros(N)),
         'biased_ring':(ring,bias)}
times = np.array([0,5,20,50,100,200,400,800])
rows=[]
for name,(W,b) in cases.items():
    def f(t,y):
        x,p=y[:N],y[N:]; e=r-x+b
        return np.r_[p-x,4*p*((W@p)*e-W@(p*e))]
    sol=solve_ivp(f,[0,times[-1]],np.ones(2*N)/N,t_eval=times,rtol=1e-10,atol=1e-12)
    assert sol.success
    print(name, 'max balance residual', max(np.max(abs(sol.y[N:].sum(axis=0)-1)),np.max(abs(sol.y[:N].sum(axis=0)-1))))
    for t,y in zip(times,sol.y.T):
        x,p=y[:N],y[N:]; error=np.abs(x-r).sum()/2
        rows.append([name,t,error,*x,*p])
        if t in (0,20,100,400,800): print(t, f'{error:.9f}',np.round(x,6))
with open(Path(__file__).with_name('fractal_self_governance_results.csv'),'w',newline='') as f:
    out=csv.writer(f);out.writerow(['model','time','allocation_error',*[f'x{i+1}' for i in range(N)],*[f'p{i+1}' for i in range(N)]]);out.writerows(rows)
