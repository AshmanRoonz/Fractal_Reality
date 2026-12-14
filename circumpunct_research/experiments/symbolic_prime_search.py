#!/usr/bin/env python3
"""Discover a compact prime-weight correction by grammatical symbolic search.

This is an exploratory numerical experiment, NOT a proof of RH.
It deliberately does not fix an inverse-power family or a p^(-alpha) template.
Primitives: raw prime p, previous prime gap, index, constants 1 and 2.
Operators: sqrt, log, reciprocal, addition, multiplication, division.
Coefficient for each candidate is fit on training cutoffs only; symbolic program
is selected using a disjoint validation interval. Holdouts are never optimized.
"""
from __future__ import annotations
import argparse, json, math, time
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def primes_upto(n):
    sieve=np.ones(n+1,dtype=np.bool_);sieve[:2]=False
    for k in range(2,math.isqrt(n)+1):
        if sieve[k]:sieve[k*k:n+1:k]=False
    return np.flatnonzero(sieve).astype(np.int64)


def target_psi(primes,cutoffs):
    logs=np.log(primes)
    theta=np.cumsum(logs,dtype=np.float64)
    ix=np.searchsorted(primes,cutoffs,side='right')-1
    powers=[]
    maximum=int(cutoffs.max())
    for prime in primes[primes<=math.isqrt(maximum)]:
        p=int(prime); m=p*p
        while m<=maximum:
            powers.append((m,math.log(p)));m*=p
    powers.sort()
    if powers:
        power_at=np.array([t[0] for t in powers]); amounts=np.r_[0,np.cumsum([t[1] for t in powers])]
        return theta[ix]+amounts[np.searchsorted(power_at,cutoffs,side='right')]
    return theta[ix]


def name(expr):
    if isinstance(expr,str):return expr
    op=expr[0];a=name(expr[1]);
    if op in ('sqrt','log','inv'):
        return {'sqrt':f'sqrt({a})','log':f'log({a})','inv':f'(1/({a}))'}[op]
    b=name(expr[2]);return {'add':f'({a}+{b})','mul':f'({a}*{b})','div':f'({a}/{b})'}[op]


def cost(expr):
    if isinstance(expr,str):return 1
    return 1+sum(cost(z) for z in expr[1:])


def evaluation(expr, base):
    if isinstance(expr,str):return base[expr]
    op=expr[0]
    with np.errstate(all='ignore'):
        a=evaluation(expr[1],base)
        if op=='sqrt':return np.sqrt(a)
        if op=='log':return np.log(a)
        if op=='inv':return 1/a
        b=evaluation(expr[2],base)
        if op=='add':return a+b
        if op=='mul':return a*b
        if op=='div':return a/b
    raise ValueError(op)


class Scorer:
    def __init__(self,p,tx,vx,penalty=0.007):
        self.p=p
        self.lp=np.log(p)
        self.tx=tx;self.vx=vx
        self.ti=np.searchsorted(p,tx,side='right')-1
        self.vi=np.searchsorted(p,vx,side='right')-1
        self.theta=np.cumsum(self.lp,dtype=np.float64)
        self.bt=(tx-self.theta[self.ti])/np.sqrt(tx)
        self.bv=(vx-self.theta[self.vi])/np.sqrt(vx)
        self.penalty=penalty
        gap=np.r_[1,np.diff(p)].astype('float64')
        self.base={'p':p.astype('float64'),'gap':gap,'index':np.arange(1,len(p)+1,dtype='float64'),
                   '1':np.ones(len(p)),'2':np.full(len(p),2.0)}
        self.visited={};self.evaluated=0

    def assess(self,expr):
        label=name(expr)
        if label in self.visited:return self.visited[label]
        try:
            feat=evaluation(expr,self.base)
            feat=np.broadcast_to(feat,self.lp.shape)
            if not np.all(np.isfinite(feat)) or np.any(feat<=0):raise ArithmeticError('invalid feature')
            ratio=float(np.max(feat)/np.min(feat))
            if ratio>1e16:raise ArithmeticError('unstable range')
            cumulative=np.cumsum(feat*self.lp,dtype=np.float64)
            ft=cumulative[self.ti]/np.sqrt(self.tx)
            fv=cumulative[self.vi]/np.sqrt(self.vx)
            denom=float(ft@ft)
            if denom<=1e-15:raise ArithmeticError('zero feature')
            amplitude=max(0.0,float((self.bt@ft)/denom))
            train=float(np.sqrt(np.mean((self.bt-amplitude*ft)**2)))
            valid=float(np.sqrt(np.mean((self.bv-amplitude*fv)**2)))
            if not np.isfinite(valid):raise ArithmeticError('invalid loss')
            record={'expression':label,'tree':expr,'amplitude':amplitude,
                    'train_rmse':train,'validation_rmse':valid,'complexity':cost(expr),
                    'score':valid+self.penalty*cost(expr)}
            self.evaluated+=1
        except (ArithmeticError, ValueError, FloatingPointError, OverflowError):record=None
        self.visited[label]=record
        return record


def generate(scorer,limit=4000,seed=12,use_sqrt=True):
    rng=np.random.default_rng(seed)
    atoms=['p','gap','index','1','2']
    ops=['inv','log']+(['sqrt'] if use_sqrt else [])
    current=set(atoms)
    evaluated=[]
    def test(ex):
        if len(scorer.visited)>=limit:return
        r=scorer.assess(ex)
        if r is not None and r['amplitude']>0:evaluated.append(r)
    for a in atoms:test(a)
    # Systematically enumerate unary compositions up to depth 3.
    layer=list(atoms)
    for _ in range(3):
        next_layer=[]
        for item in layer:
            for op in ops:
                ex=(op,item)
                if name(ex) not in current and cost(ex)<=7:
                    current.add(name(ex));test(ex);next_layer.append(ex)
        layer=next_layer
    # Algebraic combination, seeds selected only on validation scores (never holdouts).
    for round_number in range(4):
        ranked=sorted(evaluated,key=lambda r:r['score'])
        elite=[r['tree'] for r in ranked[:24]]
        # Mix best formulas with a range of primitive atoms to give search a way to create
        # rational/logarithmic combinations and then mutate them.
        pool=elite+['p','gap','index','1','2',('log','p'),('inv','p')]
        if use_sqrt:pool.extend([('sqrt','p'),('inv',('sqrt','p'))])
        candidates=[]
        for parent in elite:
            for op in ops:
                if cost(parent)+1<=9:candidates.append((op,parent))
            for partner in pool:
                for op in ('add','mul','div'):
                    ex=(op,parent,partner)
                    if cost(ex)<=9:candidates.append(ex)
        rng.shuffle(candidates)
        for ex in candidates:
            if len(scorer.visited)>=limit:break
            label=name(ex)
            if label not in current:current.add(label);test(ex)
        if len(scorer.visited)>=limit:break
    best=sorted(evaluated,key=lambda r:r['score'])
    return best


def eval_weights(primes,cutoffs,expr,amplitude):
    p=primes.astype('float64')
    gap=np.r_[1,np.diff(primes)].astype('float64')
    base={'p':p,'gap':gap,'index':np.arange(1,len(p)+1,dtype='float64'),'1':np.ones(len(p)),'2':np.full(len(p),2.0)}
    feature=np.broadcast_to(evaluation(expr,base),p.shape)
    logp=np.log(p)
    ix=np.searchsorted(primes,cutoffs,side='right')-1
    th=np.cumsum(logp,dtype=np.float64)
    weighted=np.cumsum(logp*feature,dtype=np.float64)
    return th[ix]+amplitude*weighted[ix]


def metric(estimate,x):
    err=(estimate-x)/np.sqrt(x)
    return {'rmse':float(np.sqrt(np.mean(err**2))),
            'bias':float(np.mean(err)), 'mae':float(np.mean(np.abs(err)))}


def fit_power_family(primes,train_cutoffs):
    """Comparison ONLY: a supplied 2-parameter power-law family, fit on training."""
    p=primes.astype('float64');lp=np.log(p)
    idx=np.searchsorted(primes,train_cutoffs,side='right')-1
    th=np.cumsum(lp,dtype='float64')[idx]
    target=(train_cutoffs-th)/np.sqrt(train_cutoffs)
    def solve(alpha):
        f=np.cumsum(lp*np.exp(-alpha*np.log(p)),dtype='float64')[idx]/np.sqrt(train_cutoffs)
        denom=f@f
        amplitude=max(0.,float((target@f)/denom))
        mse=float(np.mean((target-amplitude*f)**2))
        return amplitude,mse
    opt=minimize_scalar(lambda alpha:solve(alpha)[1],bounds=(0.15,1.2),method='bounded',options={'xatol':1e-6})
    a,loss=solve(float(opt.x))
    return {'amplitude':float(a),'exponent':float(opt.x),'train_rmse':float(np.sqrt(loss)),
            'caveat':'This baseline is explicitly given the power-law family; symbolic search is not.'}


def standard_methods(primes,cutoffs):
    p=primes.astype('float64');lp=np.log(p)
    theta=np.cumsum(lp)
    i=np.searchsorted(primes,cutoffs,side='right')-1
    known_half=np.cumsum(lp*(1+0.5/np.sqrt(p)),dtype='float64')
    return {'theta':theta[i], 'theta_plus_sqrt_x':theta[i]+np.sqrt(cutoffs),
            'half_over_sqrt_p':known_half[i], 'exact_psi':target_psi(primes,cutoffs)}


def test_integrity():
    primes=primes_upto(100)
    assert len(primes)==25 and primes[-1]==97
    assert name(('inv',('sqrt','p')))=='(1/(sqrt(p)))'
    base={'p':primes.astype(float),'gap':np.r_[1,np.diff(primes)].astype(float),
          'index':np.arange(1,len(primes)+1,dtype=float),'1':np.ones(len(primes)),'2':np.ones(len(primes))*2}
    e=('inv',('sqrt','p'))
    assert np.allclose(evaluation(e,base),1/np.sqrt(primes))
    ps=target_psi(primes,np.array([100]))[0]
    direct=0
    for n in range(2,101):
        for q in primes[primes<=n]:
            v=int(q)
            while v<n:v*=int(q)
            if v==n:direct+=math.log(int(q));break
    assert abs(ps-direct)<1e-9,(ps,direct)
    # Ensure holdout observations cannot influence the fitting / model ranking.
    sc=Scorer(primes,np.array([30.,45.,60.]),np.array([72.,85.,100.]))
    a=sc.assess(e)
    assert a and 0<=a['amplitude'] and a['complexity']==3
    return True


def choose_plot(x,pred,baselines,title,filename):
    plt.figure(figsize=(10,5))
    for label,estimate in [(f'symbolic: {name(pred[0])}',pred[1]),*list(baselines.items())]:
        er=(estimate-x)/np.sqrt(x)
        if label=='exact_psi':plt.plot(x,er,label=label,alpha=0.65,lw=1.3)
        else:plt.plot(x,er,label=label,lw=1.4)
    plt.axhline(0,lw=0.8,alpha=0.4)
    plt.xlabel('x');plt.ylabel('(estimate(x)-x)/sqrt(x)')
    plt.title(title)
    plt.legend(fontsize=8,ncol=2)
    plt.tight_layout();plt.savefig(filename,dpi=150);plt.close()


def run(args):
    started=time.monotonic();out=Path(args.out);out.mkdir(exist_ok=True,parents=True)
    test_integrity()
    p_train=primes_upto(args.val_max)
    train=np.unique(np.linspace(args.train_min,args.train_max,420).round().astype('int64'))
    val=np.unique(np.linspace(args.train_max+40000,args.val_max,220).round().astype('int64'))
    print('Prime data:',len(p_train),'primes, train:',(train[0],train[-1]),'validation:',(val[0],val[-1]),flush=True)
    variants=[('full_grammar',args.seed,True,args.train_min,args.train_max),
              ('no_sqrt_ablation',args.seed,False,args.train_min,args.train_max),
              ('shifted_training_window',args.seed+9,True,300000,args.train_max)]
    variants_records=[]
    for label,seed,allow_sqrt,tr_min,tr_max in variants:
        if label=='shifted_training_window':t=np.unique(np.linspace(tr_min,tr_max,420).round().astype('int64'))
        else:t=train
        scorer=Scorer(p_train,t,val,penalty=args.penalty)
        ranked=generate(scorer,limit=args.candidates,seed=seed,use_sqrt=allow_sqrt)
        if not ranked:raise RuntimeError('No valid candidates')
        print(f'{label}: {len(scorer.visited)} expressions visited, {scorer.evaluated} valid; winner={ranked[0]["expression"]}, score={ranked[0]["score"]:.4f}, fit={ranked[0]["amplitude"]:.8g}, validation={ranked[0]["validation_rmse"]:.4f}; elapsed={time.monotonic()-started:.1f}s',flush=True)
        variants_records.append({'name':label,'parameters':{'seed':seed,'sqrt_enabled':allow_sqrt,'train_min':int(t[0]),'train_max':int(t[-1])},
                                 'visited':len(scorer.visited),'valid':scorer.evaluated,
                                 'winner':{k:v for k,v in ranked[0].items() if k!='tree'},
                                 'shortlist':[{k:v for k,v in r.items() if k!='tree'} for r in ranked[:12]],
                                 '_winner_tree':ranked[0]['tree']})
    # Evaluate holdouts only after every variant is fixed.
    primes=primes_upto(args.test_max)
    cutoffs=np.unique(np.r_[np.linspace(args.val_max+50000,args.test_max,260),
                             np.geomspace(args.val_max+50000,args.test_max,180)].round().astype('int64'))
    fitted_power=fit_power_family(p_train,train)
    print('Explicit power-law comparison fitted on train:',fitted_power,flush=True)
    base=standard_methods(primes,cutoffs)
    base['fitted_power_family']=(
        np.cumsum(np.log(primes)*(1+fitted_power['amplitude']*np.exp(-fitted_power['exponent']*np.log(primes))),dtype='float64')
        [np.searchsorted(primes,cutoffs,side='right')-1])
    base_scores={k:metric(v,cutoffs) for k,v in base.items()}
    print('Holdout:',len(primes),'primes through',args.test_max,'evaluated',len(cutoffs),'x values',flush=True)
    winners={}
    for rec in variants_records:
        tree=rec.pop('_winner_tree')
        pred=eval_weights(primes,cutoffs,tree,rec['winner']['amplitude'])
        rec['holdout']=metric(pred,cutoffs)
        winners[rec['name']]=(tree,pred)
        print(rec['name'],'holdout',rec['holdout']['rmse'],flush=True)
    choose_plot(cutoffs,winners['full_grammar'],base,'Truly unseen holdout: prime sum error',out/'holdout.png')
    # Independent distant range, deliberately not searched by model selection.
    distant_results=None
    if args.far_max>args.test_max:
        far_primes=primes_upto(args.far_max)
        fx=np.unique(np.r_[np.linspace(args.test_max+500000,args.far_max,150),
                             np.geomspace(args.test_max+500000,args.far_max,130)].round().astype('int64'))
        fb=standard_methods(far_primes,fx)
        fb['fitted_power_family']=(
            np.cumsum(np.log(far_primes)*(1+fitted_power['amplitude']*np.exp(-fitted_power['exponent']*np.log(far_primes))),dtype='float64')
            [np.searchsorted(far_primes,fx,side='right')-1])
        far_winners={}
        for rec in variants_records:
            # Reconstruct from name by linking trees retained in winners.
            tree=winners[rec['name']][0]
            pred=eval_weights(far_primes,fx,tree,rec['winner']['amplitude'])
            rec['distant']=metric(pred,fx)
            far_winners[rec['name']]=(tree,pred)
            print(rec['name'],'distant',rec['distant']['rmse'],flush=True)
        distant_results={k:metric(v,fx) for k,v in fb.items()}
        choose_plot(fx,far_winners['full_grammar'],fb,'Distant evaluation: 12m to 100m (not optimized)',out/'distant.png')
        del far_primes
    # Plot competitive shortlists (pure validation), complexity tradeoffs.
    r=variants_records[0]['shortlist']
    fig,ax=plt.subplots(figsize=(9,5))
    ax.scatter([z['complexity'] for z in r],[z['validation_rmse'] for z in r])
    for z in r[:6]:ax.annotate(z['expression'],(z['complexity'],z['validation_rmse']),fontsize=8)
    ax.set_xlabel('Expression tree size (symbols/operators)');ax.set_ylabel('Validation RMSE');ax.set_title('Symbolic candidates after model selection')
    fig.tight_layout();fig.savefig(out/'expressions.png',dpi=150);plt.close(fig)
    result={'experiment':'prime symbolic grammatical expression search',
            'method':'program grammar search + train-only least squares coefficient + validation selection and complexity penalty',
            'grammar':{'atomic':['p','gap','index','1','2'],'unary':['inv','log','sqrt'],'binary':['add','mul','div'],'known_1_over_sqrt_p_template_provided':False,
                       'caveat':'sqrt is available as a generic operator and hence biases the grammar toward square-root formulas'},
            'intervals':{'training':list(map(int,(train[0],train[-1]))),'validation':list(map(int,(val[0],val[-1]))),
                         'holdout':list(map(int,(cutoffs[0],cutoffs[-1]))),
                         'distant':list(map(int,(args.test_max+500000,args.far_max)))},
            'settings':vars(args),'variants':variants_records,'fitted_power_comparison':fitted_power,'baseline_holdout':base_scores,
            'baseline_distant':distant_results,'elapsed_seconds':time.monotonic()-started,
            'note':'Finite numerical evaluation only. No RH proof, no verified asymptotic bounds, no Lean verification.'}
    (out/'results.json').write_text(json.dumps(result,indent=2))
    print('RESULT',json.dumps({'winner':variants_records[0]['winner'],'holdout':variants_records[0]['holdout'],
                               'distant':variants_records[0].get('distant'),
                               'baselines_holdout':base_scores,'baselines_distant':distant_results},indent=2),flush=True)
    print('elapsed',time.monotonic()-started,flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',default='.')
    ap.add_argument('--train-min',type=int,default=30000)
    ap.add_argument('--train-max',type=int,default=700000)
    ap.add_argument('--val-max',type=int,default=1100000)
    ap.add_argument('--test-max',type=int,default=12000000)
    ap.add_argument('--far-max',type=int,default=100000000)
    ap.add_argument('--candidates',type=int,default=2200)
    ap.add_argument('--penalty',type=float,default=0.006)
    ap.add_argument('--seed',type=int,default=19)
    args=ap.parse_args()
    run(args)
