"""Ideal coax TEM control and rotating graph waves; not full Maxwell simulation."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,json
from pathlib import Path
O=Path(__file__).parent

def tem(n):
    dz=1/n;dt=.5*dz;z=np.arange(n)*dz;steps=n//2
    f=lambda q:np.sin(2*np.pi*q)+.3*np.sin(6*np.pi*q)
    V=f(z);I=f(z+dz/2+dt/2)
    E0=.5*np.mean(V**2+I**2);drift=[]
    for _ in range(steps):
        I-=dt/dz*(np.roll(V,-1)-V);V-=dt/dz*(I-np.roll(I,1));drift.append(abs(.5*np.mean(V**2+I**2)/E0-1))
    exact=f(z-steps*dt);Ia=(I+np.roll(I,1))/2
    return dict(n=n,error=float(np.linalg.norm(V-exact)/np.linalg.norm(exact)),energy_drift=float(max(drift)),power=float(np.mean(V*Ia))),z,V,exact

def ring():
    e=json.loads((O/'circumpunct_surface_91_example.json').read_text())['ring'];row=e['layers'][0];adj={i:[] for i in row['occupied']}
    for a,b in row['edges']:adj[a].append(b);adj[b].append(a)
    assert all(len(v)==2 for v in adj.values());order=[min(adj)]
    while len(order)<len(adj):order.append(next(x for x in adj[order[-1]] if x not in order))
    return order

def graph(order,twist=0,phase=0,disorder=0,seed=0):
    L,R,K=6,3,len(order);nodes=[(z,r,k) for z in range(L) for r in range(1,R+1) for k in order]+[(z,0,-1) for z in range(L)]
    ix={v:i for i,v in enumerate(nodes)};H=np.zeros((len(nodes),len(nodes)),complex);rng=np.random.default_rng(seed);links=[]
    def add(a,b,w,p=0):
        i,j=ix[a],ix[b];w*=np.exp(disorder*rng.normal());H[i,i]+=w;H[j,j]+=w;H[j,i]-=w*np.exp(1j*p);H[i,j]-=w*np.exp(-1j*p);links.append((i,j,w,p))
    for z in range(L):
        for r in range(1,R+1):
            for j,k in enumerate(order):
                add((z,r,k),(z,r,order[(j+1)%K]),.8,phase)
                if z<L-1:add((z,r,k),(z+1,r,order[(j+twist)%K]),1.)
                add((z,r,k),(z,r-1,k) if r>1 else (z,0,-1),1. if r>1 else 1/np.sqrt(K))
        if z<L-1:add((z,0,-1),(z+1,0,-1),1.)
    return H,[ix[(z,R,k)] for z in range(L-1) for k in order],[ix[(L-1,R,k)] for k in order],links

def signatures(H,src,obs):
    d,Q=np.linalg.eigh(H);return np.einsum('ok,tk,sk->tos',Q[obs],np.exp(-1j*np.outer(np.linspace(2,12,8),d)),Q[src].conj(),optimize=True).reshape(-1,len(src))
def recall(D,seed):
    rng=np.random.default_rng(seed);n,m=D.shape;B=D/np.maximum(np.linalg.norm(D,axis=0),1e-15);ids=np.repeat(np.arange(m),12)
    Y=D[:,ids]+np.sqrt(np.mean(abs(D)**2))*(rng.normal(size=(n,len(ids)))+1j*rng.normal(size=(n,len(ids))))/np.sqrt(2)
    single=float(np.mean(np.argmax(abs(B.conj().T@Y),axis=0)==ids));p=np.array([rng.choice(m,2,False) for _ in range(480)])
    Y=B[:,p[:,0]]+B[:,p[:,1]]*np.exp(1j*rng.uniform(0,2*np.pi,len(p)));Y+=.5*np.sqrt(2/n)*(rng.normal(size=Y.shape)+1j*rng.normal(size=Y.shape))/np.sqrt(2)
    top=np.argsort(abs(B.conj().T@Y),axis=0)[-2:].T
    return single,float(np.mean(np.all(np.sort(top,axis=1)==np.sort(p,axis=1),axis=1)))
def plastic(H,links,src,seed):
    rng=np.random.default_rng(seed);n=len(H);elig=[(i,j) for i,j,w,p in links if i in src and j in src];rng.shuffle(elig);used=set();pairs=[]
    for i,j in elig:
        if i not in used and j not in used:pairs.append((i,j));used.update((i,j))
        if len(pairs)==8:break
    d,Q=np.linalg.eigh(H);U=(Q*np.exp(-1j*.2*d))@Q.conj().T;corr=np.zeros(len(links));ii=np.array([l[0] for l in links]);jj=np.array([l[1] for l in links]);weights=np.array([l[2] for l in links])
    for _ in range(12):
        for k in rng.permutation(len(pairs)):
            i,j=pairs[k];a=(U[:,i]+U[:,j])/np.sqrt(2);corr=.97*corr+.03*np.real(a[ii].conj()*a[jj])
    inc=np.maximum(corr,0);inc*=weights.sum()*.08/max(inc.sum(),1e-15)
    def build(delta):
        G=H.copy()
        for (i,j,w,p),v in zip(links,delta):G[i,i]+=v;G[j,j]+=v;G[j,i]-=v;G[i,j]-=v
        return G
    def transfer(G,ps):
        d,Q=np.linalg.eigh(G);U=(Q*np.exp(-1j*.25*d))@Q.conj().T;return float(np.mean([abs(U[j,i])**2 for i,j in ps]))
    other=[p for p in elig if p not in pairs]
    return {name:{'trained':transfer(G,pairs),'other':transfer(G,other)} for name,G in [('fixed',H),('uniform',build(np.full(len(inc),inc.mean()))),('shuffled',build(rng.permutation(inc))),('adaptive',build(inc))]}

def main():
    temrows=[tem(n)[0] for n in [64,128,256,512]];print('TEM',temrows,flush=True);order=ring();H0,*_=graph(order);Ht,*_=graph(order,1);iso=float(np.max(abs(np.linalg.eigvalsh(H0)-np.linalg.eigvalsh(Ht))));print('isospectral difference',iso,flush=True)
    rows=[];pr=[]
    for seed in range(24):
        for t in (0,1):
            for p in (0,np.pi/16,np.pi/8,np.pi/4):
                H,src,tip,links=graph(order,t,p,.12,93000+seed);D=signatures(H,src,tip[:2]);s,b=recall(D,94000+seed);rows.append(dict(seed=seed,twist=t,phase=p,single=s,pair=b,signal_rms=float(np.sqrt(np.mean(abs(D)**2)))))
                if t==0 and p==0:pr.append(plastic(H,links,src,96000+seed))
        if seed in (0,7,15,23):print('completed seed',seed,flush=True)
    def agg(rr):return [dict(twist=t,phase=p,**{k:float(np.mean([r[k] for r in rr if r['twist']==t and r['phase']==p])) for k in ['single','pair','signal_rms']}) for t in (0,1) for p in (0,np.pi/16,np.pi/8,np.pi/4)]
    def pa(rr):return {k:{j:float(np.mean([r[k][j] for r in rr])) for j in ['trained','other']} for k in rr[0]}
    result=dict(tem=temrows,ring_order=order,uniform_twist_spectral_max_difference=iso,primary=agg(rows[:128]),replication=agg(rows[128:]),plastic_primary=pa(pr[:16]),plastic_replication=pa(pr[16:]),trials=rows,plastic_trials=pr)
    (O/'circumpunct_rotation_93_results.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if not k.endswith('trials')},indent=2),flush=True)
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(1,3,figsize=(15,4.5));_,z,V,exact=tem(64);ax[0].plot(z,exact,label='Exact');ax[0].plot(z,V,'--',label='FDTD');ax[0].set(xlabel='Normalized axial position',ylabel='Voltage',title='Ideal coax TEM pulse');ax[0].legend()
    for t in (0,1):
        s=[r for r in result['primary'] if r['twist']==t];ax[1].plot([r['phase']*180/np.pi for r in s],[100*r['single'] for r in s],marker='o',label=f'Single, twist {t}');ax[1].plot([r['phase']*180/np.pi for r in s],[100*r['pair'] for r in s],marker='s',ls='--',label=f'Pair, twist {t}')
    ax[1].set(xlabel='Angular link phase (degrees)',ylabel='Correct recall (%)',title='Sparse tip sensing');ax[1].legend(fontsize=8)
    names=list(result['plastic_primary']);x=np.arange(len(names));ax[2].bar(x-.18,[100*result['plastic_primary'][k]['trained'] for k in names],.36,label='Trained pairs');ax[2].bar(x+.18,[100*result['plastic_primary'][k]['other'] for k in names],.36,label='Other adjacent pairs');ax[2].set(xticks=x,xticklabels=names,ylabel='Received field norm (%)',title='Local coupling adaptation');ax[2].legend(fontsize=8)
    fig.suptitle('Experiment 93 | TEM control and phenomenological rotating graph waves');fig.tight_layout();fig.savefig(O/'circumpunct_rotation_93.png',dpi=160)
if __name__=='__main__':main()
