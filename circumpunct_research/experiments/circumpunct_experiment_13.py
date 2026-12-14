"""Circumpunct Experiment 13: spectral timescale separation across network families.
Reproducible standard linear diffusion model; no new physics is assumed.
"""
import os, csv, json, zipfile
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.linalg import eigh
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score

OUT='/mnt/data'
N=64
rng=np.random.default_rng(1313)

def empty(): return np.zeros((N,N),dtype=float)
def symmetric_set(A,i,j,w): A[i,j]=A[j,i]=w

def graph_family(name, seed=0):
    A=empty()
    if name=='Disconnected blocks':
        for i in range(N):
            for j in range(i+1,N):
                if i//16==j//16: symmetric_set(A,i,j,1.)
    elif name=='Ring':
        for i in range(N): symmetric_set(A,i,(i+1)%N,1.)
    elif name=='Complete graph':
        A[:,:]=1;np.fill_diagonal(A,0)
    elif name=='Single-scale blocks':
        for i in range(N):
            for j in range(i+1,N):
                symmetric_set(A,i,j,1. if i//16==j//16 else 0.003)
    elif name=='Nested hierarchy':
        for i in range(N):
            for j in range(i+1,N):
                w=1. if i//4==j//4 else (0.015 if i//16==j//16 else 0.00003)
                symmetric_set(A,i,j,w)
    elif name=='Random graph':
        r=np.random.default_rng(seed)
        for i in range(N):
            for j in range(i+1,N):
                if r.random()<0.16:symmetric_set(A,i,j,1.)
        # deterministic connectivity repair (only when needed)
        # but with p=0.16 connected almost surely
        for i in range(N):
            if np.sum(A[i])==0:symmetric_set(A,i,(i+1)%N,1.)
    else:raise ValueError(name)
    return A

def lap_spectrum(A):
    d=A.sum(axis=1)
    s=np.zeros_like(d);mask=d>0;s[mask]=1/np.sqrt(d[mask])
    L=np.eye(len(A))-(s[:,None]*A)*s[None,:]
    vals,vecs=eigh(L,check_finite=False)
    vals[np.abs(vals)<1e-12]=0.
    return vals,vecs

def H_of_r(r):
    if not np.isfinite(r):return np.nan
    if r<=0:return 0.
    return float((r/(1+r))*np.exp(-np.log1p(r)/r))

def scores(vals):
    if vals[1]<1e-11:return []
    res=[]
    for k in range(2,33):
        slow=vals[k-1];fast=vals[k]
        r=fast/slow
        t=np.log1p(r)/fast
        res.append((k,float(slow),float(fast),float(r),H_of_r(r),float(t)))
    return res

families=['Disconnected blocks','Ring','Complete graph','Random graph','Single-scale blocks','Nested hierarchy']
rows=[]; spec={}; mains={}
for case in families:
    A=graph_family(case,1313)
    vals,vecs=lap_spectrum(A)
    spec[case]=vals
    sc=scores(vals)
    if sc:
        top=sorted(sc,key=lambda z:(-z[4],z[0]))[:5]
        for rank,z in enumerate(top):
            rows.append(dict(case=case,kind='base',rank=rank+1,k=z[0],lambda_slow=z[1],lambda_fast=z[2],ratio=z[3],H=z[4],t_star=z[5]))
        mains[case]=top
    else:
        rows.append(dict(case=case,kind='base',rank=0,k='',lambda_slow='',lambda_fast='',ratio='',H='',t_star=''))
        mains[case]=[]

# Robustness test: perturb each existing edge with multiplicative Gaussian noise.
seeds=range(40)
rob=[]
for case in families:
    if case=='Disconnected blocks':continue
    A=graph_family(case,1313)
    iu=np.triu_indices(N,1); w=A[iu]; mask=w>0
    for seed in seeds:
        r=np.random.default_rng(10000+seed)
        neww=w.copy();neww[mask]*=np.exp(0.05*r.standard_normal(np.sum(mask)))
        B=np.zeros_like(A);B[iu]=neww;B+=B.T
        lam,_=lap_spectrum(B)
        sc=scores(lam)
        peaks=sorted(sc,key=lambda z:-z[4])[:2]
        byk={z[0]:z for z in sc}
        rob.append(dict(case=case,trial=seed,top_k=peaks[0][0],top_H=peaks[0][4],score_k4=byk[4][4],score_k16=byk[16][4],multi_strong=sum(z[4]>0.7 for z in sc)))

# Negative control: shuffle the very same hierarchy edge weights among all unordered pairs.
# This holds the number and magnitude of connections fixed but destroys their arrangement.
shuffle_rows=[]
W=graph_family('Nested hierarchy')
iu=np.triu_indices(N,1)
original_weights=W[iu]
for seed in range(40):
    r=np.random.default_rng(90000+seed)
    shuffled=r.permutation(original_weights)
    Q=np.zeros_like(W);Q[iu]=shuffled;Q+=Q.T
    vv,_=lap_spectrum(Q)
    ss=scores(vv)
    shuffle_rows.append(dict(trial=seed,max_H=max(z[4] for z in ss),k_at_max=max(ss,key=lambda z:z[4])[0],H4=next(z[4] for z in ss if z[0]==4),H16=next(z[4] for z in ss if z[0]==16)))
with open(os.path.join(OUT,'circumpunct_experiment_13_shuffled_controls.csv'),'w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(shuffle_rows[0]));writer.writeheader();writer.writerows(shuffle_rows)

# Evaluate embedded partition recovery at k=4 and 16, no input labels used to fit.
A=graph_family('Nested hierarchy')
lam,V=lap_spectrum(A)
partitions={}
for k in [4,16]:
    embed=V[:,:k]
    norm=np.linalg.norm(embed,axis=1,keepdims=True)
    x=embed/np.maximum(norm,1e-12)
    labels=KMeans(n_clusters=k,random_state=5,n_init=30).fit_predict(x)
    truth=np.arange(N)//(16 if k==4 else 4)
    partitions[k]=dict(k=k,ARI=float(adjusted_rand_score(truth,labels)),counts=np.bincount(labels).tolist())

with open(os.path.join(OUT,'circumpunct_experiment_13_spectral_scores.csv'),'w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=['case','kind','rank','k','lambda_slow','lambda_fast','ratio','H','t_star']);writer.writeheader();writer.writerows(rows)
with open(os.path.join(OUT,'circumpunct_experiment_13_robustness.csv'),'w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(rob[0]));writer.writeheader();writer.writerows(rob)
with open(os.path.join(OUT,'circumpunct_experiment_13_partition_recovery.json'),'w') as f:json.dump(partitions,f,indent=2)

fig,axs=plt.subplots(1,2,figsize=(12,4.5))
for case in ['Ring','Complete graph','Random graph','Single-scale blocks','Nested hierarchy']:
    vals=spec[case]
    axs[0].plot(np.arange(1,34),np.maximum(vals[:33],1e-6),label=case,linewidth=1.6)
    data=scores(vals)
    axs[1].plot([v[0] for v in data],[v[4] for v in data],label=case,linewidth=1.6)
axs[0].set_yscale('log');axs[0].set_xlabel('Mode index');axs[0].set_ylabel('Normalized Laplacian eigenvalue (log)')
axs[1].set_xlabel('Partition size k');axs[1].set_ylabel('Best simultaneous coherence + distinction H(k)')
axs[1].axhline(.7,color='gray',linestyle='--',linewidth=1,label='Operational threshold 0.70')
axs[0].grid(alpha=.2);axs[1].grid(alpha=.2);axs[1].set_ylim(.18,1.02)
axs[0].legend(fontsize=8,loc='lower right');axs[1].legend(fontsize=8,loc='upper right')
fig.suptitle('Experiment 13: multiple organizational timescales from a graph')
fig.tight_layout();fig.savefig(os.path.join(OUT,'circumpunct_experiment_13_spectrum.png'),dpi=170);plt.close(fig)

fig,ax=plt.subplots(figsize=(9,4.7))
subset=['Ring','Complete graph','Random graph','Single-scale blocks','Nested hierarchy']
for i,case in enumerate(subset):
    hs=[v['top_H'] for v in rob if v['case']==case]
    ax.boxplot(hs,positions=[i],widths=.48,patch_artist=True,boxprops={'facecolor':'#a8c5d8'},medianprops={'color':'#273642'})
ax.set_xticks(range(len(subset)),['Ring','Complete','Random','One scale','Nested'],rotation=0)
ax.set_ylabel('Maximum H(k) under 5% edge-strength perturbation')
ax.axhline(.7,color='gray',linestyle='--',label='Operational threshold 0.70')
ax.set_ylim(.2,1);ax.grid(axis='y',alpha=.2);ax.legend()
fig.tight_layout();fig.savefig(os.path.join(OUT,'circumpunct_experiment_13_robustness.png'),dpi=170);plt.close(fig)

print('BASE SUMMARY')
for case in families:
 print(case,[(z[0],round(z[3],2),round(z[4],3)) for z in mains[case][:4]])
print('PERTURBATION')
for case in subset:
 x=[z for z in rob if z['case']==case]
 print(case,'top k4',sum(v['top_k']==4 for v in x),'top k16',sum(v['top_k']==16 for v in x),'medianH',np.median([v['top_H'] for v in x]),'k4H',np.median([v['score_k4'] for v in x]),'k16H',np.median([v['score_k16'] for v in x]))
print('PARTITIONS',partitions)
print('SHUFFLED CONTROLS',np.median([r['max_H'] for r in shuffle_rows]),max(r['max_H'] for r in shuffle_rows),'any >= 0.70',sum(r['max_H']>=0.70 for r in shuffle_rows))
