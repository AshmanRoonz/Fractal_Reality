"""RTM experiment: active causal identification over GF(3).
Run: python rtm_experimental_imagination.py
Only NumPy required. Writes CSV alongside this script.
All hypotheses and interventions are supplied, not invented by the agents.
"""
import numpy as np
import csv
from itertools import product
from pathlib import Path
H = np.array(list(product(range(3), repeat=3))) # a,b,d
U = np.array(list(product(range(3), repeat=2))) # u,v; 2 represents -1
Y = (H[:,0,None]*U[:,0]+H[:,1,None]*U[:,1]+H[:,2,None]*U[:,0]*U[:,1]) % 3
K = np.eye(3)[Y] # hypotheses x actions x outcomes
N=6000
T=12
CHECK=[1,2,3,6,12]
POLICIES=['passive','single-factor','random joint','fixed spanning','information gain']
SEED=20261211

def run(noise, policy, seed):
    rng=np.random.default_rng(seed)
    true=np.tile(np.arange(27), N//27+1)[:N]; rng.shuffle(true)
    # matched latent truths and disturbances across policies for each noise
    flip=rng.random((T,N))<noise
    offset=rng.integers(1,3,(T,N))
    tie=rng.random((T,N,9))
    post=np.full((N,27),1/27)
    L=K*(1-noise)+(1-K)*(noise/2)
    rows=[]
    single=np.flatnonzero((U[:,0]==0)|(U[:,1]==0))
    single=single[single!=0]
    fixed=[3,1,4] # (1,0),(0,1),(1,1)
    for t in range(T):
        if policy=='passive': act=np.zeros(N,dtype=int)
        elif policy=='single-factor': act=np.full(N,single[t%len(single)])
        elif policy=='random joint': act=np.argmax(tie[t,:,1:],axis=1)+1
        elif policy=='fixed spanning': act=np.full(N,fixed[t%3])
        elif policy=='information gain':
            pred=(post @ L.reshape(27,27)).reshape(N,9,3)
            ent=-np.sum(pred*np.log2(np.maximum(pred,1e-300)),axis=2)
            act=np.argmax(ent+1e-12*tie[t],axis=1)
        obs=(Y[true,act]+flip[t]*offset[t])%3
        post*=L[:,act,obs].T
        post/=post.sum(axis=1,keepdims=True)
        if t+1 in CHECK:
            # expected MAP accuracy with uniformly random tie resolution
            best=post.max(axis=1); istie=np.isclose(post,best[:,None],rtol=1e-10,atol=1e-14)
            acc=np.mean(istie[np.arange(N),true]/istie.sum(axis=1))
            marg=post.reshape(N,3,3,3).sum(axis=(1,2)); bestd=marg.max(axis=1); td=np.isclose(marg,bestd[:,None],rtol=1e-10,atol=1e-14)
            dacc=np.mean(td[np.arange(N),H[true,2]]/td.sum(axis=1))
            entropy=np.mean(-np.sum(post*np.log2(np.maximum(post,1e-300)),axis=1))
            rows.append(dict(noise=noise,policy=policy,experiments=t+1,model_accuracy=acc,interaction_accuracy=dacc,entropy_bits=entropy))
    return rows

def main():
    rows=[]
    for j,p in enumerate([0.,.1,.25]):
        for policy in POLICIES: rows+=run(p,policy,SEED+j)
    path=Path(__file__).with_name('rtm_experimental_imagination_results.csv')
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    for r in rows:
        if r['experiments'] in (3,6,12): print(r['noise'],r['policy'],r['experiments'],*[round(r[k],4) for k in ('model_accuracy','interaction_accuracy','entropy_bits')])
    print('Exact check: distinct passive/single/joint signatures',*[len(np.unique(Y[:,idx],axis=0)) for idx in ([0],[0,1,2,3,6],list(range(9)))])
    print('Exact check: fixed three interventions distinguish',len(np.unique(Y[:,[3,1,4]],axis=0)),'models')
if __name__=='__main__': main()
