"""Controlled example: equal cut size and quotient, different dynamical closure."""
import numpy as np, csv
from pathlib import Path
from fractal_emergent_wholes import assess, Pmat

def build(uneven=False,m=8,g=8):
    A=np.zeros((m*g,m*g),dtype=bool)
    def edge(i,j):A[i,j]=A[j,i]=True
    for a in range(g):
        for i in range(m):edge(a*m+i,a*m+(i+1)%m)
        b=(a+1)%g
        if not uneven:
            for i in range(m):edge(a*m+i,b*m+i)
        else:
            # First half of each block has two rightward links; second half two leftward links.
            for i in range(m//2):
                edge(a*m+i,b*m+m//2+i)
                edge(a*m+i,b*m+m//2+(i+1)%(m//2))
    return A,np.repeat(np.arange(g),m)
if __name__=='__main__':
    rows=[]; quot=[]
    for uneven in [False,True]:
        A,lab=build(uneven); P=Pmat(lab); k=.25; L=np.diag(A.sum(axis=1))-A; C=P@L@P.T; quot.append(C)
        err,res=assess(A,lab,k); B=k*(np.eye(len(A))-P.T@P)@L@P.T
        rows.append(dict(architecture='uneven' if uneven else 'balanced',n=len(A),groups=len(P),degree_min=A.sum(axis=1).min(),degree_max=A.sum(axis=1).max(),cut_fraction=np.sum(A*(lab[:,None]!=lab[None,:]))/A.sum(),aggregate_error=err,closure_residual=res,hidden_coupling_norm=np.linalg.norm(B)))
    assert np.allclose(*quot)
    with Path(__file__).with_suffix('.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print(rows)
