"""Two-level interface balancing on nested weighted oscillator networks.
No geometry assumed. Partitions and positive interface support are supplied.
Rows/columns are mixed pairwise; no global objective is evaluated.
"""
import numpy as np, csv
from pathlib import Path
from itertools import combinations
from scipy.linalg import eigh
OUT=Path(__file__).parent
M=4; G=3; F=4; N=M*G*F
P=np.kron(np.eye(M*G),np.ones((1,F))/np.sqrt(F))
R=np.kron(np.eye(M),np.ones((1,G))/np.sqrt(G)); T=R@P
pairs=list(combinations(range(M*G),2))
# within each supergroup all subgroup pairs; across supergroups in a cycle
macro=[(0,1),(1,2),(2,3),(0,3)]
pairs=[(i,j) for i,j in pairs if i//G==j//G or (i//G,j//G) in macro]

def mix(A,rng,sweeps,neutral=False):
    # each event averages two parallel rows or columns, preserving the total.
    # neutral uses a pair swap; it preserves marginal discrepancy.
    for _ in range(sweeps):
        for W in (A,A.T):
            i,j=rng.choice(W.shape[0],2,replace=False)
            a,b=W[i].copy(),W[j].copy()
            if neutral: W[i],W[j]=b,a
            else: W[i],W[j]=(a+b)/2,(a+b)/2
    return A

def initial(seed):
    rng=np.random.default_rng(seed)
    blocks={}
    for i,j in pairs:
        W=rng.lognormal(0,1.3,(F,F)); total=rng.uniform(.2,1.2) if i//G!=j//G else rng.uniform(1,2)
        blocks[i,j]=W/W.sum()*total
    return blocks

def fine(B,rng,steps,neutral=False):
    for W in B.values(): mix(W,rng,steps,neutral)

def coarse(B,rng,steps,neutral=False):
    for a,b in macro:
        W=np.array([[B[a*G+i,b*G+j].sum() for j in range(G)] for i in range(G)])
        Wnew=mix(W.copy(),rng,steps,neutral)
        for i in range(G):
            for j in range(G): B[a*G+i,b*G+j]*=Wnew[i,j]/W[i,j]

def stiffness(B):
    A=np.zeros((N,N))
    for g in range(M*G):
        for i in range(F):
            a=g*F+i; b=g*F+(i+1)%F; A[a,b]=A[b,a]=.4
    for (i,j),W in B.items(): A[i*F:(i+1)*F,j*F:(j+1)*F]=W; A[j*F:(j+1)*F,i*F:(i+1)*F]=W.T
    return np.eye(N)+np.diag(A.sum(axis=1))-A

def residual(H,P):
    C=P@H@P.T
    return np.linalg.norm(P@H-C@P)/np.linalg.norm(P@(H-np.eye(len(H))))

def trajectory(H,x,v,t):
    e,V=eigh(H); w=np.sqrt(e)
    return V@(np.cos(w[:,None]*t)*(V.T@x)[:,None]+np.sin(w[:,None]*t)*(V.T@v/w)[:,None])

def errors(H,P,seed):
    rng=np.random.default_rng(seed+40000); t=np.linspace(0,50,301); C=P@H@P.T
    err=[]
    for _ in range(4):
        x=rng.normal(size=N); v=rng.normal(size=N)
        y=P@trajectory(H,x,v,t); pred=trajectory(C,P@x,P@v,t)
        err.append(np.linalg.norm(y-pred)/np.linalg.norm(y))
    return np.mean(err)

def main():
    rows=[]
    for seed in range(24):
        B0=initial(seed); H0=stiffness(B0)
        for rule in ['initial','neutral','fine_only','coarse_only','recursive']:
            B={k:v.copy() for k,v in B0.items()}; rng=np.random.default_rng(seed+1000)
            if rule in ('fine_only','recursive','neutral'): fine(B,rng,100,rule=='neutral')
            if rule in ('coarse_only','recursive','neutral'): coarse(B,rng,100,rule=='neutral')
            H=stiffness(B)
            row=dict(seed=seed,rule=rule,fine_residual=residual(H,P),top_residual=residual(H,T),quotient_residual=residual(P@H@P.T,R),fine_prediction_error=errors(H,P,seed),top_prediction_error=errors(H,T,seed),top_quotient_change=np.linalg.norm(T@(H-H0)@T.T),weight_change=sum(w.sum() for w in B.values())-sum(w.sum() for w in B0.values()),max_weighted_degree=np.max(np.diag(H)-1))
            rows.append(row)
    with (OUT/'fractal_recursive_interface_adaptation.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader();w.writerows(rows)
    for rule in ['initial','neutral','fine_only','coarse_only','recursive']:
        rr=[r for r in rows if r['rule']==rule]; print(rule,{k:float(np.mean([r[k] for r in rr])) for k in rr[0] if k not in ('seed','rule')})
    print('maximum total weight drift',max(abs(r['weight_change']) for r in rows))
if __name__=='__main__':main()
