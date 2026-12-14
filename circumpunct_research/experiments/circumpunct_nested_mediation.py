"""Experiment 34: reciprocal field mediation and exact/approximate elimination.
Dimensionless harmonic network; no GR/QFT claims. Reproduce with numpy/scipy/matplotlib.
"""
import numpy as np, json
from pathlib import Path
import matplotlib.pyplot as plt
from scipy.linalg import eigh
P=Path(__file__).resolve().parent
N=41; CHILD=4; LENGTH=9; OMEGA=.25; GAMMA=.035
ATTACH=[8,16,24,32]
CENTERS=[N+i*LENGTH for i in range(CHILD)]
BOUNDARIES=[c+LENGTH-1 for c in CENTERS]
R=np.arange(N); I=np.arange(N,N+CHILD*LENGTH)
MID=np.array([i for i in I if i not in CENTERS+BOUNDARIES]); R1=np.array(list(R)+CENTERS+BOUNDARIES)

def graph(seed,cut=None):
    rng=np.random.default_rng(seed); edges=[]
    for i in range(N-1): edges.append((i,i+1,rng.uniform(.85,1.15),'parent'))
    for c,b,p in zip(CENTERS,BOUNDARIES,ATTACH):
        for j in range(c,b): edges.append((j,j+1,rng.uniform(.85,1.15),'inner'))
        edges.append((b,p,rng.uniform(.65,.95),'interface'))
    K=OMEGA**2*np.eye(N+CHILD*LENGTH)
    for i,j,w,typ in edges:
        if cut=='inner' and (i,j)==(CENTERS[0]+3,CENTERS[0]+4): continue
        if cut=='interface' and (i,j)==(BOUNDARIES[0],ATTACH[0]): continue
        K[i,i]+=w; K[j,j]+=w; K[i,j]-=w; K[j,i]-=w
    return K,edges

def schur(D,r,i):
    return D[np.ix_(r,r)]-D[np.ix_(r,i)]@np.linalg.solve(D[np.ix_(i,i)],D[np.ix_(i,r)])

def trajectory(K,site,t):
    lam,V=eigh(K); w=np.sqrt(lam); q=(np.sin(t[:,None]*w)/w*V[site])@V.T; p=(np.cos(t[:,None]*w)*V[site])@V.T
    E=.5*(np.sum(p*p,axis=1)+np.einsum('ti,ij,tj->t',q,K,q))
    return q,p,E

def response(K,omega):
    z=omega**2+1j*GAMMA*omega; D=K-z*np.eye(len(K)); H=np.linalg.inv(D)
    exact=schur(D,R,I); direct=np.linalg.inv(exact)
    D1=schur(D,R1,MID); stage=schur(D1,np.arange(N),np.arange(N,len(R1)))
    Kii=K[np.ix_(I,I)]; Kri=K[np.ix_(R,I)]; T=np.linalg.solve(Kii,Kri.T)
    K0=K[np.ix_(R,R)]-Kri@T; M0=np.eye(N)+T.T@T
    h0=np.linalg.inv(K0-z*np.eye(N)); h1=np.linalg.inv(K0-z*M0)
    true=H[:N,:N]; norm=np.linalg.norm(true)
    return [np.linalg.norm(direct-true)/norm,np.linalg.norm(stage-exact)/np.linalg.norm(exact),np.linalg.norm(h0-true)/norm,np.linalg.norm(h1-true)/norm,abs(H[CENTERS[0],ATTACH[0]]-H[ATTACH[0],CENTERS[0]])]

def main():
    t=np.linspace(0,80,4001); freqs=np.geomspace(.025,2.4,100); allres=[]; trials=[]; curves={}
    for seed in range(34,46):
        K,edges=graph(seed); c=CENTERS[0]; b=BOUNDARIES[0]; a=ATTACH[0]; r=[]
        for mode in [None,'inner','interface']:
            KK,_=graph(seed,mode); q,p,E=trajectory(KK,c,t); qrev,_,_=trajectory(KK,a,t)
            # Child energy includes interface spring; derivative equals work from parent velocity.
            child=np.arange(c,b+1); w=next(w for i,j,w,typ in edges if i==b and j==a) if mode!='interface' else 0.
            childE=.5*(np.sum(p[:,child]**2,axis=1)+OMEGA**2*np.sum(q[:,child]**2,axis=1))
            for i,j,k,typ in edges:
                if c<=i<=b and c<=j<=b and not (mode=='inner' and (i,j)==(c+3,c+4)):
                    childE+=.5*k*(q[:,i]-q[:,j])**2
            childE+=.5*w*(q[:,b]-q[:,a])**2
            power=w*(q[:,a]-q[:,b])*p[:,a]
            integral=np.r_[0,np.cumsum((power[1:]+power[:-1])*.5*np.diff(t))]
            r.append(dict(mode=mode or 'intact',parent_peak=float(np.max(abs(q[:,a]))),boundary_peak=float(np.max(abs(q[:,b]))),other_center_peak=float(np.max(abs(q[:,CENTERS[1]]))),reciprocity_max=float(np.max(abs(q[:,a]-qrev[:,c]))),energy_relative_drift=float(np.max(abs(E-E[0]))/E[0]),flux_balance_max=float(np.max(abs(childE-childE[0]-integral))/E[0])))
            if seed==34: curves[mode or 'intact']={'parent':q[:,a].tolist(),'boundary':q[:,b].tolist(),'other_center':q[:,CENTERS[1]].tolist()}
        tests=np.array([response(K,w) for w in freqs]); allres.append(tests); trials.append({'seed':seed,'runs':r,'eliminated_min_frequency':float(np.sqrt(eigh(K[np.ix_(I,I)],eigvals_only=True)[0]))})
    A=np.array(allres); median=np.median(A,axis=0); low=freqs<=.1; mid=(freqs>=.3)&(freqs<=.8); high=freqs>=1.0
    bins={name:{'static_median_relative_error':float(np.median(A[:,mask,2])),'mass_corrected_median_relative_error':float(np.median(A[:,mask,3]))} for name,mask in [('low_0.025_to_0.1',low),('mid_0.3_to_0.8',mid),('high_1_to_2.4',high)]}
    out={'config':{'parent_sites':N,'children':CHILD,'sites_per_child':LENGTH,'seeds':list(range(34,46)),'time_samples':len(t),'frequency_samples':len(freqs),'omega_pin':OMEGA,'response_damping':GAMMA},'trials':trials,'frequency_bins':bins,'exact_response_max_relative_error':float(A[:,:,0].max()),'two_stage_max_relative_error':float(A[:,:,1].max()),'frequency_reciprocity_max_absolute_error':float(A[:,:,4].max()),'frequencies':freqs.tolist(),'median_frequency_errors':median.tolist()}
    for idx,mode in enumerate(['intact','inner','interface']): out[mode]={k:float(np.mean([tr['runs'][idx][k] for tr in trials])) for k in r[0] if k!='mode'}; out[mode]['max_energy_drift']=max(tr['runs'][idx]['energy_relative_drift'] for tr in trials); out[mode]['max_flux_balance_error']=max(tr['runs'][idx]['flux_balance_max'] for tr in trials)
    (P/'circumpunct_nested_mediation_results.json').write_text(json.dumps(out,indent=2))
    fig,ax=plt.subplots(2,2,figsize=(11,7),layout='constrained')
    for mode in curves: ax[0,0].plot(t,curves[mode]['parent'],label=mode)
    ax[0,0].set(title='Local center impulse: greater-field response',xlabel='Time',ylabel='Parent attachment displacement'); ax[0,0].legend()
    for mode in curves: ax[0,1].plot(t,curves[mode]['boundary'],label=mode)
    ax[0,1].set(title='Center-to-boundary mediation',xlabel='Time',ylabel='Boundary displacement'); ax[0,1].legend()
    ax[1,0].plot(t,curves['intact']['other_center']); ax[1,0].set(title='Another whole responds through greater field',xlabel='Time',ylabel='Second center displacement')
    for j,label in [(0,'Exact elimination'),(2,'Static approximation'),(3,'Mass-corrected approximation')]: ax[1,1].loglog(freqs,np.maximum(median[:,j],1e-17),label=label)
    ax[1,1].set(title='Coarse-graining: 12-seed median error',xlabel='Driving frequency',ylabel='Relative response error'); ax[1,1].legend(fontsize=8)
    fig.suptitle('Experiment 34 | Nested field mediation'); fig.savefig(P/'circumpunct_nested_mediation.png',dpi=165); plt.close(fig)
    print(json.dumps({k:v for k,v in out.items() if k not in ['trials','frequencies','median_frequency_errors']},indent=2))
if __name__=='__main__': main()
