import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

N=12; GAMMA=.075; BASE=.045; BANDS=np.array([-.8,0.,.8]); SEEDS=list(range(32))+list(range(100,116))
OUT=Path(__file__).resolve().parent

def hamiltonian(freq,w):
    return np.diag(freq+w.sum(1))-w

def response(H,tones):
    # da/dt = -(gamma I + iH)a + b exp(-i omega t)
    eye=np.eye(N); b=np.ones(N)/np.sqrt(N)
    return np.linalg.solve(GAMMA*eye+1j*(H[None,:,:]-tones[:,None,None]*eye),np.broadcast_to(b,(len(tones),N))[...,None])[...,0]

def adaptive(freq,w,tones):
    for _ in range(12):
        a=np.abs(response(hamiltonian(freq,w),tones))
        a=a/np.maximum(np.linalg.norm(a,axis=0,keepdims=True),1e-12)
        similarity=np.clip(a.T@a,0,1)
        target=BASE*(.08+.92*similarity**3); np.fill_diagonal(target,0)
        w=.5*w+.5*target
    return w

def metrics(freq,labels,w,tones,target):
    H=hamiltonian(freq,w); a=response(H,tones); p=abs(a)**2
    shares=np.stack([p[:,labels==i].sum(1)/p.sum(1) for i in range(3)],axis=1)
    # pulse is initially in one cavity; evaluate mean energy in original family at t=5, and total energy decay.
    eig,V=np.linalg.eigh(H); times=np.array([0,1,2,5,10,20,30.]); energy=[]; own=[]; transfer=[]
    for t in times:
        U=(V*np.exp((-GAMMA-1j*eig)*t))@V.T
        P=abs(U)**2; energy.append(float(P.sum(0).mean())); own.append(float((P*(labels[:,None]==labels[None,:])).sum(0).mean()/P.sum(0).mean())); transfer.append(float((P*((labels[:,None]==labels[None,:]) & ~np.eye(N,dtype=bool))).sum(0).mean()/P.sum(0).mean()))
    mask=labels[:,None]!=labels[None,:]; diag=~np.eye(N,dtype=bool)
    return dict(selectivity=float(shares[np.arange(len(tones)),target].mean()),accuracy=float(np.mean(shares.argmax(1)==target)),cross_weight_fraction=float(w[mask].sum()/max(w.sum(),1e-12)),mean_weight=float(w[diag].mean()),pulse_family_t5=own[3],pulse_peer_t5=transfer[3],energy=energy,family=own,peer=transfer,energy_error=float(np.max(np.abs(np.array(energy)-np.exp(-2*GAMMA*times))))),shares

def run(seed):
    rng=np.random.default_rng(seed); labels=rng.permutation(np.repeat(np.arange(3),4)); freq=BANDS[labels]+rng.normal(0,.035,N)
    w=np.full((N,N),BASE); np.fill_diagonal(w,0)
    train=(BANDS[:,None]+rng.uniform(-.13,.13,(3,30))).ravel(); rng.shuffle(train)
    target=np.repeat(np.arange(3),80); tones=BANDS[target]+rng.uniform(-.18,.18,len(target))
    wa=adaptive(freq,w.copy(),train); tri=np.triu_indices(N,1); shuffled=np.zeros_like(w); shuffled[tri]=rng.permutation(wa[tri]); shuffled+=shuffled.T
    uniform=w*wa.sum()/w.sum(); isolated=np.zeros_like(w)
    variants={'fixed':w,'adaptive':wa,'equal_budget_uniform':uniform,'shuffled_adaptive':shuffled,'isolated':isolated}
    results={k:metrics(freq,labels,v,tones,target)[0] for k,v in variants.items()}
    return results,(freq,labels,variants,tones,target)

def main():
    runs=[]
    for seed in SEEDS:
        r,detail=run(seed); runs.append(r)
    keys=runs[0].keys(); scalar=['selectivity','accuracy','cross_weight_fraction','mean_weight','pulse_family_t5','pulse_peer_t5','energy_error']; summary={}
    for name, subset in [('primary',runs[:32]),('replication',runs[32:]),('all',runs)]:
        summary[name]={k:{m:np.mean([r[k][m] for r in subset],axis=0).tolist() for m in scalar+['energy','family','peer']} for k in keys}
    diff=np.array([r['adaptive']['selectivity']-r['equal_budget_uniform']['selectivity'] for r in runs]); rng=np.random.default_rng(2026); ci=np.quantile(rng.choice(diff,(5000,len(diff)),replace=True).mean(1),[.025,.975]); summary['paired_adaptive_minus_equal_budget']={'mean':float(diff.mean()),'bootstrap95':ci.tolist()}
    summary['config']={'cavities':N,'gamma':GAMMA,'base_edge':BASE,'seeds':SEEDS,'training_tones':90,'adaptation_iterations':12,'test_tones':240,'times':[0,1,2,5,10,20,30]}
    (OUT/'circumpunct_resonant_coax_74_results.json').write_text(json.dumps({'summary':summary,'per_seed':runs},indent=2))
    print(json.dumps(summary['all'],indent=2)); print('paired',summary['paired_adaptive_minus_equal_budget']); print('replication', {k:round(v['selectivity'],4) for k,v in summary['replication'].items()})
    _,(freq,labels,variants,_,_)=run(0); order=np.argsort(labels); sweep=np.linspace(-1.1,1.3,350); fig,ax=plt.subplots(2,2,figsize=(11,8)); names=list(keys); ss=summary['all'];
    ax[0,0].bar(range(len(names)),[ss[k]['selectivity'] for k in names]); ax[0,0].set_xticks(range(len(names)),['Fixed','Adaptive','Equal budget','Shuffled','Isolated'],rotation=20); ax[0,0].set_ylim(0,1); ax[0,0].set_ylabel('Energy fraction in target band'); ax[0,0].set_title('Held-out context selectivity')
    im=ax[0,1].imshow(variants['adaptive'][np.ix_(order,order)],vmin=0,vmax=BASE); fig.colorbar(im,ax=ax[0,1],label='Coupling'); ax[0,1].set_title('Adaptive coupling (sorted for display)')
    for k in ['fixed','adaptive','equal_budget_uniform','isolated']: ax[1,0].plot(summary['config']['times'],ss[k]['family'],marker='o',label=k)
    ax[1,0].set_xlabel('Time (normalized)'); ax[1,0].set_ylabel('Fraction of surviving pulse in original band'); ax[1,0].legend(fontsize=8); ax[1,0].set_title('Pulse localization')
    for i in range(3):
        a=response(hamiltonian(freq,variants['adaptive']),sweep); ax[1,1].plot(sweep,(abs(a[:,labels==i])**2).sum(1),label=f'Band {i+1}')
    ax[1,1].set_xlabel('Drive frequency offset'); ax[1,1].set_ylabel('Steady-state energy (arb.)'); ax[1,1].set_title('Adaptive frequency response, seed 0'); ax[1,1].legend(); fig.tight_layout(); fig.savefig(OUT/'circumpunct_resonant_coax_74.png',dpi=150)
if __name__=='__main__': main()
