"""Refine a fixed Euclidean piecewise-flat Regge geometry (not re-solve it).
All new edge lengths are computed intrinsically from parent Gram matrices.
Compare additive hinge measures and a barycentric-cell curvature-square proxy.
Also evaluate the low-momentum scalar response of R+alpha R^2 gravity.
"""
import itertools as it, math, json
from pathlib import Path
import numpy as np
from circumpunct_local_reference import patch, lengths, gram, vol, flat


def invariants(l, cells, D):
    angles={}; shares={}; incidence={}; total=0.
    # A hinge is boundary iff contained in an exterior codimension-one face.
    facets={}
    for s in cells:
        for f in it.combinations(s,D): facets[f]=facets.get(f,0)+1
    boundary={h for f,n in facets.items() if n==1 for h in it.combinations(f,D-1)}
    for s in cells:
        G=gram(l,s); np.linalg.cholesky(G); V=vol(l,s); total+=V
        B=np.vstack([-np.ones(D),np.eye(D)]); C=B@np.linalg.inv(G)@B.T
        for i,j in it.combinations(range(D+1),2):
            h=tuple(v for k,v in enumerate(s) if k not in (i,j))
            ang=np.arccos(np.clip(-C[i,j]/np.sqrt(C[i,i]*C[j,j]),-1,1))
            angles[h]=angles.get(h,0.)+ang
            shares[h]=shares.get(h,0.)+V/math.comb(D+1,2)
    eps={h:(np.pi if h in boundary else 2*np.pi)-a for h,a in angles.items()}
    areas={h:vol(l,h) for h in eps}
    internal=[h for h in eps if h not in boundary]
    return dict(volume=total,regge=sum(areas[h]*eps[h] for h in eps),
      hinge_square=sum(areas[h]*eps[h]**2 for h in internal),
      hinge_cosine=sum(areas[h]*(1-np.cos(eps[h])) for h in internal),
      curvature_square_proxy=sum(4*areas[h]**2*eps[h]**2/shares[h] for h in internal),
      eps=eps,internal=internal)

def refine(l,cells,D,rng,random):
    n=len(l); new=np.zeros((n+len(cells),)*2); new[:n,:n]=l; subs=[]
    for i,s in enumerate(cells):
        v=n+i; b=rng.dirichlet(np.full(D+1,8.)) if random else np.full(D+1,1/(D+1))
        G=gram(l,s); u=b[1:]; x=np.vstack([np.zeros(D),np.eye(D)])-u
        ds=np.sqrt(np.einsum('ij,jk,ik->i',x,G,x))
        new[v,list(s)]=ds; new[list(s),v]=ds
        subs.extend(tuple(sorted((v,)+tuple(k for k in s if k!=j))) for j in s)
    return new,subs

def main():
    rng=np.random.default_rng(1129); rows=[]
    keys=['volume','regge','hinge_square','hinge_cosine','curvature_square_proxy']
    for D in [3,4,5]:
        for strength in [.005,.02,.05]:
            for rep in range(3):
                b=rng.dirichlet(np.full(D+1,15.)); r,Y=flat(D,b)
                normal=np.linalg.svd(Y,full_matrices=True)[0][:,-1]; r+=strength*normal
                _,cells,_,_=patch(D); l=lengths(D,r); base=invariants(l,cells,D)
                for random in [False,True]:
                    ll,cc=refine(l,cells,D,rng,random); fine=invariants(ll,cc,D)
                    old=set(base['eps']); new=set(fine['eps'])-old
                    rows.append(dict(D=D,strength=strength,rep=rep,random=random,base={k:base[k] for k in keys},refined={k:fine[k] for k in keys},relative={k:abs(fine[k]-base[k])/max(abs(base[k]),1e-30) for k in keys},old_deficit_error=max(abs(base['eps'][h]-fine['eps'][h]) for h in old),new_deficit=max(abs(fine['eps'][h]) for h in new),old_cells=len(cells),new_cells=len(cc)))
    summary={k:{'max_relative_error':max(r['relative'][k] for r in rows),'median_relative_error':float(np.median([r['relative'][k] for r in rows]))} for k in keys}
    # R+alpha R^2: Fourier static trace response R/(-kappa T)=1/(1+6 alpha k^2).
    alpha=.2; m=1/np.sqrt(6*alpha); ratios=[.01,.1,.3,1,3,10]
    response=[dict(k_over_m=x,relative_trace_response=1/(1+x*x),relative_GR_deviation=x*x/(1+x*x),scalar_omega_over_m=np.sqrt(1+x*x)) for x in ratios]
    result=dict(method=__doc__,summary=summary,max_old_deficit_error=max(r['old_deficit_error'] for r in rows),max_new_deficit=max(r['new_deficit'] for r in rows),cases=rows,continuum_analytic_evaluation=dict(alpha=alpha,m=m,response=response))
    Path(__file__).with_name('circumpunct_curvature_refinement_results.json').write_text(json.dumps(result,indent=2)); print(json.dumps({k:v for k,v in result.items() if k!='cases'},indent=2))
if __name__=='__main__': main()
