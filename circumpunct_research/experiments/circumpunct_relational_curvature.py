"""Toy quantum-to-classical relational geometry; no gravity assumed.
Four fixed regular tetrahedron vertices and one interior point in two positions.
Each spin Z labels a flat squared-distance matrix. Independent |+x> spins
produce binomial outcomes for the averaged squared-distance observables.
Compare that map to averaging positions and then computing distances.
"""
import numpy as np
from scipy.stats import binom
from itertools import combinations
V=np.array([[1,1,1],[1,-1,-1],[-1,1,-1],[-1,-1,1]],float)/(2*np.sqrt(2))
s=.15
C=np.eye(5)-np.ones((5,5))/5

def distances(p):
    X=np.vstack((V,p)); return np.sum((X[:,None,:]-X[None,:,:])**2,axis=-1)

def gram(D): return -.5*C@D@C

def deficits(D):
    out=[]
    for i in range(4):
        angles=0.
        for j,k in combinations([j for j in range(4) if j!=i],2):
            L=D[i,4]
            a=(L+D[i,j]-D[4,j])/2
            b=(L+D[i,k]-D[4,k])/2
            dot=(D[i,j]+D[i,k]-D[j,k])/2-a*b/L
            norm=np.sqrt((D[i,j]-a*a/L)*(D[i,k]-b*b/L))
            angles+=np.arccos(np.clip(dot/norm,-1,1))
        out.append(2*np.pi-angles)
    return np.array(out)

Dp=distances([s,0,0]); Dm=distances([-s,0,0]); Dbar=(Dp+Dm)/2
for label,D in [('flat +',Dp),('flat -',Dm),('average',Dbar)]:
    print(label,'Gram eigenvalues',np.linalg.eigvalsh(gram(D)),'deficits',deficits(D))
assert max(np.max(np.abs(deficits(D))) for D in [Dp,Dm])<1e-12
r2=3/8+s*s
exact=2*np.pi-3*np.arccos((r2-.5)/(2*r2-.5))
assert np.max(np.abs(deficits(Dbar)-exact))<1e-12
print('exact deficit',exact)
print('N, mean edge-averaged deficit, SD, mean position coarse deficit, distance RMS SD')
for n in [1,2,4,16,64,256,1024]:
    j=np.arange(n+1); w=binom.pmf(j,n,.5); t=j/n
    ep=np.array([deficits(a*Dp+(1-a)*Dm).mean() for a in t])
    pos=np.array([np.max(np.abs(deficits(distances([s*(2*a-1),0,0])))) for a in t])
    mu=w@ep; sd=np.sqrt(w@((ep-mu)**2))
    # each of the four internal squared distances has the same variance
    sd_d=abs(Dp[0,4]-Dm[0,4])/(2*np.sqrt(n))
    print(n,mu,sd,max(pos),sd_d)
# Verify the covariance identity and PSD for all mixtures, and exact associativity
rng=np.random.default_rng(2026)
err=0; min_eig=0; path=0
for _ in range(100):
    m=rng.uniform(-1,1); a=(m+1)/2
    D=a*Dp+(1-a)*Dm; DD=distances([m*s,0,0]); DD[:4,4]+=s*s*(1-m*m);DD[4,:4]+=s*s*(1-m*m)
    err=max(err,np.max(abs(D-DD)));min_eig=min(min_eig,np.linalg.eigvalsh(gram(D))[0])
    p=rng.integers(0,2,64); arr=np.array([Dp if i else Dm for i in p]); path=max(path,np.max(abs(arr.mean(0)-arr.reshape(8,8,5,5).mean(1).mean(0))))
print('covariance identity error',err,'minimum Gram eigenvalue',min_eig,'grouping error',path)
# GHZ vs incoherent mixture: same distributions for commuting Z distances,
# but different global X-parity expectation.
n=5; ghz=np.zeros(2**n);ghz[[0,-1]]=1/np.sqrt(2)
rho=np.outer(ghz,ghz);mix=np.diag(np.diag(rho)); parity=np.fliplr(np.eye(2**n))
print('GHZ/mixture diagonal error',np.max(abs(np.diag(rho)-np.diag(mix))),'X parity',np.trace(rho@parity),np.trace(mix@parity))
