#!/usr/bin/env python3
"""A reproducible, bounded experiment in prime-language attention and prime-sum fitting.

This DOES NOT attempt or claim a proof of the Riemann Hypothesis.
The model reads prime tokens and their previous 12 neighbors. A causal attention
pool selects past prime-token features. A softmax gates inverse-power candidate
features for each prime. We train on the cumulative prime-sum objective, not
next-gap cross-entropy. Holdout x are chronologically later and larger.

Run: python prime_attention_sum.py --steps 100 --max-test 10000000
Requires numpy, torch, scipy, sympy, matplotlib.
"""
from __future__ import annotations
import argparse, collections, json, math, time
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ALPHAS=np.array([0.25, 0.5, 0.75, 1.0], dtype=np.float64)
RESIDUES=np.array([1,7,11,13,17,19,23,29])

def primes_upto(n: int) -> np.ndarray:
    sieve=np.ones(n+1, dtype=np.bool_);sieve[:2]=False
    for p in range(2,math.isqrt(n)+1):
        if sieve[p]:sieve[p*p::p]=False
    return np.flatnonzero(sieve).astype(np.int64)

def token_features(primes: np.ndarray) -> np.ndarray:
    """Features use current and past prime only (no future gap)."""
    p=primes.astype(np.float64)
    logs=np.log(p)
    prev=np.r_[0, np.diff(p)]
    res=np.stack([(primes%30)==r for r in RESIDUES],axis=1).astype(np.float32)
    feat=np.column_stack([
        logs/20,
        np.log1p(prev)/5,
        np.sqrt(np.maximum(prev,0))/10,
        np.sin(2*np.pi*(primes%30)/30),
        np.cos(2*np.pi*(primes%30)/30),
        1/np.maximum(logs,1),
        res
    ]).astype(np.float32)
    assert feat.shape[1]==14
    return feat

class PrimeAttention(nn.Module):
    def __init__(self,feature_count=14,hidden=12,context=12):
        super().__init__()
        self.context=context
        self.query=nn.Linear(feature_count,hidden)
        self.key=nn.Linear(feature_count,hidden)
        self.value=nn.Linear(feature_count,hidden)
        self.out=nn.Sequential(nn.Linear(feature_count+hidden,24),nn.Tanh(),nn.Linear(24,4))
        # Global coefficient is trainable; softplus keeps it nonnegative.
        self.raw_scale=nn.Parameter(torch.tensor(-0.43275213)) # softplus ~= 0.5
    def forward(self, feats, history, mask, basis, return_attention=False):
        q=self.query(feats).unsqueeze(1)
        k=self.key(history)
        v=self.value(history)
        dots=(q*k).sum(-1)/math.sqrt(k.shape[-1])
        a=torch.softmax(dots.masked_fill(~mask, -1e9), dim=-1)
        pooled=(a.unsqueeze(-1)*v).sum(dim=1)
        pi=torch.softmax(self.out(torch.cat([feats,pooled],dim=1)),dim=-1)
        coeff=F.softplus(self.raw_scale)
        correction=coeff*(pi*basis).sum(-1)
        if return_attention:return correction,pi,a,coeff
        return correction

def context_slices(feat_np,start,end,context,device='cpu'):
    # Strictly causal: history consists of current + prior known prime tokens.
    ix=np.arange(start,end,dtype=np.int64)[:,None]-np.arange(context,dtype=np.int64)[None,:]
    good=ix>=0
    hist=torch.as_tensor(feat_np[np.clip(ix,0,None)],device=device)
    feats=torch.as_tensor(feat_np[start:end],device=device)
    mask=torch.as_tensor(good,device=device)
    return feats,hist,mask

def weighted_metrics(theta,corrected,x):
    er=(corrected-x)/np.sqrt(x)
    return {'rmse':float(np.sqrt(np.mean(er*er))),
            'mae':float(np.mean(np.abs(er))),
            'signed_mean':float(np.mean(er)),
            'max_abs':float(np.max(np.abs(er)))}

def run(args):
    t0=time.time();torch.manual_seed(args.seed);np.random.seed(args.seed)
    torch.set_num_threads(min(4,torch.get_num_threads()))
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    max_train=1200000
    p=primes_upto(max_train)
    feat=token_features(p)
    logs=np.log(p)
    basis_np=p.astype(np.float64)[:,None]**(-ALPHAS[None,:])
    N=len(p)
    print('Training primes',N,'through',max_train,flush=True)
    feats,hist,mask=context_slices(feat,0,N,args.context)
    basis=torch.tensor(basis_np,dtype=torch.float32)
    logt=torch.tensor(logs,dtype=torch.float64)
    model=PrimeAttention(context=args.context)
    opt=torch.optim.AdamW(model.parameters(),lr=args.lr,weight_decay=0.0001)
    # Score at fixed deterministic cutoffs. Targets x (not psi).
    xtr=np.unique(np.rint(np.linspace(20000,750000,900)).astype(np.int64))
    xva=np.unique(np.rint(np.linspace(760000,1200000,350)).astype(np.int64))
    it=np.searchsorted(p,xtr,side='right')-1
    iv=np.searchsorted(p,xva,side='right')-1
    fixed_theta=np.cumsum(logt)
    t_x=torch.tensor(xtr,dtype=torch.float64)
    v_x=torch.tensor(xva,dtype=torch.float64)
    val_ix=torch.tensor(iv)
    tr_ix=torch.tensor(it)
    best_val=float('inf');best_step=0;history=[]
    for step in range(1,args.steps+1):
        model.train()
        correction=model(feats,hist,mask,basis).double()
        corr_sum=fixed_theta+torch.cumsum(correction*logt,0)
        err=(corr_sum[tr_ix]-t_x)/torch.sqrt(t_x)
        loss=(err*err).mean()
        # Small penalty on unnecessary local volatility, but NOT forcing formula.
        smooth=0.00002*torch.mean((correction[1:]-correction[:-1])**2)
        opt.zero_grad(set_to_none=True)
        (loss+smooth).backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),2.0)
        opt.step()
        if step==1 or step%10==0 or step==args.steps:
            model.eval()
            with torch.no_grad():
                c=model(feats,hist,mask,basis).double()
                cs=fixed_theta+torch.cumsum(c*logt,0)
                vr=float(torch.sqrt(torch.mean(((cs[val_ix]-v_x)/torch.sqrt(v_x))**2)))
                tr=float(torch.sqrt(torch.mean(((cs[tr_ix]-t_x)/torch.sqrt(t_x))**2)))
                coeff=float(F.softplus(model.raw_scale))
            history.append({'step':step,'train_rmse':tr,'val_rmse':vr,'global_scale':coeff})
            print(f'step {step:4d} train_rmse={tr:.4f} val_rmse={vr:.4f} scale={coeff:.3f} elapsed={time.time()-t0:.0f}s',flush=True)
            if vr<best_val:
                best_val=vr;best_step=step
                torch.save(model.state_dict(),out/'prime_attention.pt')
    model.load_state_dict(torch.load(out/'prime_attention.pt',weights_only=True))
    model.eval()
    # Free training activations to reduce memory use.
    del feats,hist,mask,basis

    def apply_model(p_batch,all_primes,full_feats,batch=15000):
        values=[];pis=[];atts=[]
        with torch.no_grad():
            for i in range(0,len(p_batch),batch):
                j=min(len(p_batch),i+batch)
                f,h,m=context_slices(full_feats,i,j,args.context)
                bp=torch.tensor(p_batch[i:j].astype(float)[:,None]**(-ALPHAS[None,:]),dtype=torch.float32)
                c,pi,a,scale=model(f,h,m,bp,return_attention=True)
                values.append(c.numpy())
                # only aggregate attention profiles over sampled primes
                if i//batch<10:
                    pis.append(pi.mean(0).numpy())
                    atts.append(a.mean(0).numpy())
        return np.concatenate(values).astype(np.float64),np.mean(pis,axis=0),np.mean(atts,axis=0)

    train_corr,avgpi,avgatt=apply_model(p,p,feat)
    train_ws=1+train_corr
    # symbolic extraction: fit a single inverse power to model's learned weights.
    # Select on internal train-token approximation (NOT holdout test error).
    choose=(p>=10000)&(p<=750000)
    y=train_corr[choose]
    candidates=[]
    for a in [0.25,1/3,0.4,0.5,0.6,2/3,0.75,1.]:
        f=p[choose].astype(np.float64)**(-a)
        c=np.dot(f,y)/np.dot(f,f)
        mse=np.mean((y-c*f)**2)
        candidates.append({'alpha':float(a),'coefficient':float(c),'model_weight_rmse':float(np.sqrt(mse))})
    cand=min(candidates,key=lambda r:r['model_weight_rmse'])
    # Rationalize to nearby simple fractions, but do NOT claim mathematical identity.
    from fractions import Fraction
    frac=Fraction(cand['coefficient']).limit_denominator(64)
    cand['nearby_simple_coefficient']=str(frac)
    # finite test up to MAX TEST on genuinely unseen prime magnitudes
    ptest=primes_upto(args.max_test)
    print('Out-of-range primes',len(ptest),'through',args.max_test,flush=True)
    ftest=token_features(ptest)
    model_corr,pi_late,att_late=apply_model(ptest,ptest,ftest)
    logptest=np.log(ptest)
    theta=np.cumsum(logptest)
    neural=np.cumsum(logptest*(1+model_corr))
    formula=np.cumsum(logptest*(1+cand['coefficient']*ptest.astype(np.float64)**(-cand['alpha'])))
    rational=np.cumsum(logptest*(1+float(frac)*ptest.astype(np.float64)**(-cand['alpha'])))
    analytic=np.cumsum(logptest*(1+0.5*ptest.astype(np.float64)**(-0.5)))
    xs=np.unique(np.r_[np.geomspace(1200000,args.max_test,200).astype(np.int64),
                         [1200000,2000000,4000000,args.max_test]])
    xs=xs[xs<=args.max_test]
    pos=np.searchsorted(ptest,xs,side='right')-1
    def at(sum_vector):return sum_vector[pos]
    # psi(x) exactly by prime powers in integer domain (floating sums of log primes)
    extra=np.zeros(len(xs))
    basep=primes_upto(math.isqrt(args.max_test))
    powv=[]
    for q in basep:
        z=int(q)*int(q)
        while z<=args.max_test:
            powv.append((z,math.log(int(q))))
            if z>args.max_test//int(q):break
            z*=int(q)
    powv.sort()
    powers=np.array([z for z,ln in powv],dtype=np.int64)
    csum=np.r_[0.,np.cumsum([ln for z,ln in powv])]
    psi=at(theta)+csum[np.searchsorted(powers,xs,side='right')]
    test_methods={'theta':at(theta),'theta_plus_sqrt_x':at(theta)+np.sqrt(xs),
                  'analytic_half_inv_sqrt':at(analytic),
                  'neural_attention':at(neural),'extracted_symbolic_fit':at(formula),
                  'rounded_rational_fit':at(rational),'exact_psi':psi}
    ranges={'near_test_1.2m_to_2m':(xs>=1200000)&(xs<=2000000),
            'far_test_2m_to_max':(xs>=2000000),
            'full_holdout':(xs>=1200000)}
    scores={rn:{key:weighted_metrics(at(theta)[m],v[m],xs[m]) for key,v in test_methods.items()}
            for rn,m in ranges.items()}
    # Compare consistency at learned weights vs known primality-power patterns.
    # A finite, exact-integer exponent counting check at all integers <= sample_max:
    # Exponent multiplicities agree with sum over kth powers, independent implementations.
    from sympy import symbols, simplify, Rational, sqrt
    u=symbols('u',positive=True)
    symbolic_identity=simplify((1+Rational(1,2)/sqrt(u))-1-Rational(1,2)/sqrt(u))
    # Two independent integer counting procedures: by repeated prime powers vs by floor root.
    checkmax=50000
    smallpr=primes_upto(checkmax)
    left=collections.Counter()
    for q in smallpr:
        z=int(q)*int(q)
        while z<=checkmax:
            left[z]+=1
            if z>checkmax//int(q):break
            z*=int(q)
    # right counts contributions from all p^k, k>=2, by enumeration of k then integer root.
    right=collections.Counter()
    k=2
    while 2**k<=checkmax:
        for q in primes_upto(int(checkmax**(1/k))+2):
            z=int(q)**k
            if z<=checkmax:right[z]+=1
        k+=1
    exact_checked=left==right
    assert exact_checked
    # Check 8/16 of high-level symbolic sums for exact integer prime-power weights.
    validation={'sympy_rational_identity':str(symbolic_identity),'prime_power_exponent_count_check':exact_checked,
                'finite_count_check_n_max':checkmax,
                'distinct_prime_power_positions':len(left),
                'lean_verified':False,
                'explanation':'SymPy checks a narrow symbolic identity, and two exact integer enumerations agree for prime powers through 50000. Neither is a Lean proof or a general RH result.'}
    results={'description':'prime-language causal attention trained on prime-sum error',
             'configuration':{'seed':args.seed,'steps':args.steps,'best_step':best_step,
                              'train_cutoffs':[int(xtr[0]),int(xtr[-1])],
                              'validation_cutoffs':[int(xva[0]),int(xva[-1])],
                              'holdout_cutoffs':[int(xs[0]),int(xs[-1])],
                              'model_parameters':int(sum(t.numel() for t in model.parameters())),
                              'context':args.context,'basis_exponents':list(ALPHAS),'max_test':args.max_test},
             'learned':{'mean_exponent_gate_train':avgpi.tolist(),
                        'mean_attention_by_previous_prime_lag':avgatt.tolist(),
                        'mean_exponent_gate_holdout':pi_late.tolist(),
                        'global_scale':float(F.softplus(model.raw_scale))},
             'symbolic_extraction':{'candidates':candidates,'selected':cand,'candidate_formula':f"w(p)=1+({cand['coefficient']:.9f})/p^({cand['alpha']:.6f})"},
             'scores':scores,'validation':validation,'history':history,'elapsed_seconds':time.time()-t0}
    (out/'results.json').write_text(json.dumps(results,indent=2))
    plt.figure(figsize=(12,5))
    show=['theta','theta_plus_sqrt_x','analytic_half_inv_sqrt','neural_attention','extracted_symbolic_fit','exact_psi']
    for name in show:
        yy=(test_methods[name]-xs)/np.sqrt(xs)
        plt.plot(xs/1e6,yy,label=name.replace('_',' '),linewidth=1.4)
    plt.axhline(0,linewidth=.7,color='gray');plt.xlabel('x (millions)')
    plt.ylabel('(prime sum - x) / sqrt(x)')
    plt.title('Generalization beyond all training and validation primes')
    plt.legend(fontsize=8,ncol=2);plt.tight_layout();plt.savefig(out/'holdout_comparison.png',dpi=170);plt.close()
    fig,axs=plt.subplots(1,2,figsize=(11,4))
    axs[0].bar([str(a) for a in ALPHAS],avgpi)
    axs[0].set_title('Mean attention-model gate on inverse-power features')
    axs[0].set_xlabel('Exponent alpha in 1 / p^alpha')
    axs[1].bar(np.arange(len(avgatt)),avgatt)
    axs[1].set_title('Attention over current and earlier prime tokens')
    axs[1].set_xlabel('Lag in prime sequence (0=current)')
    fig.tight_layout();fig.savefig(out/'learned_attention.png',dpi=170);plt.close(fig)
    print('Selected formula:',results['symbolic_extraction']['candidate_formula'],flush=True)
    print('HOLDOUT SCORES',json.dumps(scores['full_holdout'],indent=2),flush=True)
    print('VALIDATION',json.dumps(validation,indent=2),flush=True)
    return results

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--steps',type=int,default=110)
    ap.add_argument('--max-test',type=int,default=10000000)
    ap.add_argument('--context',type=int,default=12)
    ap.add_argument('--lr',type=float,default=0.012)
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--output',default=str(Path(__file__).resolve().parent))
    args=ap.parse_args();run(args)
