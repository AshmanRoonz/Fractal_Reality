import itertools,json,copy
from pathlib import Path
import numpy as np
import torch
from torch import nn
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
torch.set_num_threads(1)
OUT=Path(__file__).resolve().parent
X=torch.tensor(list(itertools.product([0.,1.],repeat=10)))
a=(X[:,:3].sum(1)>=2).float(); b=(X[:,3]!=X[:,4]).float(); c=(a!=b).float()
rare=X[:,5:9].sum(1)==4; bad=torch.where(rare,1-a,a); Y=torch.stack([a,b,c],1).numpy()
def new(): return nn.Sequential(nn.Linear(10,32),nn.Tanh(),nn.Linear(32,32),nn.Tanh(),nn.Linear(32,1))
def fit(m,idx,y,seed,steps=200):
    gen=torch.Generator().manual_seed(seed); opt=torch.optim.Adam(m.parameters(),lr=.012); idx=torch.as_tensor(idx); y=torch.as_tensor(y)
    for _ in range(steps):
        j=idx[torch.randint(len(idx),(min(128,len(idx)),),generator=gen)]; loss=nn.functional.binary_cross_entropy_with_logits(m(X[j]).flatten(),y[j]); opt.zero_grad();loss.backward();opt.step()
    return m
@torch.no_grad()
def prob(m):return m(X).flatten().sigmoid().numpy()
def acc(p,y,idx):return float(np.mean((p[idx]>=.5)==y[idx]))
def loss(p,y,idx):
    z=np.clip(p[idx],1e-6,1-1e-6); t=y[idx];return float(-np.mean(t*np.log(z)+(1-t)*np.log(1-z)))
def merged(m1,m2,head):
    m=copy.deepcopy(head)
    with torch.no_grad():
        for i in (0,2):
            for key in ('weight','bias'):getattr(m[i],key).copy_((getattr(m1[i],key)+getattr(m2[i],key))/2)
    return m
def trial(seed):
    torch.manual_seed(seed); rng=np.random.default_rng(seed); ix=rng.permutation(len(X)); train=ix[:640]; cal=ix[640:768]; test=ix[768:]; r=rare.numpy(); rt=test[r[test]]
    base=new(); A=fit(copy.deepcopy(base),train,a,seed+1000); B=fit(copy.deepcopy(base),train,b,seed+2000); D=fit(copy.deepcopy(base),train,bad,seed+3000)
    p=[prob(m) for m in (A,B,D)]; pm=[prob(merged(A,B,A)),prob(merged(A,B,B))]
    row={'seed':seed,'donor_test':[acc(p[0],Y[:,0],test),acc(p[1],Y[:,1],test),acc(p[2],Y[:,0],test)],'bad_rare':acc(p[2],Y[:,0],rt),'clean_rare':acc(p[0],Y[:,0],rt),'merge':float(np.mean([acc(pm[j],Y[:,j],test) for j in range(2)])),'fixed_inherit':float(np.mean([acc(p[j],Y[:,j],test) for j in range(2)])),'budgets':{}}
    for n in (16,64,128):
        v=cal[:n]; selected=[min(range(3),key=lambda k:loss(p[k],Y[:,j],v)) for j in range(2)]; pa,pb=[p[k] for k in selected]; aa=pa>=.5; bb=pb>=.5; cand=[aa&bb,aa|bb,aa^bb,~(aa^bb)]; op=max(range(4),key=lambda k:acc(cand[k],Y[:,2],v)); scratch=[prob(fit(new(),v,Y[:,j],seed+10000+100*n+j)) for j in range(3)]
        row['budgets'][str(n)]={'selected':selected,'selected_test':float(np.mean([acc(pa,Y[:,0],test),acc(pb,Y[:,1],test)])),'selected_rare':acc(pa,Y[:,0],rt),'scratch_test':float(np.mean([acc(scratch[j],Y[:,j],test) for j in range(2)])),'composition_test':acc(cand[op],Y[:,2],test),'composition_op':op,'scratch_composition':acc(scratch[2],Y[:,2],test),'rare_seen':int(r[v].sum()),'bad_donor_selected':int(selected[0]==2),'bad_flag':int(np.any((p[2][v]>=.5)!=Y[v,0])),'clean_flag':int(np.any((p[0][v]>=.5)!=Y[v,0]))}
    return row
def summarize(rs):
    d={k:float(np.mean([r[k] for r in rs])) for k in ['merge','fixed_inherit','bad_rare','clean_rare']};d['donor_test']=np.mean([r['donor_test'] for r in rs],axis=0).tolist();d['budgets']={}
    for n in ('16','64','128'):
        rr=[r['budgets'][n] for r in rs]; d['budgets'][n]={k:float(np.mean([r[k] for r in rr])) for k in ('selected_test','selected_rare','scratch_test','composition_test','scratch_composition','rare_seen','bad_donor_selected','bad_flag','clean_flag')};d['budgets'][n]['correct_op']=float(np.mean([r['composition_op']==2 for r in rr]));d['budgets'][n]['selected_correct_donors']=float(np.mean([r['selected']==[0,1] for r in rr]))
    return d
def main():
    rows=[]
    for s in list(range(100,108))+list(range(400,408)):
        rows.append(trial(s))
        if len(rows)%4==0:print('completed',len(rows),flush=True)
    result={'design':{'seeds':16,'donor_training_inputs':640,'recipient_calibration_inputs':128,'held_out_inputs':256,'network':'10-32-32-1 tanh MLP','training_steps':200,'rare_fraction':float(rare.float().mean()),'parameters_per_donor':sum(p.numel() for p in new().parameters())},'combined':summarize(rows),'primary':summarize(rows[:8]),'replication':summarize(rows[8:]),'trials':rows}
    (OUT/'circumpunct_inheritance_67_results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result['combined'],indent=2),flush=True)
    d=result['combined']; ns=['16','64','128']; xx=np.arange(3);fig,axs=plt.subplots(1,3,figsize=(13,4.2))
    for ax,keys,labels,title in [(axs[0],['scratch_test','selected_test'],['Scratch','Selective inheritance'],'Held-out task accuracy'),(axs[1],['scratch_composition','composition_test'],['Scratch','Inherited composition'],'New task: compose A and B'),(axs[2],['bad_flag','clean_flag'],['Corrupted donor flagged','Clean donor flagged'],'Validation detects disagreements')]:
        for j,(k,l) in enumerate(zip(keys,labels)):ax.bar(xx+(.4*j-.2),[100*d['budgets'][n][k] for n in ns],.4,label=l)
        ax.set_title(title);ax.set_xticks(xx,ns);ax.set_xlabel('Recipient labels per task');ax.set_ylim(0,105);ax.legend(fontsize=8)
    axs[0].axhline(100*d['merge'],ls='--',label='Averaged hidden weights');axs[0].legend(fontsize=8);axs[0].set_ylabel('Percent');fig.suptitle('Experiment 67 | Selective neural weight inheritance (16 seeds)');fig.tight_layout();fig.savefig(OUT/'circumpunct_inheritance_67.png',dpi=180);plt.close(fig)
if __name__=='__main__':main()
