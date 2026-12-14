"""Exact Bayesian comparison of pooling partitions of three ternary operations.
Run: python rtm_unify_differentiate.py
Each law has nine entries, indexed by ordered pairs of ternary inputs.
Outputs are encoded 0,1,2 (equivalent to balanced ternary labels -1,0,1).
"""
from pathlib import Path
import numpy as np
import csv
from scipy.special import logsumexp

PARTITIONS = [(0,0,0),(0,0,1),(0,1,0),(0,1,1),(0,1,2)]
NAMES = ['shared','pair_01','pair_02','pair_12','distinct']
METHODS = ['shared','separate','model_average','map_partition']
SEED=20261211
WORLDS=1000

def infer(counts, noise):
    # counts: worlds x scales x input pairs x observed output
    # Uniform prior over each latent output, independent across entries and blocks.
    n=counts.shape[0]
    logev=np.zeros((n,5)); preds=np.zeros((n,5,3,9,3))
    for pi,p in enumerate(PARTITIONS):
        for b in sorted(set(p)):
            idx=np.flatnonzero(np.array(p)==b)
            c=counts[:,idx].sum(axis=1)
            loglik=c*np.log(1-noise)+(c.sum(axis=-1,keepdims=True)-c)*np.log(noise/2)
            z=logsumexp(loglik,axis=-1,keepdims=True)
            logev[:,pi]+=(z[...,0]-np.log(3)).sum(axis=-1)
            preds[:,pi,idx]=np.exp(loglik-z)[:,None,:,:]
    post=np.exp(logev-logsumexp(logev,axis=1,keepdims=True)) # equal partition priors
    avg=np.einsum('wp,wpsij->wsij',post,preds)
    mp=preds[np.arange(n),post.argmax(axis=1)]
    return [preds[:,0],preds[:,4],avg,mp],post

def make_truth(rng,p,n):
    base=rng.integers(0,3,size=(n,3,9))
    # Make distinct blocks genuinely distinct as functions.
    for i in range(1,max(p)+1):
        bad=np.any(np.all(base[:,i,None,:]==base[:,:i,:],axis=-1),axis=-1)
        while bad.any():
            base[bad,i]=rng.integers(0,3,size=(bad.sum(),9))
            bad=np.any(np.all(base[:,i,None,:]==base[:,:i,:],axis=-1),axis=-1)
    return base[:,p,:]

def add(rng,counts,truth,noise,scale,steps):
    n=len(truth); rows=np.arange(n)
    for _ in range(steps):
        x=rng.integers(0,9,n); y=truth[rows,scale,x].copy()
        corrupt=rng.random(n)<noise
        y=(y+corrupt*rng.integers(1,3,n))%3
        counts[rows,scale,x,y]+=1

def metrics(pred,truth,mask):
    # Expected accuracy for uniform random choice among tied MAP outputs.
    p=np.take_along_axis(pred,truth[...,None],axis=-1)[...,0]
    top=np.isclose(pred,pred.max(axis=-1,keepdims=True),rtol=1e-12,atol=1e-14)
    hit=np.take_along_axis(top,truth[...,None],axis=-1)[...,0]/top.sum(axis=-1)
    return hit[mask].mean(),(-np.log2(np.maximum(p[mask],1e-300))).mean()

def main():
    rng=np.random.default_rng(SEED); out=[]
    for noise in [.10,.25]:
        for pi,p in enumerate(PARTITIONS):
            truth=make_truth(rng,p,WORLDS)
            counts=np.zeros((WORLDS,3,9,3),int)
            for step in [2,4,8,16,32,64]:
                prev=0 if step==2 else step//2
                for s in range(3): add(rng,counts,truth,noise,s,step-prev)
                preds,post=infer(counts,noise)
                for m,pred in zip(METHODS,preds):
                    for subset,mask in [('all',np.ones_like(truth,bool)),('unseen',counts.sum(axis=-1)==0)]:
                        if not mask.any(): continue
                        acc,loss=metrics(pred,truth,mask)
                        out.append(dict(noise=noise,world=NAMES[pi],design='balanced',n_per_scale=step,method=m,subset=subset,accuracy=acc,logloss=loss,n_cells=mask.sum(),correct_partition=(post.argmax(axis=1)==pi).mean(),posterior_true=post[:,pi].mean()))
            # new matched experiment: abundant experience at scales 0 and 1, only two observations at 2
            counts=np.zeros_like(counts)
            for s,nobs in enumerate([32,32,2]): add(rng,counts,truth,noise,s,nobs)
            preds,post=infer(counts,noise)
            for m,pred in zip(METHODS,preds):
                mask=np.zeros_like(truth,bool);mask[:,2]=counts[:,2].sum(axis=-1)==0
                acc,loss=metrics(pred,truth,mask)
                out.append(dict(noise=noise,world=NAMES[pi],design='scarce_scale_2',n_per_scale=2,method=m,subset='unseen_scale_2',accuracy=acc,logloss=loss,n_cells=mask.sum(),correct_partition=(post.argmax(axis=1)==pi).mean(),posterior_true=post[:,pi].mean()))
    path=Path(__file__).with_name('rtm_unify_differentiate_results.csv')
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=out[0]);writer.writeheader();writer.writerows(out)
    print(f'{len(out)} result rows; {WORLDS*len(PARTITIONS)*2} worlds; seed {SEED}')
if __name__=='__main__':main()
