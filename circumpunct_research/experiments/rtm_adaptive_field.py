"""Exploratory RTM adaptive ternary field. Requires numpy and scipy.
Run python rtm_adaptive_field.py. Potts-like states; adaptive bond memory.
Control receives same mean bond strengths at each half-sweep. Paired seeds.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pathlib import Path
import csv
N=18; STEPS=120; SEEDS=range(6); BETAS=(0.55,0.8,1.05)
ALPHA=.08; BASE=.15; GAIN=1.6
OUT=Path(__file__).resolve().parent
parity=np.indices((N,)*3).sum(axis=0)%2
idx=np.arange(N**3).reshape((N,)*3)
neighbors=np.stack([np.roll(idx,-1,axis=a) for a in range(3)])

def measure(q,p,old):
    same=np.stack([q==np.roll(q,-1,axis=a) for a in range(3)])
    src=np.broadcast_to(idx,(3,)+idx.shape)[same]; dst=neighbors[same]
    _,lab=connected_components(coo_matrix((np.ones(len(src)),(src,dst)),shape=(q.size,q.size)).tocsr(),directed=False)
    sizes=np.bincount(lab); largest=lab.reshape(q.shape)==sizes.argmax()
    bfaces=sum(np.count_nonzero(largest!=np.roll(largest,-1,axis=a)) for a in range(3))
    block=q.reshape(6,3,6,3,6,3).sum(axis=(1,3,5))
    block2=block.reshape(2,3,2,3,2,3).sum(axis=(1,3,5))
    remaining=block.copy(); recon=np.zeros_like(block); weight=1
    while np.any(remaining):
        r=(remaining+1)%3-1; recon+=weight*r; remaining=(remaining-r)//3; weight*=3
    assert np.array_equal(recon,block) and block2.sum()==q.sum()
    return dict(agreement=same.mean(),largest=sizes.max()/q.size,n_components=len(sizes),boundary_contrast=p[same].mean()-p[~same].mean() if same.any() and (~same).any() else float('nan'),mean_p=p.mean(),retention=(q==old).mean(),largest_boundary_faces=bfaces,abs_retained_3=np.abs(block).sum()/max(1,np.abs(q).sum()),abs_retained_9=np.abs(block2).sum()/max(1,np.abs(q).sum()))

def run(seed,beta,mode,schedule=None):
    rng=np.random.default_rng(seed); q=rng.integers(-1,2,size=(N,)*3,dtype=np.int8)
    p=np.full((3,)+(N,)*3,1/3.,dtype=np.float32)
    sched=[]; history=[]; old=q.copy()
    for t in range(STEPS):
        if t==STEPS-20: old=q.copy()
        for k in range(2):
            if mode=='adaptive':
                same=np.stack([q==np.roll(q,-1,axis=a) for a in range(3)])
                p+=ALPHA*(same-p); sched.append(float(p.mean()))
            else: p.fill(schedule[2*t+k])
            w=BASE+GAIN*p; scores=np.zeros((3,)+(N,)*3,dtype=np.float32)
            for a in range(3):
                for neighbor,ww in [(np.roll(q,-1,axis=a),w[a]),(np.roll(q,1,axis=a),np.roll(w[a],1,axis=a))]:
                    scores+=(neighbor[None]==np.arange(-1,2)[:,None,None,None])*ww
            scores*=beta; scores-=scores.max(axis=0); probs=np.exp(scores); probs/=probs.sum(axis=0)
            u=rng.random(q.shape); draw=(u>probs[0]).astype(np.int8)+(u>probs[0]+probs[1]).astype(np.int8)-1
            q[parity==k]=draw[parity==k]
        if t in (0,19,49,99,119): history.append((t+1,measure(q,p,old)))
    return q,p,sched,history

def main():
    rows=[]; samples={}
    for beta in BETAS:
        for seed in SEEDS:
            qa,pa,sched,ha=run(seed,beta,'adaptive'); qu,pu,_,hu=run(seed,beta,'uniform',sched)
            for mode,h in [('adaptive',ha),('uniform',hu)]:
                for step,metrics in h: rows.append(dict(beta=beta,seed=seed,mode=mode,step=step,**metrics))
            if seed==0: samples[beta]=(qa,qu)
        print('done beta',beta,flush=True)
    with (OUT/'rtm_adaptive_field_results.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    for beta in BETAS:
        for mode in ['adaptive','uniform']:
            rr=[r for r in rows if r['beta']==beta and r['mode']==mode and r['step']==STEPS]
            print(beta,mode,' '.join(f'{k}={np.nanmean([r[k] for r in rr]):.3f}' for k in ['agreement','largest','n_components','boundary_contrast','mean_p','retention','abs_retained_3','abs_retained_9']))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(3,2,figsize=(7,9),layout='constrained')
    for i,beta in enumerate(BETAS):
        for j,(q,mode) in enumerate(zip(samples[beta],['Adaptive','Uniform'])):
            ax[i,j].imshow(q[:,:,N//2],vmin=-1,vmax=1,cmap='coolwarm',interpolation='nearest');ax[i,j].set_title(f'{mode}, beta={beta}');ax[i,j].set_xticks([]);ax[i,j].set_yticks([])
    fig.suptitle('Ternary field, central slice, seed 0, sweep 120\nBlue = −1; white = 0; red = +1')
    fig.savefig(OUT/'rtm_adaptive_field_slices.png',dpi=150)

if __name__=='__main__': main()
