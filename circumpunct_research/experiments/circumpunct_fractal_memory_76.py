import numpy as np, json
from pathlib import Path
from scipy.linalg import hadamard
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
N=64; F=4; M=8; K=4; GAMMA=.12; THRESH=.16; CYCLES=10
OUT=Path(__file__).resolve().parent

def make_patterns(rng,flips):
    bases=hadamard(N)[rng.choice(N,F,False)][:,rng.permutation(N)]*rng.choice([-1,1],N)
    p=np.repeat(bases,2,axis=0).astype(float)
    for row in p: row[rng.choice(N,flips,False)]*=-1
    return p

class Bank:
    def __init__(self,k):
        self.J=np.zeros((k,N,N));self.n=np.zeros(k,int)
    def scores(self,c):
        return np.einsum('...i,kij,...j->...k',c,self.J,c,optimize=True)/np.maximum(np.sum(c*c,axis=-1,keepdims=True),1)
    def learn(self,p,slot=None):
        if slot is None:
            score=self.scores(p);score[self.n==0]=-np.inf
            empty=np.flatnonzero(self.n==0)
            slot=int(empty[0]) if len(empty) and score.max()<THRESH else int(score.argmax())
        update=np.outer(p,p)/N;np.fill_diagonal(update,0)
        self.n[slot]+=1;self.J[slot]+=(update-self.J[slot])/self.n[slot]
        return slot
    def choose(self,c):
        score=self.scores(c);score[...,self.n==0]=-np.inf
        return score.argmax(axis=-1)
    def recall(self,c,normalize=True):
        slots=self.choose(c);out=np.zeros_like(c,dtype=complex)
        for k in np.unique(slots):
            J=self.J[k];eig,V=np.linalg.eigh(J)
            # Common linewidth relative to peak eigenvalue in normalized condition.
            if normalize: eig=eig/max(eig[-1],1e-12)
            H=1/(GAMMA-1j*(eig-eig[-1]))
            a=((c[slots==k]@V)*H)@V.T
            a*=np.exp(-1j*np.angle(np.sum(a*c[slots==k],axis=1)))[:,None]
            out[slots==k]=a
        return np.where(out.real>=0,1,-1),slots

def trial(seed,flips):
    rng=np.random.default_rng(seed);p=make_patterns(rng,flips);fam=np.arange(M)//2
    banks={k:Bank(1 if k=='flat' else (8 if k=='adaptive8' else K)) for k in ['flat','random4','adaptive4','oracle4','adaptive8']}
    random_slots=np.repeat(np.arange(K),2);rng.shuffle(random_slots)
    assignment={k:np.zeros((CYCLES,M),int) for k in banks}
    for ep in range(CYCLES):
        for i in rng.permutation(M):
            for k,b in banks.items():
                slot={'flat':0,'random4':random_slots[i],'oracle4':fam[i]}.get(k)
                assignment[k][ep,i]=b.learn(p[i],slot)
    # Routing purity: best family in each occupied region, evaluated on full patterns, not used for learning.
    out={}
    for k,b in banks.items():
        slots=b.choose(p);purity=sum(np.bincount(fam[slots==j],minlength=F).max() for j in np.unique(slots))/M
        out[k]={'purity':float(purity),'occupied':int(np.count_nonzero(b.n)), 'routing':slots.tolist()}
    # identical partial cues for all architectures, independently generated after training
    for fraction in [.125,.25,.5]:
        for noise in [0,.15]:
            ids=np.repeat(np.arange(M),32);masks=np.zeros((len(ids),N),bool)
            for mask in masks:mask[rng.choice(N,round(N*fraction),False)]=True
            c=p[ids]*masks;c[rng.random(c.shape)<noise]*=-1
            for k,b in banks.items():
                pred,sl=b.recall(c);pred_raw,_=b.recall(c,False)
                target=p[ids];hidden=~masks
                out[k][f'{fraction}_{noise}']={'accuracy':float(np.mean(pred[hidden]==target[hidden])),'raw_accuracy':float(np.mean(pred_raw[hidden]==target[hidden])),'routing_consistency':float(np.mean(sl==b.choose(p)[ids]))}
    # Cross-region association: expose ordered pairs between families in a ring. Learn only slot-to-slot counts.
    # Targets vary across family exemplars; test new partial cues, not new edges.
    src=rng.integers(0,M,320);dest=2*((fam[src]+1)%F)+rng.integers(0,2,len(src))
    testid=np.repeat(np.arange(M),32);m=np.zeros((len(testid),N),bool)
    for mask in m:mask[rng.choice(N,N//4,False)]=True
    cue=p[testid]*m;targetfam=(fam[testid]+1)%F
    for k,b in banks.items():
        tr=np.zeros((len(b.n),len(b.n)));np.add.at(tr,(b.choose(p[src]),b.choose(p[dest])),1)
        # map predicted region to its majority family using labels ONLY for scoring, not training
        full=b.choose(p);mapping=np.array([np.bincount(fam[full==j],minlength=F).argmax() if np.any(full==j) else -1 for j in range(len(b.n))]);route=b.choose(cue)
        pred=tr[route].argmax(axis=1); shuffled=tr.copy();shuffled=shuffled[:,rng.permutation(len(b.n))];randompred=shuffled[route].argmax(axis=1)
        out[k]['association']=float(np.mean(mapping[pred]==targetfam));out[k]['association_shuffled']=float(np.mean(mapping[randompred]==targetfam));out[k]['cross_region_fraction']=float(np.mean(b.choose(p[src])!=b.choose(p[dest])))
    return out

def mean(rows):
    if isinstance(rows[0],dict):return {k:mean([r[k] for r in rows]) for k in rows[0] if k!='routing'}
    return float(np.mean(rows))

def main():
    results={}
    for flips in [4,8,12]:
        rows=[trial(s,flips) for s in list(range(8))+list(range(100,104))]
        results[str(flips)]={'primary':mean(rows[:8]),'replication':mean(rows[8:]),'per_seed':rows}
    results['settings']={'N':N,'families':F,'patterns':M,'cycles':CYCLES,'novelty_threshold':THRESH,'gamma':GAMMA,'seeds':list(range(8))+list(range(100,104)),'training':'clamped real phase vectors, online mean local coactivation; retrieval exact linear steady state, top resonance per region; no full EM or physical learning'}
    (OUT/'circumpunct_fractal_memory_76_results.json').write_text(json.dumps(results,indent=2))
    for flip in ['4','8','12']:
        for split in ['primary','replication']:
            print(flip,split)
            for k,r in results[flip][split].items():print(k, 'purity',round(r['purity'],3),'occupied',round(r['occupied'],2),'clean/noisy',round(r['0.25_0']['accuracy'],3) if '0.25_0' in r else round(r['0.25_0.0']['accuracy'],3),round(r['0.25_0.15']['accuracy'],3),'association',round(r['association'],3),'shuffled',round(r['association_shuffled'],3),'raw',round(r['0.25_0']['raw_accuracy'],3) if '0.25_0' in r else round(r['0.25_0.0']['raw_accuracy'],3))
    r=results['8']['primary'];names=list(r);labels=['Flat','Random 4','Adaptive 4','Oracle 4','Adaptive 8'];x=np.arange(len(names));fig,ax=plt.subplots(1,3,figsize=(13,4.4));
    for i,noise in enumerate([0,.15]):ax[0].bar(x+(i-.5)*.35,[r[k][f'0.25_{noise}']['accuracy'] for k in names],.35,label='Clean' if i==0 else '15% corrupted cue')
    ax[0].axhline(.5,color='gray',ls=':');ax[0].set_title('Hidden-feature reconstruction');ax[0].legend(fontsize=8)
    ax[1].bar(x,[r[k]['purity'] for k in names]);ax[1].set_title('Region family purity')
    for i,key in enumerate(['association','association_shuffled']):ax[2].bar(x+(i-.5)*.35,[r[k][key] for k in names],.35,label=['Learned','Shuffled'][i])
    ax[2].set_title('Next-family association');ax[2].legend(fontsize=8)
    for a in ax:a.set_xticks(x,labels,rotation=30,ha='right');a.set_ylim(0,1);a.set_ylabel('Fraction')
    fig.tight_layout();fig.savefig(OUT/'circumpunct_fractal_memory_76.png',dpi=150)
if __name__=='__main__':main()
