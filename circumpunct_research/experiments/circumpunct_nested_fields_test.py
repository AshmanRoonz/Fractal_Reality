"""Experiment 33: conformal nested geometry and gauge-field coupling.
All calculations dimensionless, signature -+++. Prescribed test fields, not solutions.
"""
import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent
rng=np.random.default_rng(33)
eta=np.diag([-1.,1.,1.,1.]); I=np.eye(4)
# Exact Einstein tensor for conformal Minkowski metric

def G(d,H):
    return -2*H+2*np.outer(d,d)+eta*(2*np.sum(eta*H)+d@eta@d)
# Independent calculation: construct connection and derivatives, then Ricci

def direct(s,d,H):
    C=np.einsum('ac,b->abc',I,d)+np.einsum('ab,c->abc',I,d)-np.einsum('bc,a->abc',eta,eta@d)
    D=np.stack([np.einsum('ac,b->abc',I,H[:,k])+np.einsum('ab,c->abc',I,H[:,k])-np.einsum('bc,a->abc',eta,eta@H[:,k]) for k in range(4)],axis=0)
    R=np.einsum('aabc->bc',D)-np.einsum('caba->bc',D)+np.einsum('aad,dbc->bc',C,C)-np.einsum('acd,dab->bc',C,C)
    g=np.exp(2*s)*eta; inv=np.exp(-2*s)*eta
    return R-.5*g*np.sum(inv*R)

def cross(d,e):
    return 2*(np.outer(d,e)+np.outer(e,d))+2*eta*(d@eta@e)
# Test arbitrary local jets of smooth conformal fields; split reshuffling
errs=[]; naive=[]; split=[]; curve=[]; maxwell=[]; traces=[]; backreaction=[]
for k in range(256):
    s,t=rng.normal(0,.3,2); d,e=rng.normal(0,.3,(2,4)); H,K=rng.normal(0,.2,(2,4,4)); H=(H+H.T)/2; K=(K+K.T)/2
    exact=direct(s+t,d+e,H+K); nested=G(d,H)+G(e,K)+cross(d,e)
    errs.append(np.linalg.norm(exact-nested)); naive.append(np.linalg.norm(exact-G(d,H)-G(e,K))/max(np.linalg.norm(exact),1e-12))
    z=rng.normal(0,.2,4); Z=rng.normal(0,.2,(4,4)); Z=(Z+Z.T)/2
    split.append(np.linalg.norm(nested-G(d+z,H+Z)-G(e-z,K-Z)-cross(d+z,e-z)))
    curve.append(np.linalg.norm(exact))
    # Fixed arbitrary field strength in a conformal metric: classical Maxwell density and stress
    F=rng.normal(size=(4,4)); F=F-F.T
    def matter(sig):
        g=np.exp(2*sig)*eta; gi=np.exp(-2*sig)*eta; ff=np.sum(F*(gi@F@gi)); T=F@gi@F.T-.25*g*ff
        return -.25*np.exp(4*sig)*ff,T, np.sum(gi*T)
    L,T,tr=matter(s+t); L0,T0,_=matter(0)
    maxwell.append(abs(L-L0)); traces.append(abs(tr)); backreaction.append(np.linalg.norm(T-np.exp(-2*(s+t))*T0))
# External field example: weak-field tidal tensor from distant point mass at origin, radial position R.
# Exact Hessian of -M/r; finite difference with spacing h to verify. Uniform acceleration has no Hessian.
R=10.; M=1.; x=np.array([R,0.,0.]); h=.001
potential=lambda x:-M/np.linalg.norm(x)
D=np.zeros((3,3)); eye=np.eye(3)
for i in range(3):
    for j in range(3):
        a=h*eye[i]; b=h*eye[j]
        D[i,j]=(potential(x+a+b)-potential(x+a-b)-potential(x-a+b)+potential(x-a-b))/(4*h*h)
expected=M/R**3*np.diag([-2,1,1]); tidal_err=np.linalg.norm(D-expected)
# Cross term strength vs relative inner amplitude, fixed independent gradients, Hessian zero
amps=np.linspace(0,2,81); d=np.array([0.,.3,.2,-.1]); e=np.array([.1,-.2,.4,.3]); zero=np.zeros((4,4))
cn=[np.linalg.norm(cross(d,a*e)) for a in amps]; rel=[np.linalg.norm(G(d+a*e,zero)-G(d,zero)-G(a*e,zero))/max(np.linalg.norm(G(d+a*e,zero)),1e-12) for a in amps]
results={'seed':33,'samples':256,'max_curvature_identity_error':max(errs),'mean_naive_relative_error':float(np.mean(naive)),'median_naive_relative_error':float(np.median(naive)),'max_split_invariance_error':max(split),'max_maxwell_action_error':max(maxwell),'max_maxwell_trace_error':max(traces),'max_maxwell_stress_scaling_error':max(backreaction),'tidal_hessian':D.tolist(),'tidal_expected':expected.tolist(),'tidal_error':tidal_err,'tidal_trace':float(np.trace(D)),'amplitudes':amps.tolist(),'cross_norms':cn,'relative_errors':rel}
(P/'circumpunct_nested_fields_results.json').write_text(json.dumps(results,indent=2))
fig, ax=plt.subplots(figsize=(8,4.5)); ax.plot(amps,rel,label='Relative error if cross term omitted'); ax.set(xlabel='Inner field amplitude (relative units)',ylabel='Relative Einstein tensor error',title='Nested fields: nonlinear interaction cannot be omitted'); ax.grid(alpha=.25); ax.legend(); fig.tight_layout(); fig.savefig(P/'circumpunct_nested_fields_test.png',dpi=160); plt.close(fig)
print({k:v for k,v in results.items() if k not in ['amplitudes','cross_norms','relative_errors']})
