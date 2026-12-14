"""Coordinate-free edge-length Regge patch: flat vertex displacement and off-shell lifting.
Euclidean dimension D prescribed; geometry constructed from lengths, coordinates used only to generate flat tests.
Action convention S=sum hinge volumes times interior deficit or boundary exterior angle.
"""
import numpy as np, itertools as it, math, json
from pathlib import Path

def patch(D):
    outer=tuple(range(1,D+2)); vertices=(0,)+outer
    cells=[tuple(v for v in vertices if v!=i) for i in outer]
    hinges=list(it.combinations(vertices,D-1)); interior=[h for h in hinges if 0 in h]
    return outer,cells,hinges,interior

def lengths(D,r):
    l=np.full((D+2,D+2),np.sqrt(2.)); np.fill_diagonal(l,0); l[0,1:]=l[1:,0]=r; return l

def gram(l,vs):
    d=l[np.ix_(vs,vs)]**2; return (d[1:,0,None]+d[None,0,1:]-d[1:,1:])/2

def vol(l,h):
    g=gram(l,h); return np.sqrt(np.linalg.det(g))/math.factorial(len(h)-1)

def calc(D,r):
    outer,cells,hinges,interior=patch(D); l=lengths(D,r)
    angles={h:0. for h in hinges}
    for s in cells:
        g=gram(l,s); np.linalg.cholesky(g)
        # inner products of gradients of barycentric coordinate functions
        B=np.vstack([-np.ones(D),np.eye(D)]); C=B@np.linalg.inv(g)@B.T
        for i,j in it.combinations(range(D+1),2):
            h=tuple(v for k,v in enumerate(s) if k not in (i,j))
            angles[h]+=np.arccos(np.clip(-C[i,j]/np.sqrt(C[i,i]*C[j,j]),-1,1))
    deficits=np.array([(2*np.pi if 0 in h else np.pi)-angles[h] for h in hinges]); vols=np.array([vol(l,h) for h in hinges]);
    # exact volume gradient w.r.t. interior radial lengths using determinant derivative
    J=np.zeros((len(hinges),D+1))
    for n,h in enumerate(hinges):
        if 0 not in h: continue
        G=gram(l,h); inv=np.linalg.inv(G)
        for a,v in enumerate(h[1:]):
            # dG_ab/dr_j = r_j(delta_aj+delta_bj)
            J[n,v-1]=vols[n]*r[v-1]*inv[a,:].sum()
    return float(vols@deficits), J.T@deficits, deficits[[i for i,h in enumerate(hinges) if 0 in h]], J

def hess(D,r,step):
    I=np.eye(len(r)); H=np.column_stack([(calc(D,r+step*e)[1]-calc(D,r-step*e)[1])/(2*step) for e in I]); return (H+H.T)/2, np.linalg.norm(H-H.T)

def flat(D,b):
    # regular outer simplex vertices e_i in hyperplane sum x=1; x=b
    delta=b[None,:]-np.eye(D+1); r=np.linalg.norm(delta,axis=1)
    basis=np.linalg.qr(np.vstack([np.eye(D),-np.ones(D)]))[0]
    Y=delta@basis/r[:,None]; return r,Y

def scalar_stiffness(l,cells,mu=0.):
    K=np.zeros_like(l); D=len(cells[0])-1
    for cell in cells:
        g=gram(l,cell); V=np.sqrt(np.linalg.det(g))/math.factorial(D)
        B=np.vstack([-np.ones(D),np.eye(D)])
        local=V*(B@np.linalg.inv(g)@B.T)
        local+=mu**2*V*(np.ones((D+1,D+1))+np.eye(D+1))/((D+1)*(D+2))
        K[np.ix_(cell,cell)]+=local
    return K

def boundary_test(D,r):
    outer,cells,_,_=patch(D); l=lengths(D,r); out={}
    for mu in [0.,1.]:
        K=scalar_stiffness(l,cells,mu); coarse=scalar_stiffness(l,[outer],mu)[1:,1:]
        red=K[1:,1:]-np.outer(K[1:,0],K[0,1:])/K[0,0]
        out[str(mu)]=float(np.linalg.norm(red-coarse)/np.linalg.norm(coarse))
    return out

def analyze(D,b):
    r,Y=flat(D,b); S,g,df,J=calc(D,r); H,asym=hess(D,r,1e-5); H2,_=hess(D,r,5e-6)
    vals=np.linalg.eigvalsh(H); scale=np.linalg.norm(H,2)
    v=np.linalg.svd(Y,full_matrices=True)[0][:,-1]; off=[]
    for eta in [0.001,0.01,0.03]:
        rr=r+eta*v; s,gg,dd,_=calc(D,rr); hh,_=hess(D,rr,5e-6); ev=np.linalg.eigvalsh(hh)
        off.append(dict(eta=eta,max_deficit=float(max(abs(dd))),gradient_norm=float(np.linalg.norm(gg)),eigenvalues=ev.tolist(),smallest_relative=float(min(abs(ev))/max(abs(ev)))))
    return dict(D=D,b=b.tolist(),scalar_boundary_errors=boundary_test(D,r),action=S,max_deficit=float(max(abs(df))),gradient_norm=float(np.linalg.norm(g)),eigenvalues=vals.tolist(),gauge_residual=float(np.linalg.norm(H@Y)/scale),hessian_refinement=float(np.linalg.norm(H-H2)/scale),asymmetry=float(asym),rank=int(np.sum(abs(vals)>scale*1e-6)),off_shell=off)

if __name__=='__main__':
    rng=np.random.default_rng(7391); cases=[]
    for D in [3,4,5]:
        for rep in range(6):
            b=np.ones(D+1)/(D+1) if rep==0 else rng.dirichlet(np.ones(D+1)*12)
            cases.append(analyze(D,b))
    # identity of action on flat patch, and gauge directions annihilate linearized EOM
    summary={}
    for D in [3,4,5]:
        rows=[x for x in cases if x['D']==D]; summary[str(D)]={'rank':[x['rank'] for x in rows],'max_scalar_massless_error':max(x['scalar_boundary_errors']['0.0'] for x in rows),'max_scalar_massive_error':max(x['scalar_boundary_errors']['1.0'] for x in rows),'max_action_range':max(x['action'] for x in rows)-min(x['action'] for x in rows),'max_flat_deficit':max(x['max_deficit'] for x in rows),'max_gauge_residual':max(x['gauge_residual'] for x in rows),'max_hessian_refinement':max(x['hessian_refinement'] for x in rows),'regular':rows[0]}
    result={'method':'Euclidean Regge action on subdivided regular simplex. No fitted parameters. Interior radial edge lengths independent. Off-shell displacements along normal to flat family. Hessian via centered differentiation of Schlaefli gradient.','summary':summary,'cases':cases}
    Path(__file__).with_name('circumpunct_local_reference_results.json').write_text(json.dumps(result,indent=2)); print(json.dumps(summary,indent=2))
