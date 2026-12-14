import numpy as np,json
from pathlib import Path
from scipy.linalg import hadamard
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).resolve().parent
N=32; GAMMA=.12; DT=.15; K=4; NEW=2
# Rotating frame: da/dt = -gamma*a + i*J*a + f(t).
def patterns(rng,correlated):
    if not correlated:
        return hadamard(N)[rng.choice(N,K+NEW,replace=False)][:,rng.permutation(N)]*rng.choice([-1.,1.],N)
    P=np.tile(rng.choice([-1.,1.],N),(K+NEW,1))
    for p in P:p[rng.choice(N,8,replace=False)]*=-1
    return P

def evolve(a,J,drive,dt):
    def f(x):return -GAMMA*x+1j*(J@x)+drive
    k1=f(a);k2=f(a+dt*k1/2);k3=f(a+dt*k2/2);k4=f(a+dt*k3)
    return a+dt*(k1+2*k2+2*k3+k4)/6

def learn(P,rng,dt=DT,cycles=7,initial=None):
    J,a=(np.zeros((N,N)),np.zeros(N,complex)) if initial is None else (initial[0].copy(),initial[1].copy())
    hist=[]
    for _ in range(cycles):
        for idx in rng.permutation(len(P)):
            for t in range(round(6/dt)):
                drive=.4*P[idx] if t<round(1.2/dt) else 0.
                a=evolve(a,J,drive,dt)
                J+=dt*(.12*np.real(a[:,None]*a[None,:].conj())/N-.008*J)
                np.fill_diagonal(J,0)
            hist.append(float(np.linalg.norm(J)))
    return J,a,hist

def cues(P,rng,noise=0.,n=16):
    C=[]; ids=[]; masks=[]
    for j,p in enumerate(P):
        for _ in range(n):
            m=np.zeros(N,bool);m[rng.choice(N,8,replace=False)]=True
            c=p*m;c[rng.random(N)<noise]*=-1
            C.append(c);ids.append(j);masks.append(m)
    return np.array(C),np.array(ids),np.array(masks)

def recall(J,P,data,omega):
    C,ids,masks=data
    A=np.linalg.solve(GAMMA*np.eye(N)-1j*(J+omega*np.eye(N)),C.T).T
    A*=np.exp(-1j*np.angle(np.sum(A*C,axis=1)))[:,None]
    target=P[ids];pred=np.where(A.real>=0,1,-1);hidden=~masks
    scores=np.abs(A@P.T)/(np.linalg.norm(A,axis=1)[:,None]*np.sqrt(N)+1e-12)
    return {'hidden_accuracy':float(np.mean(pred[hidden]==target[hidden])),'pattern_identification':float(np.mean(scores.argmax(1)==ids)), 'hidden_amplitude_ratio':float(np.sqrt(np.mean(abs(A[hidden])**2))/max(np.sqrt(np.mean(abs(A[masks])**2)),1e-12))}

def shuffled(J,rng):
    i=np.triu_indices(N,1);S=np.zeros_like(J);S[i]=rng.permutation(J[i]);return S+S.T

def run(seed,corr,dt=DT):
    rng=np.random.default_rng(seed);P=patterns(rng,corr)
    J,a,h=learn(P[:K],rng,dt)
    omega=-float(np.linalg.eigvalsh(J)[-K:].mean())
    old=cues(P[:K],rng);noisy=cues(P[:K],rng,.15)
    variants={'untrained':np.zeros_like(J),'shuffled':shuffled(J,rng),'learned':J}
    pre={k:recall(v,P[:K],old,omega) for k,v in variants.items()}
    pre_noisy={k:recall(v,P[:K],noisy,omega) for k,v in variants.items()}
    Jn,an,hn=learn(P[K:],np.random.default_rng(seed+10000),dt,7,(J,a))
    Jr,ar,hr=learn(P,np.random.default_rng(seed+10000),dt,3,(J,a))
    new=cues(P[K:],rng);allcue=cues(P,rng)
    variants={'frozen':J,'new_only':Jn,'rehearsal':Jr}
    post={k:{'old':recall(v,P[:K],old,omega),'new':recall(v,P[K:],new,omega)} for k,v in variants.items()}
    allpost={k:recall(v,P,allcue,omega) for k,v in variants.items()}
    eig,V=np.linalg.eigh(J);ini=P[0].astype(complex);out=V@(np.exp((-GAMMA+1j*eig)*10)*(V.T@ini));err=abs(np.vdot(out,out).real/np.vdot(ini,ini).real-np.exp(-2*GAMMA*10))
    return {'pre':pre,'pre_noisy':pre_noisy,'post':post,'allpost':allpost,'omega':omega,'energy_error':float(err),'history':h,'max_eigen':float(eig[-1])}

def avg(x):
    if isinstance(x[0],dict):return {k:avg([v[k] for v in x]) for k in x[0]}
    return np.mean(x,axis=0).tolist()

def main():
    R={}
    for corr in [False,True]:
        name='correlated' if corr else 'orthogonal';rows=[run(s,corr) for s in list(range(24))+list(range(100,112))];R[name]={'primary':avg(rows[:24]),'replication':avg(rows[24:]),'per_seed':rows}
    R['refinement']={'coarse':avg(R['orthogonal']['per_seed'][:6]),'fine':avg([run(s,False,DT/2) for s in range(6)])}
    R['settings']={'N':N,'gamma':GAMMA,'dt':DT,'old_patterns':K,'new_patterns':NEW,'training_cycles':7,'exposure_duration':6,'pulse_duration':1.2,'rate':.12,'decay':.008,'cue_fraction':.25,'trials_per_pattern':16,'seeds_primary':list(range(24)),'seeds_replication':list(range(100,112))}
    (OUT/'circumpunct_online_memory_75_results.json').write_text(json.dumps(R,indent=2))
    for name in ['orthogonal','correlated']:
        for sub in ['primary','replication']:
            r=R[name][sub];print(name,sub,'omega',r['omega']);print('pre',r['pre']);print('noisy',r['pre_noisy']);print('post',r['post']);print('all',r['allpost'])
    print('refinement',[(k,R['refinement'][k]['pre']['learned']) for k in ['coarse','fine']])
    fig,ax=plt.subplots(2,2,figsize=(11,8));names=['untrained','shuffled','learned'];x=np.arange(3)
    for i,name in enumerate(['orthogonal','correlated']):
        r=R[name]['primary'];ax[0,0].bar(x+(i-.5)*.36,[r['pre'][k]['hidden_accuracy'] for k in names],.36,label=name);ax[0,1].bar(x+(i-.5)*.36,[r['pre_noisy'][k]['hidden_accuracy'] for k in names],.36,label=name)
    for a,title in zip(ax[0],['Clean partial cue','Partial cue with 15% bit flips']):a.set_xticks(x,names);a.set_ylim(0,1);a.set_ylabel('Unseen feature accuracy');a.set_title(title);a.legend()
    r=R['orthogonal']['primary'];names2=['frozen','new_only','rehearsal']
    for i,k in enumerate(['old','new']):ax[1,0].bar(x+(i-.5)*.36,[r['post'][n][k]['hidden_accuracy'] for n in names2],.36,label=k)
    ax[1,0].set_xticks(x,names2);ax[1,0].set_ylim(0,1);ax[1,0].set_ylabel('Unseen feature accuracy');ax[1,0].set_title('Sequential learning (orthogonal patterns)');ax[1,0].legend()
    ax[1,1].plot(r['history']);ax[1,1].set_xlabel('Experience');ax[1,1].set_ylabel('Coupling Frobenius norm');ax[1,1].set_title('Online structural change');fig.tight_layout();fig.savefig(OUT/'circumpunct_online_memory_75.png',dpi=150)
if __name__=='__main__':main()
