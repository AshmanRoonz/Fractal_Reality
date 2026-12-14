"""Experiment 30: second-order gauge and Bianchi checks in 4D.
All tensor jets have small integer coefficients. Operations use binary64;
halves/quarters and integer-scaled finite differentiation are exact here.
No microscopic or uniqueness derivation is claimed.
"""
import numpy as np, itertools as it, json
from pathlib import Path
N=4; I=range(N); eta=np.diag([-1.,1.,1.,1.]); zero=np.zeros((4,4)); zd=np.zeros((4,4,4)); zdd=np.zeros((4,4,4,4))

def gamma(d,dd):
    C=np.zeros((4,4,4)); D=np.zeros((4,4,4,4))
    for a,b,c in it.product(I,repeat=3):
        C[a,b,c]=eta[a,a]*(d[b,a,c]+d[c,a,b]-d[a,b,c])/2
        D[:,a,b,c]=eta[a,a]*(dd[:,b,a,c]+dd[:,c,a,b]-dd[:,a,b,c])/2
    return C,D

def ricci(D,C=None):
    R=np.einsum('iijk->jk',D)-np.einsum('kiji->jk',D)
    if C is not None: R+=np.einsum('iil,ljk->jk',C,C)-np.einsum('ikl,lji->jk',C,C)
    return R

def tensors(h,d,dd,h2=zero,d2=zd,dd2=zdd):
    C,D=gamma(d,dd); C2,D2=gamma(d2,dd2)
    U=eta@h
    C2-=np.einsum('ab,bjk->ajk',U,C)
    D2-=np.einsum('lab,bjk->lajk',np.einsum('ab,lbc->lac',eta,d),C)+np.einsum('ab,lbjk->lajk',U,D)
    R1=ricci(D); R2=ricci(D2,C)
    s1=np.trace(eta@R1); s2=np.trace(eta@R2-eta@h@eta@R1)
    G1=R1-eta*s1/2; G2=R2-eta*s2/2-h*s1/2
    return G1,G2,C,eta@G1,eta@G2-eta@h@eta@G1

def symmetric_derivatives(rng,rank):
    a=np.zeros((4,)* (rank+1))
    for inds in it.combinations_with_replacement(I,rank):
        v=rng.integers(-2,3,4)
        for p in set(it.permutations(inds)): a[(slice(None),)+p]=v
    return a

def pure_gauge(rng):
    # Pullback of Minkowski by y=x+epsilon*xi(x), at x=0.
    J=symmetric_derivatives(rng,1); H=symmetric_derivatives(rng,2); T=symmetric_derivatives(rng,3)
    h=eta@J+J.T@eta; h2=J.T@eta@J
    d=np.array([eta@H[:,:,k]+H[:,:,k].T@eta for k in I]); dd=np.array([[eta@T[:,:,k,l]+T[:,:,k,l].T@eta for l in I] for k in I])
    d2=np.array([H[:,:,k].T@eta@J+J.T@eta@H[:,:,k] for k in I])
    dd2=np.array([[T[:,:,k,l].T@eta@J+H[:,:,k].T@eta@H[:,:,l]+H[:,:,l].T@eta@H[:,:,k]+J.T@eta@T[:,:,k,l] for l in I] for k in I])
    G1,Q,*_=tensors(h,d,dd); L,*_=tensors(h2,d2,dd2)
    _,full,*_=tensors(h,d,dd,h2,d2,dd2)
    return G1,L,Q,full

def arbitrary_poly(rng):
    # Independent symmetric metric polynomial of total degree <=3.
    terms=[]
    for degree in range(4):
        for comb in it.combinations_with_replacement(I,degree):
            p=np.bincount(comb,minlength=4); A=np.triu(rng.integers(-2,3,(4,4))); A=A+A.T-np.diag(np.diag(A)); terms.append((p,A))
    def jet(x):
        def deriv(inds):
            v=np.zeros((4,4))
            for p,A in terms:
                q=p.copy(); fac=1
                for i in inds:
                    fac*=q[i]; q[i]-=1
                if fac: v+=fac*np.prod(x**q)*A
            return v
        return deriv(()),np.array([deriv((k,)) for k in I]),np.array([[deriv((k,l)) for l in I] for k in I])
    return jet

def bianchi(rng):
    jet=arbitrary_poly(rng); x=np.zeros(4); G1,G2,C,M1,M2=tensors(*jet(x))
    # Degree <=4 for the second-order mixed tensor, so 5-point derivative exact.
    D1=np.zeros(4); D2=np.zeros(4)
    for mu in I:
        for s,w in [(-2,1),(-1,-8),(1,8),(2,-1)]:
            x=np.zeros(4); x[mu]=s
            *_,A,B=tensors(*jet(x)); D1+=w*A[mu]; D2+=w*B[mu]
    correction=np.einsum('mmr,rn->n',C,M1)-np.einsum('rmn,mr->n',C,M1)
    return D1,D2,12*correction,D2+12*correction

def norm(a): return float(np.linalg.norm(a))
def main():
    rng=np.random.default_rng(30); alphas=[0.,.5,.99,1.,1.01,1.5,2.]; rows=[]; bs=[]
    for k in range(32):
        A,L,Q,F=pure_gauge(rng)
        rows.append(dict(seed_index=k,linear_first=norm(A),linear_only_second=norm(L),full_second=norm(F),split_second=norm(L+Q),alpha_residuals=[norm(L+a*Q) for a in alphas]))
    for k in range(12):
        A,D,C,F=bianchi(rng); bs.append(dict(index=k,linear_divergence=norm(A)/12,ordinary_quadratic_divergence=norm(D)/12,connection_correction=norm(C)/12,covariant_quadratic_divergence=norm(F)/12))
    out=dict(description='Second-order perturbative Einstein tensor, prescribed Minkowski geometry; pure coordinate pullbacks and off-shell Bianchi identity.',alphas=alphas,pure_gauge=rows,bianchi=bs,mean_alpha_residuals=np.mean([r['alpha_residuals'] for r in rows],axis=0).tolist(),max_full_second=max(r['full_second'] for r in rows),max_first=max(r['linear_first'] for r in rows),max_bianchi=max(r['covariant_quadratic_divergence'] for r in bs),mean_ordinary_divergence=float(np.mean([r['ordinary_quadratic_divergence'] for r in bs])))
    path=Path(__file__).with_name('circumpunct_nonlinear_gravity_results.json'); path.write_text(json.dumps(out,indent=2)); print(json.dumps({k:v for k,v in out.items() if k not in ['pure_gauge','bianchi']},indent=2))
    assert out['max_full_second']==0 and out['max_first']==0 and out['max_bianchi']==0
if __name__=='__main__': main()
