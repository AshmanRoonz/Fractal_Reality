#!/usr/bin/env python3
"""Prime-language transformer experiment. No claims about proving RH.

Run: python prime_language.py --steps 650
Requires: numpy, torch, matplotlib.
A causal transformer predicts the next prime-gap class from the sequence of previous
prime gaps, current residue mod 30, and prime size. Evaluation is strictly on
later primes than training, with several frequency/Markov baselines.
"""
import argparse, json, math, random, time, collections
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

def primes_upto(limit):
    sieve=np.ones(limit+1,dtype=bool)
    sieve[:2]=False
    for p in range(2,int(limit**.5)+1):
        if sieve[p]: sieve[p*p::p]=False
    return np.flatnonzero(sieve).astype(np.int64)

class Block(nn.Module):
    def __init__(self,d=48,heads=3,dropout=.05):
        super().__init__()
        self.ln1=nn.LayerNorm(d)
        self.attn=nn.MultiheadAttention(d,heads,dropout=dropout,batch_first=True)
        self.ln2=nn.LayerNorm(d)
        self.ff=nn.Sequential(nn.Linear(d,3*d),nn.GELU(),nn.Linear(3*d,d),nn.Dropout(dropout))
    def forward(self,x,mask,return_weights=False):
        z=self.ln1(x)
        a,w=self.attn(z,z,z,attn_mask=mask,need_weights=return_weights,average_attn_weights=False)
        x=x+a
        x=x+self.ff(self.ln2(x))
        return x,w

class PrimeTransformer(nn.Module):
    def __init__(self,vocab,context,d=48,heads=3,layers=2):
        super().__init__()
        self.prev_emb=nn.Embedding(vocab,d)
        self.mod_emb=nn.Embedding(30,d)
        self.log_proj=nn.Linear(1,d)
        self.pos_emb=nn.Embedding(context,d)
        self.blocks=nn.ModuleList([Block(d,heads) for _ in range(layers)])
        self.ln=nn.LayerNorm(d)
        self.out=nn.Linear(d,vocab)
    def forward(self,prev,mods,logs,return_weights=False):
        B,L=prev.shape
        x=self.prev_emb(prev)+self.mod_emb(mods)+self.log_proj(logs.unsqueeze(-1))
        x=x+self.pos_emb(torch.arange(L,device=prev.device))[None,:,:]
        mask=torch.triu(torch.ones(L,L,device=prev.device,dtype=torch.bool),diagonal=1)
        weights=[]
        for block in self.blocks:
            x,w=block(x,mask,return_weights)
            if return_weights: weights.append(w)
        return self.out(self.ln(x)),weights

def class_encode(gaps,max_gap):
    # All primes p>=5 have even next gaps. Class max_gap/2 means gap>max_gap.
    return np.where(gaps<=max_gap, gaps//2-1,max_gap//2).astype(np.int64)

def class_label(i,max_gap):
    return f'>{max_gap}' if i==max_gap//2 else str(2*(i+1))

def make_baseline(y,keys_train,keys_val,keys_test,nclasses,alphas):
    counts_global=np.bincount(y[:len(keys_train)],minlength=nclasses).astype(float)
    p_global=(counts_global+.25)/(counts_global.sum()+.25*nclasses)
    def build(keys):
        counts={}
        for i,key in enumerate(keys):
            if key not in counts:counts[key]=np.zeros(nclasses)
            counts[key][y[i]]+=1
        return counts
    counts=build(keys_train)
    def predict(keys,alpha):
        out=np.empty((len(keys),nclasses),dtype=np.float64)
        for i,key in enumerate(keys):
            c=counts.get(key)
            if c is None:out[i]=p_global
            else:out[i]=(c+alpha*p_global)/(c.sum()+alpha)
        return out
    best_a=None; best_ce=float('inf')
    for a in alphas:
        p=predict(keys_val,a)
        target=y[len(keys_train):len(keys_train)+len(keys_val)]
        ce=-np.log(p[np.arange(len(p)),target]).mean()
        if ce<best_ce:best_ce=ce;best_a=a
    return p_global,predict(keys_test,best_a),float(best_a),float(best_ce)

def metrics(p,y):
    ix=np.arange(len(y))
    return {'n':len(y),'nll_nats':round(float(-np.log(np.maximum(1e-12,p[ix,y])).mean()),5),
            'accuracy':round(float((np.argmax(p,axis=1)==y).mean()),5),
            'perplexity':round(float(np.exp(-np.log(np.maximum(1e-12,p[ix,y])).mean())),5)}

def evaluate(net,prev,mods,logs,y,indices,context,device='cpu'):
    net.eval()
    outputs=[]
    with torch.no_grad():
        # Every query is evaluated with up to context earlier tokens.
        # Overlapping blocks, evaluating the last 24 tokens of each block.
        effective=context-8
        for j in range(0,len(indices),effective):
            chunk=indices[j:j+effective]
            start=max(0,int(chunk[0])-(context-effective))
            end=int(chunk[-1])+1
            ids=np.arange(start,end)
            o,_=net(torch.as_tensor(prev[ids][None,:],device=device),
                    torch.as_tensor(mods[ids][None,:],device=device),
                    torch.as_tensor(logs[ids][None,:],device=device,dtype=torch.float32))
            outputs.append(F.softmax(o[0,-len(chunk):],dim=-1).cpu().numpy())
    return np.concatenate(outputs,axis=0)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--steps',type=int,default=650)
    ap.add_argument('--limit',type=int,default=1200000)
    ap.add_argument('--context',type=int,default=32)
    ap.add_argument('--batch',type=int,default=64)
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--eval-only',action='store_true',help='Evaluate existing prime_transformer.pt without training')
    ap.add_argument('--output',default=str(Path(__file__).resolve().parent))
    args=ap.parse_args()
    t0=time.time()
    out=Path(args.output);out.mkdir(exist_ok=True,parents=True)
    random.seed(args.seed);np.random.seed(args.seed);torch.manual_seed(args.seed)
    torch.set_num_threads(min(4,torch.get_num_threads()))
    max_gap=70;nclasses=max_gap//2+1
    primes=primes_upto(args.limit)
    # p_i from primes[2] onward, skipping p=2,3; target p_{i+1}-p_i.
    nums=primes[2:-1]
    prev_gap=np.diff(primes)[1:-1]
    next_gap=np.diff(primes)[2:]
    assert len(nums)==len(prev_gap)==len(next_gap)
    prev=class_encode(prev_gap,max_gap)
    y=class_encode(next_gap,max_gap)
    mods=(nums%30).astype(np.int64)
    logs=(np.log(nums)/math.log(args.limit)).astype(np.float32)
    N=len(y)
    ntrain=int(N*.65);nval=int(N*.17)
    tr=np.arange(0,ntrain); va=np.arange(ntrain,ntrain+nval);te=np.arange(ntrain+nval,N)
    print(f'{len(primes):,} primes up to {args.limit:,}; {N:,} examples',flush=True)
    print(f'Train p {nums[tr[0]]:,} to {nums[tr[-1]]:,}, val {nums[va[0]]:,} to {nums[va[-1]]:,}, test {nums[te[0]]:,} to {nums[te[-1]]:,}',flush=True)
    print(f'{nclasses} gap classes. Gap cap >{max_gap}.',flush=True)
    # Smoother baseline models. Predictions use current residue and previous gap only.
    # Trained on same initial chronological portion, smoothing selected on validation.
    ytest=y[te]
    prior=np.bincount(y[tr],minlength=nclasses)+.25
    prior=prior/prior.sum()
    results={'global_prior':metrics(np.broadcast_to(prior,(len(te),nclasses)),ytest)}
    a_grid=[.1,1.,5.,20.,100.,500.]
    def base(name,key):
        train_keys=[key(i) for i in tr]
        val_keys=[key(i) for i in va]
        test_keys=[key(i) for i in te]
        _,pred,a,val_ce=make_baseline(y,train_keys,val_keys,test_keys,nclasses,a_grid)
        results[name]=metrics(pred,ytest)
        results[name]['smoothing_alpha']=a
        results[name]['val_nll_nats']=round(val_ce,5)
        print(f'{name}: test nll {results[name]["nll_nats"]:.4f}, accuracy {results[name]["accuracy"]:.3f}, alpha {a}',flush=True)
        return pred
    base('residue_mod30',lambda i: int(mods[i]))
    base('residue_and_prev_gap',lambda i:(int(mods[i]),int(prev[i])))
    base('last_two_gaps',lambda i:(int(mods[i]),int(prev[i]),int(prev[i-1]) if i>0 else -1))
    # One small causal transformer; validation used for checkpoint selection.
    net=PrimeTransformer(nclasses,args.context)
    optimizer=torch.optim.AdamW(net.parameters(),lr=.0015,weight_decay=.01)
    prev_t=torch.from_numpy(prev)
    mods_t=torch.from_numpy(mods)
    logs_t=torch.from_numpy(logs)
    y_t=torch.from_numpy(y)
    track=[];best_val=float('inf');best_step=0
    for step in range(1, (1 if args.eval_only else args.steps+1)):
        net.train()
        # Each batch samples a contiguous language segment with labels only for
        # final 24 tokens to ensure sufficient context.
        starts=torch.randint(0,ntrain-args.context,(args.batch,))
        ids=starts[:,None]+torch.arange(args.context)[None,:]
        logits,_=net(prev_t[ids],mods_t[ids],logs_t[ids])
        logits=logits[:,8:,:].reshape(-1,nclasses)
        labels=y_t[ids[:,8:]].reshape(-1)
        loss=F.cross_entropy(logits,labels)
        optimizer.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1.)
        optimizer.step()
        if step%50==0 or step==1 or step==args.steps:
            n_eval=min(1800,len(va))
            p_val=evaluate(net,prev,mods,logs,y,va[:n_eval],args.context)
            vm=metrics(p_val,y[va[:n_eval]])
            track.append({'step':step,'training_loss':round(float(loss.item()),5),'val_nll_nats':vm['nll_nats'],'val_accuracy':vm['accuracy']})
            print(f'Step {step:4d}/{args.steps}, train NLL {float(loss.item()):.3f}, val NLL {vm["nll_nats"]:.3f}, val acc {vm["accuracy"]:.3f}, elapsed {time.time()-t0:.0f}s',flush=True)
            if vm['nll_nats']<best_val:
                best_val=vm['nll_nats'];best_step=step
                torch.save(net.state_dict(),out/'prime_transformer.pt')
    net.load_state_dict(torch.load(out/'prime_transformer.pt',weights_only=True))
    ptest=evaluate(net,prev,mods,logs,y,te,args.context)
    results['transformer']=metrics(ptest,ytest)
    results['transformer']['best_step']=best_step
    results['transformer']['parameters']=sum(p.numel() for p in net.parameters())
    print('TEST RESULTS',json.dumps(results,indent=2),flush=True)
    # Identify simple token relation and attention weights. For each test query,
    # mean across heads and blocks of attention paid from final position to lags.
    all_att=[]
    net.eval()
    for idx in np.linspace(te[0]+args.context,te[-1],128,dtype=int):
        ids=np.arange(idx-args.context+1,idx+1)
        with torch.no_grad():
            _,ws=net(prev_t[ids][None,:],mods_t[ids][None,:],logs_t[ids][None,:],True)
        w=np.stack([a[0,:,-1,:].mean(dim=0).cpu().numpy() for a in ws]).mean(axis=0)
        all_att.append(w[::-1])
    mean_att=np.mean(np.stack(all_att),axis=0)
    # Recent gaps (lag 0 is current token's previous gap) get special attention.
    top_lags=np.argsort(-mean_att)[:8].tolist()
    # Elementary von Mangoldt-based Chebyshev error at prime cutoffs:
    # psi(x) = sum_{p^k <= x} log p. This is illustrative only, not RH test.
    max_x=int(nums[te[-1]])
    psi_increments=np.zeros(max_x+1,dtype=np.float64)
    for p in primes[primes<=max_x]:
        power=int(p)
        while power<=max_x:
            psi_increments[power]+=math.log(int(p))
            if power>max_x//int(p):break
            power*=int(p)
    psi=np.cumsum(psi_increments)
    x_grid=np.geomspace(100,max_x,120).astype(int)
    psi_data=[{'x':int(x),'psi_minus_x':round(float(psi[x]-x),4),'relative':round(float((psi[x]-x)/math.sqrt(x)),4)} for x in x_grid]
    # Random prediction examples from held out test, with attention concentration.
    preview=[]
    for j in np.linspace(100,len(te)-1,12,dtype=int):
        i=int(te[j]); probs=ptest[j]; top=np.argsort(-probs)[:3]
        preview.append({'prime':int(nums[i]),'previous_gap':int(prev_gap[i]),'true_next_gap':int(next_gap[i]),
                        'predicted_next_gaps':[{'gap':class_label(int(t),max_gap),'prob':round(float(probs[t]),3)} for t in top]})
    detail={'data':{'max_n':int(args.limit),'primes':len(primes),'examples':N,'gap_classes':nclasses,
                   'train_primes':[int(nums[tr[0]]),int(nums[tr[-1]])],
                   'validation_primes':[int(nums[va[0]]),int(nums[va[-1]])],
                   'test_primes':[int(nums[te[0]]),int(nums[te[-1]])]},
             'metrics':results,'training_history':track,
             'attention_by_lag':mean_att.tolist(),
             'top_attention_lags':[{'lag':int(k),'mean_weight':round(float(mean_att[k]),5)} for k in top_lags],
             'sample_predictions':preview,'chebyshev_error_sample':psi_data,
             'elapsed_seconds':round(time.time()-t0,1)}
    (out/'results.json').write_text(json.dumps(detail,indent=2))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(1,2,figsize=(12,4))
    names=['global_prior','residue_mod30','residue_and_prev_gap','last_two_gaps','transformer']
    values=[results[n]['nll_nats'] for n in names]
    names_display=['Global','Residue','Residue + last gap','Residue + 2 gaps','Transformer']
    axs[0].barh(names_display[::-1],values[::-1]);axs[0].set_xlabel('Held-out cross-entropy (nats; lower better)');axs[0].set_title('Next prime-gap prediction')
    axs[1].bar(range(len(mean_att)),mean_att)
    axs[1].axhline(1/args.context,linestyle='--',color='gray',label='Uniform attention')
    axs[1].set_xlabel('Lag (0 = immediately previous gap)');axs[1].set_ylabel('Average last-token attention weight')
    axs[1].set_title('Learned softmax weights');axs[1].legend()
    fig.tight_layout();fig.savefig(out/'model_results.png',dpi=150);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,3.8))
    ax.plot([p['x'] for p in psi_data],[p['relative'] for p in psi_data]);ax.axhline(0,color='gray',linewidth=1)
    ax.set_xscale('log');ax.set_xlabel('x (logarithmic scale)');ax.set_ylabel(r'$(\psi(x)-x)/\sqrt{x}$')
    ax.set_title('Illustrative weighted prime-power sum (not a proof)')
    fig.tight_layout();fig.savefig(out/'weighted_prime_sum.png',dpi=150);plt.close(fig)
    return detail
if __name__=='__main__': main()
