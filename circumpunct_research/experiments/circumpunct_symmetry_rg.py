"""Experiment 36: Gaussian block averaging and symmetry under spectral blocking.
Units: coarse spacing=1, microscopic spacing=1/b, scalar speed=1.
The scalar, Maxwell and linearized spin-2 kernels are inputs, not emergent.
"""
import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
rng=np.random.default_rng(36)
# exact coarse block average propagator in a periodic infinite-lattice Fourier description
# alias weights normalized as the squared Fourier transform of the block window.
def covariance(q,b,m=0.):
    r=np.arange(-(b//2), b-b//2)
    k=[v+2*np.pi*r for v in q]
    d=[2*b*np.sin(x/(2*b)) for x in k]
    w=[(np.sinc(x/(2*np.pi))/np.sinc(x/(2*np.pi*b)))**2 for x in k]
    den=d[0][:,None,None]**2+d[1][None,:,None]**2+d[2][None,None,:]**2+m*m
    weight=w[0][:,None,None]*w[1][None,:,None]*w[2][None,None,:]
    return float(np.sum(weight/den)), float(np.sum(weight))
# 20 independent directions at five wavelengths
n=rng.normal(size=(20,3)); n/=np.linalg.norm(n,axis=1)[:,None]
qs=np.vstack([n*r for r in [.15,.4,.8,1.2,2.]])
bs=[1,2,4,8,16,32]
curves=[]; weight_err=0
for b in bs:
    vals=[]
    for q in qs:
        v,w=covariance(q,b); vals.append(1/v); weight_err=max(weight_err,abs(w-1))
    curves.append(np.array(vals))
ref=curves[-1]; exact_q2=np.sum(qs**2,axis=1)
rows=[dict(block=b,relative_rms_vs_32=float(np.linalg.norm(y-ref)/np.linalg.norm(ref)), low_q_mean_relative_error=float(np.mean(abs(y[:20]/exact_q2[:20]-1)))) for b,y in zip(bs,curves)]
# low-frequency static response and gap: average over directions
rad=[.025,.05,.1,.2,.4,.8,1.2,2.]
masses=[0.,.25,.5]
response={str(m):[float(np.mean([covariance(r*v,16,m)[0] for v in n])) for r in rad] for m in masses}
# Ward identities for free Euclidean kernels, at nonzero off-shell frequency.
# K_2 is the linearized Einstein operator up to normalization; use Euclidean
# momenta to test null directions, NOT positivity or the Lorentzian spectrum.
def K1(p,v): return (p@p)*v-p*(p@v)
def K2(p,h):
    hp=h@p; tr=np.trace(h); pp=p@p
    return pp*h-np.outer(p,hp)-np.outer(hp,p)+np.outer(p,p)*tr+np.eye(4)*(p@hp-pp*tr)
def sym(p,x): return np.outer(p,x)+np.outer(x,p)
def resid(p,pg,x):
    v=pg; h=sym(pg,x); p2=p@p
    return np.linalg.norm(K1(p,v))/(p2*np.linalg.norm(v)),np.linalg.norm(K2(p,h))/(p2*np.linalg.norm(h))
ward=[]; tt_max=0; tt_rank=[]
qset=rng.normal(size=(128,3)); qset/=np.linalg.norm(qset,axis=1)[:,None]; qset*=rng.uniform(.2,2.5,(128,1))
freq=rng.uniform(.1,1.5,128); xi=rng.normal(size=(128,4))
for b in bs:
    good=[]; bad=[]
    for q,w,x in zip(qset,freq,xi):
        pf=np.r_[w,2*b*np.sin(q/(2*b))]; pc=np.r_[w,2*np.sin(q/2)]
        good.append(resid(pf,pf,x)); bad.append(resid(pc,pf,x))
        # TT projection on retained spatial momentum. Test two-dimensional range.
        nh=pf[1:]/np.linalg.norm(pf[1:]); P=np.eye(3)-np.outer(nh,nh)
        def tt(h): return P@h@P-.5*P*np.trace(P@h)
        basis=[]
        for i in range(3):
            for j in range(i,3):
                h=np.zeros((3,3)); h[i,j]=h[j,i]=1
                basis.append(tt(h).ravel())
        tt_rank.append(int(np.linalg.matrix_rank(np.array(basis),tol=1e-10)))
        h=tt(rng.normal(size=(3,3))); # symmetrize before checking
        h=(h+h.T)/2
        tt_max=max(tt_max,np.linalg.norm(h@nh),abs(np.trace(h)),np.linalg.norm(tt(h)-h))
    ward.append(dict(block=b,consistent_max=np.max(good,axis=0).tolist(),naive_mean=np.mean(bad,axis=0).tolist(),naive_max=np.max(bad,axis=0).tolist()))
# Spectral coarse graining of uncoupled Gaussian sectors preserves speed ratios.
# physical scalar/vector/tensor waves: omega_j=c_j |p_spatial|.
speeds=np.array([1.,.8,1.2]); disp=[]
for b in bs:
    p=2*b*np.sin(qset/(2*b)); mag=np.linalg.norm(p,axis=1); qmag=np.linalg.norm(qset,axis=1)
    omega=mag[:,None]*speeds
    disp.append(dict(block=b,mean_dispersion_error=float(np.mean(abs((mag/qmag)**2-1))), speed_ratios=np.mean(omega[:,1:]/omega[:,:1],axis=0).tolist()))
# Common mediator: elimination induces a rank-one coupling proportional to product
# of the microscopic couplings. No symmetry assumed to identify species strengths.
g=np.array([.7,1.3]); internal=np.array([[2.,-.4],[-.4,1.5]])
B=np.outer(g,np.array([1.,.4])); bare=np.diag([3.,4.]); eff=bare-B@np.linalg.solve(internal,B.T)
induced=bare-eff
res=dict(blocks=rows, alias_normalization_error=weight_err, radial_q=rad, covariance=response, ward=ward, tt_ranks=sorted(set(tt_rank)),tt_max_error=tt_max,dispersion=disp, mediator=dict(couplings=g.tolist(),induced_matrix=induced.tolist(),ratio=float(induced[1,1]/induced[0,0])))
(OUT/'circumpunct_symmetry_rg_results.json').write_text(json.dumps(res,indent=2))
fig,ax=plt.subplots(1,3,figsize=(14,4.4))
ax[0].loglog(bs[:-1],[r['relative_rms_vs_32'] for r in rows[:-1]],'o-'); ax[0].set(xlabel='Block size',ylabel='Relative RMS kernel error',title='3D block averaging\n(reference: block 32)')
for m in masses: ax[1].loglog(rad,response[str(m)],'o-',label=f'gap {m:g}')
ax[1].set(xlabel='Coarse wave number',ylabel='Static response',title='Gapless versus gapped');ax[1].legend()
ax[2].loglog(bs[1:],[r['naive_mean'][0] for r in ward[1:]],'o-',label='Vector: naive');ax[2].loglog(bs[1:],[r['naive_mean'][1] for r in ward[1:]],'o-',label='Tensor: naive');ax[2].loglog(bs,[max(r['consistent_max']) for r in ward],'o-',label='Consistent: max');ax[2].set(xlabel='Block size',ylabel='Normalized Ward residual',title='Preserving the derivative matters');ax[2].legend()
for a in ax: a.grid(alpha=.25)
fig.tight_layout();fig.savefig(OUT/'circumpunct_symmetry_rg.png',dpi=180)
print(json.dumps(res,indent=2))
