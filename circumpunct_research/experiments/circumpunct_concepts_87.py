"""Experiment 87: action-grounded discrete codes and held-out composition.
No hidden factor labels enter model training. Synthetic factor states are used only
by the environment and evaluator. Three individually addressable probes are given.
"""
import json, itertools
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).resolve().parent
STATES=np.array(list(itertools.product([-1,1],repeat=3)))
TRAIN=STATES[1:-1]; HELD=STATES[[0,7]]

def sense(rng,z,keys,perm,entangled=False,visible=.25):
    f=z if not entangled else z[:,[0,1,2]]*z[:,[1,2,0]]
    x=np.concatenate([(f[:,i,None]*keys[i]) for i in range(3)]+[rng.choice([-1,1],(len(z),16))],axis=1)[:,perm]
    x=x*(1-2*(rng.random(x.shape)<.10))
    if visible<1:
        mask=np.zeros_like(x,bool)
        for row in mask:row[rng.choice(64,round(64*visible),replace=False)]=True
        x=x*mask
    return x.astype(float)

def probe(rng,z,mode='original'):
    out=z.copy()
    if mode=='reversed':out[:,1]*=-1
    if mode=='conditional':out[:,1]*=np.where(z[:,0]>0,-1,1)
    return out+rng.normal(0,.18,out.shape)

def discover(y):
    # Data-driven 1D gap detection; known scale gap threshold, no semantic labels.
    centers=[]
    for col in y.T:
        s=np.sort(col); gaps=np.diff(s); splits=np.where(gaps>.55)[0]+1
        groups=np.split(s,splits)
        centers.append(np.array([g.mean() for g in groups]))
    if any(len(c)!=2 for c in centers):raise RuntimeError('unexpected cluster count')
    return np.array(centers)

def encode(y,centers):return np.where(abs(y-centers[:,0])<abs(y-centers[:,1]),-1,1)
def fit(x,y,ridge=6):
    x=np.c_[np.ones(len(x)),x];return np.linalg.solve(x.T@x+ridge*np.eye(x.shape[1]),x.T@y)
def pred(x,w):return np.c_[np.ones(len(x)),x]@w
def sign(x):return np.where(x>=0,1,-1)
def score(y,t):return {'whole':float(np.mean(np.all(y==t,axis=1))), 'factor':float(np.mean(y==t))}
def trial(seed,entangled):
    r=np.random.default_rng(seed); keys=r.choice([-1,1],(3,16));perm=r.permutation(64)
    train=np.repeat(TRAIN,96,axis=0);r.shuffle(train)
    x=sense(r,train,keys,perm,entangled);out=probe(r,train);centers=discover(out);labels=encode(out,centers)
    # Discrete symbol per independently probed effect. Continuous regression control
    # predicts effects directly, without explicit discrete codes.
    w=fit(x,labels); wc=fit(x,out)
    classes=np.unique(labels,axis=0); flat=fit(x,np.all(labels[:,None,:]==classes[None,:,:],axis=-1).astype(float))
    # Local correlation readout: sensory-to-symbol couplings are averages of coactivity.
    J=x.T@labels/len(x)
    results={'centers':centers.tolist(),'n_codes':len(classes)}
    for name,states in [('seen',TRAIN),('unseen',HELD)]:
        z=np.repeat(states,240,axis=0);r.shuffle(z);q=sense(r,z,keys,perm,entangled)
        p=sign(pred(q,w));t=encode(probe(r,z),centers)
        results[name]={'compositional':score(p,t),'continuous':score(encode(pred(q,wc),centers),t),'flat':score(classes[pred(q,flat).argmax(1)],t),'local_correlation':score(sign(q@J),t)}
    # Learn a revised symbol mapping from 8 new probe observations. No known changed channel.
    # Evaluate on entirely new cues, including both held-out combinations.
    for mode in ['reversed','conditional']:
        cal=np.repeat(TRAIN,2,axis=0);r.shuffle(cal);cal=cal[:8];qx=sense(r,cal,keys,perm,entangled,visible=1)
        old=sign(pred(qx,w));new=encode(probe(r,cal,mode),centers)
        flip=np.where(np.sum(old!=new,axis=0)>=6,-1,1)
        z=np.repeat(STATES,240,axis=0);r.shuffle(z);q=sense(r,z,keys,perm,entangled);old=sign(pred(q,w));t=encode(probe(r,z,mode),centers)
        # Compare new-only refit using same eight calibrated observations.
        newonly=sign(pred(q,fit(qx,new)))
        results[mode]={'frozen':score(old,t),'remap':score(old*flip,t),'new_only':score(newonly,t),'flips':flip.tolist(),'unchanged_channel_preservation':float(np.mean((old*flip)[:,[0,2]]==old[:,[0,2]]))}
    return results

def avg(rs):
    out={}
    for k,v in rs[0].items():
        if isinstance(v,dict):out[k]=avg([x[k] for x in rs])
        elif isinstance(v,(float,int)):out[k]=float(np.mean([x[k] for x in rs]))
    return out

def main():
    data={}
    for name,ent in [('factorized',False),('entangled',True)]:
        rows=[trial(s,ent) for s in list(range(24))+list(range(100,112))]
        data[name]={'primary':avg(rows[:24]),'replication':avg(rows[24:]),'trials':rows}
    (OUT/'circumpunct_concepts_87_results.json').write_text(json.dumps(data,indent=2))
    p=data['factorized']['primary'];e=data['entangled']['primary']
    print(json.dumps({k:{'primary':v['primary'],'replication':v['replication']} for k,v in data.items()},indent=2))
    fig,axs=plt.subplots(1,3,figsize=(13,4.6),layout='constrained');m=['compositional','continuous','flat','local_correlation'];names=['Symbol codes','Continuous','Flat labels','Local correlation'];xx=np.arange(4)
    axs[0].bar(xx-.18,[100*p['seen'][k]['whole'] for k in m],.36,label='Seen combinations');axs[0].bar(xx+.18,[100*p['unseen'][k]['whole'] for k in m],.36,label='Unseen combinations');axs[0].set_xticks(xx,names,rotation=25,ha='right');axs[0].set_title('Compositional generalization');axs[0].legend(fontsize=8)
    axs[1].bar([0,1],[100*p['unseen']['compositional']['whole'],100*e['unseen']['compositional']['whole']]);axs[1].set_xticks([0,1],['Factorized','Ambiguous pairwise']);axs[1].set_title('Observability control')
    m=['frozen','remap','new_only'];xx=np.arange(3);axs[2].bar(xx-.18,[100*p['reversed'][k]['whole'] for k in m],.36,label='Global reversal');axs[2].bar(xx+.18,[100*p['conditional'][k]['whole'] for k in m],.36,label='Conditional reversal');axs[2].set_xticks(xx,['Frozen','Symbol remap','Refit on 8'],rotation=20,ha='right');axs[2].legend(fontsize=8);axs[2].set_title('Correction from 8 observations')
    for ax in axs:ax.set_ylim(0,105);ax.set_ylabel('Exact code accuracy (%)');ax.grid(axis='y',alpha=.2)
    fig.suptitle('Experiment 87: Grounded concepts and composition | 24 primary seeds');fig.savefig(OUT/'circumpunct_concepts_87.png',dpi=160);plt.close(fig)
if __name__=='__main__':main()
