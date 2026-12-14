"""FR Spacetime v0.6: random straight-segment proximity and K6 linking.
Python 3 + NumPy; reproducible seed. Distances in unit-cube side units.
"""
import numpy as np
from itertools import combinations
import csv
from pathlib import Path
out=Path(__file__).resolve().parent
rng=np.random.default_rng(20261212)

def dot(a,b): return np.sum(a*b,axis=-1)
def segment_distance(p,q,r,s):
    u=q-p; v=s-r; w=p-r
    a=dot(u,u); b=dot(u,v); c=dot(v,v); d=dot(u,w); e=dot(v,w)
    den=a*c-b*b
    safe=np.where(den>1e-15,den,1)
    t=(b*e-c*d)/safe; z=(a*e-b*d)/safe
    dist=np.where((den>1e-15)&(t>=0)&(t<=1)&(z>=0)&(z<=1),dot(w+t[:,None]*u-z[:,None]*v,w+t[:,None]*u-z[:,None]*v),np.inf)
    for tt in (0,1):
        zz=np.clip((e+b*tt)/c,0,1)
        dr=w+tt*u-zz[:,None]*v; dist=np.minimum(dist,dot(dr,dr))
    for zz in (0,1):
        tt=np.clip((b*zz-d)/a,0,1)
        dr=w+tt[:,None]*u-zz*v; dist=np.minimum(dist,dot(dr,dr))
    return np.sqrt(np.maximum(dist,0))

def pierce(p,q,a,b,c):
    u=q-p; e1=b-a; e2=c-a; h=np.cross(u,e2); det=dot(e1,h)
    ok=np.abs(det)>1e-12; inv=1/np.where(ok,det,1)
    s=p-a; x=dot(s,h)*inv; k=np.cross(s,e1); y=dot(u,k)*inv; t=dot(e2,k)*inv
    return ok&(x>0)&(y>0)&(x+y<1)&(t>0)&(t<1)

def link_counts(P):
    count=np.zeros(len(P),int)
    for a,b,c in combinations(range(6),3):
        if a!=0: continue # one triangle per unordered complementary pair
        d,e,f=[i for i in range(6) if i not in (a,b,c)]
        hits=sum(pierce(P[:,i],P[:,j],P[:,a],P[:,b],P[:,c]).astype(int) for i,j in ((d,e),(e,f),(f,d)))
        count+=hits%2
    return count

def main():
    N=200000; rows=[]
    for d in range(2,6):
        P=rng.random((N,4,d)); dist=segment_distance(*P.transpose(1,0,2))
        for eps in (0.000001,.01,.05,.10):
            k=int(np.count_nonzero(dist<eps)); rows.append((d,eps,N,k,k/N))
    with (out/'fractal_independence_results.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['dimension','clearance_threshold','trials','near_contacts','fraction']);w.writerows(rows)
    for row in rows: print(row)
    P=rng.normal(size=(10000,6,3)); counts=link_counts(P)
    t=np.arange(6,dtype=float); moment=np.stack((t,t*t,t*t*t),axis=1)[None,:,:]
    hist=dict(zip(*np.unique(counts,return_counts=True)))
    print('K6 linked pairs histogram',hist,'moment curve',link_counts(moment),'parity failures',np.sum(counts%2!=1))
    with (out/'fractal_k6_links.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['linked_complementary_triangle_pairs','random_embeddings']);w.writerows(sorted(hist.items()))
if __name__=='__main__': main()
