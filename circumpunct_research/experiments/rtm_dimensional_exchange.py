import numpy as np
import csv
from scipy.special import roots_legendre
from collections import Counter
from pathlib import Path
OUT=Path(__file__).parent
# Infinite axial direction, quadrature of transverse Fourier momenta.
# For 1D operator (2+m)G_n-G_{n-1}-G_{n+1}=delta_n,
# G_n=exp(-a|n|)/(2 sinh a), cosh a=1+m/2.
# Flux G_n-G_{n+1} has a finite limit even at m=0.
def flux(d,m,r,n=256):
    x,w=roots_legendre(n); k=(x+1)*np.pi/2; w=w/2
    l=2-2*np.cos(k)
    if d==1: M=np.array(m); W=np.array(1.)
    elif d==2: M=m+l; W=w
    elif d==3: M=m+l[:,None]+l[None,:]; W=w[:,None]*w[None,:]
    a=2*np.arcsinh(np.sqrt(M)/2)
    return float(np.sum(W*np.exp(-a*r)/(1+np.exp(a))))

def main():
    L=np.array([[1.,-1,0],[-1,2,-1],[0,-1,1]])
    eig,U=np.linalg.eigh(L); eig[np.abs(eig)<1e-12]=0
    radii=[1,2,3,4,6,8,12,16,24,32,48,64]
    rows=[]
    for d in (1,2,3):
        for m in (0,1,3):
            for r in radii:
                f=flux(d,m,r); fine=flux(d,m,r,512)
                rows.append(dict(kind='mode',dimension=d,mode=m,r=r,flux=fine,quadrature_delta=abs(f-fine)))
    # Equal source and receiver profiles: uniform, antisymmetric, symmetric zero-sum.
    profiles={'uniform':np.ones(3)/np.sqrt(3),'antisymmetric':np.array([1.,0,-1])/np.sqrt(2),'symmetric_neutral':np.array([1.,-2,1])/np.sqrt(6),'end_channel':np.array([1.,0,0]),'opposite_end':np.array([0.,0,1.])}
    for r in radii:
        fs=np.array([flux(3,m,r,512) for m in eig])
        for name,t in profiles.items():
            s=profiles['end_channel'] if name=='opposite_end' else t
            weights={'uniform':[1,0,0],'antisymmetric':[0,1,0],'symmetric_neutral':[0,0,1],'end_channel':[1/3,1/2,1/6],'opposite_end':[1/3,-1/2,1/6]}
            f=float(np.array(weights[name])@fs) # exact projections avoid roundoff leakage
            rows.append(dict(kind=name,dimension=3,mode='',r=r,flux=f,quadrature_delta=''))
    with open(OUT/'rtm_dimensional_exchange_results.csv','w') as f:
        wr=csv.DictWriter(f,fieldnames=rows[0].keys());wr.writeheader();wr.writerows(rows)
    print('Internal eigenvalues:',eig)
    print('Maximum quadrature difference:',max(x['quadrature_delta'] for x in rows if x['kind']=='mode'))
    for d in (1,2,3):
        f1=flux(d,0,16,512);f2=flux(d,0,64,512)
        print('dimension',d,'power exponent',-np.log(f2/f1)/np.log(4),'flux 16,64',f1,f2)
    for m in (1,3):
        f1=flux(3,m,16,512);f2=flux(3,m,64,512)
        print('mode',m,'decay corrected by r',-np.log((64.5*f2)/(16.5*f1))/48,'theory',2*np.arcsinh(np.sqrt(m)/2))
    for r in [1,2,4,8,16]:
        print('r',r,[(x['kind'],x['flux']) for x in rows if x['r']==r and x['kind']!='mode'])
    for k in range(1,5):
        counts=Counter({0:1})
        for _ in range(k):
            nxt=Counter()
            for a,v in counts.items():
                for b in (0,1,3):nxt[a+b]+=v
            counts=nxt
        print('recursive depth',k,'states',3**k,'distinct modes',len(counts),'zero degeneracy',counts[0])
    assert np.allclose(L@U,U*eig)
    assert max(x['quadrature_delta'] for x in rows if x['kind']=='mode')<1e-7
if __name__=='__main__':main()
