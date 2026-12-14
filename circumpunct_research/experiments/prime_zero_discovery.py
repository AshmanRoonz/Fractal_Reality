#!/usr/bin/env python3
"""Prime-to-zeta frequency recovery, a finite computational experiment.

Uses only primes to generate the Chebyshev psi function, then searches for
logarithmic oscillations in (psi(x)-x)/sqrt(x).  No zeta zeros are provided
as candidate frequencies. Reference zeros are calculated POST-SELECTION.

No theorem proof, no validation of RH, no novel identity.
"""
from __future__ import annotations
import argparse, json, math, time
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar, minimize
from scipy.signal import find_peaks
import mpmath as mp
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def primes_upto(n: int) -> np.ndarray:
    z=np.ones(n+1,dtype=np.bool_);z[:2]=False
    for k in range(2,math.isqrt(n)+1):
        if z[k]: z[k*k::k]=False
    return np.flatnonzero(z).astype(np.int64)


def psi_of_x(primes: np.ndarray, xs: np.ndarray):
    """Independent prime-power construction of psi(x) as theta(x) + higher powers."""
    logs=np.log(primes)
    th=np.cumsum(logs,dtype=np.float64)
    powers=[]; quantities=[]
    end=int(xs[-1])
    for q in primes[primes<=math.isqrt(end)]:
        p=int(q);v=p*p
        while v<=end:
            powers.append(v);quantities.append(math.log(p));v*=p
    order=np.argsort(powers)
    locations=np.asarray(powers,dtype=np.int64)[order]
    contributions=np.cumsum(np.asarray(quantities)[order],dtype=np.float64)
    pi=np.searchsorted(primes,xs,side='right')-1
    qi=np.searchsorted(locations,xs,side='right')-1
    higher=np.zeros(len(xs))
    ok=qi>=0
    higher[ok]=contributions[qi[ok]]
    return th[pi]+higher,th[pi],locations


def matrix(u:np.ndarray, omegas:list[float])->np.ndarray:
    parts=[np.ones(len(u))]
    for om in omegas:
        parts.extend((np.cos(om*u),np.sin(om*u)))
    return np.column_stack(parts)


def fit_coeff(u,y,omegas):
    return np.linalg.lstsq(matrix(u,omegas),y,rcond=None)[0]


def predict(u,omegas,coeff):
    return matrix(u,omegas)@coeff


def rmse(actual,pred):
    return float(np.sqrt(np.mean((actual-pred)**2)))


def discover(u,y,train,validation,max_terms=8,frequency_min=6.,frequency_max=65.,grid_n=3000,verbose=True):
    ut=u[train];yt=y[train];uv=u[validation];yv=y[validation]
    omegas=[];history=[]
    grid=np.linspace(frequency_min,frequency_max,grid_n)
    for i in range(max_terms):
        prev_coeff=fit_coeff(ut,yt,omegas)
        residual=yt-predict(ut,omegas,prev_coeff)
        # A greedy approximate least-squares periodogram; frequency then refined by full LS.
        scores=np.empty(len(grid))
        for j,ff in enumerate(grid):
            candidate=np.column_stack((np.cos(ff*ut),np.sin(ff*ut)))
            z=np.linalg.lstsq(candidate,residual,rcond=None)[0]
            scores[j]=np.sum((candidate@z)**2)
        peaks,_=find_peaks(scores)
        if not len(peaks):peaks=np.arange(len(grid))
        # Prevent duplicate frequency selection within 1.5 radians.
        sorted_peaks=sorted(peaks,key=lambda j:scores[j],reverse=True)
        nearest=next((j for j in sorted_peaks if all(abs(grid[j]-o)>1.5 for o in omegas)),None)
        if nearest is None: break
        coarse=float(grid[nearest])
        def objective(freq):
            current=omegas+[float(freq)]
            c=fit_coeff(ut,yt,current)
            return float(np.mean((yt-predict(ut,current,c))**2))
        step=max(0.25,(frequency_max-frequency_min)/grid_n*5)
        refined=minimize_scalar(objective,bounds=(max(frequency_min,coarse-step),min(frequency_max,coarse+step)),method='bounded',options={'xatol':1e-9})
        omega=float(refined.x)
        omegas.append(omega)
        coeff=fit_coeff(ut,yt,omegas)
        entry={'k':len(omegas),'frequencies':list(omegas),'coefficients':coeff.tolist(),
               'train_rmse':rmse(yt,predict(ut,omegas,coeff)),
               'validation_rmse':rmse(yv,predict(uv,omegas,coeff)),
               'frequency_added':omega,'amplitude_added':float(np.hypot(coeff[-2],coeff[-1]))}
        history.append(entry)
        if verbose:
            print(f'  term {i+1}: omega={omega:.6f}, train={entry["train_rmse"]:.6f}, validation={entry["validation_rmse"]:.6f}',flush=True)
    # Validate model complexity without seeing test points.
    base=fit_coeff(ut,yt,[])
    zero={'k':0,'frequencies':[],'coefficients':base.tolist(),
          'train_rmse':rmse(yt,predict(ut,[],base)),
          'validation_rmse':rmse(yv,predict(uv,[],base))}
    selected=min([zero]+history,key=lambda r:r['validation_rmse'])
    return selected,history,zero


def metrics(x,y,u,train,val,test,chosen,history):
    groups={'train':train,'validation':val,'test':test}
    candidates=[{'k':0,'frequencies':[],'coefficients':[0.0]}]+history
    out={}
    for name,mask in groups.items():
        d={}
        for cand in candidates:
            c=np.asarray(cand['coefficients'])
            yp=predict(u[mask],cand['frequencies'],c)
            d[str(cand['k'])]={'normalized_rmse':rmse(y[mask],yp),
                               'improvement_over_zero_percent':float(100*(1-rmse(y[mask],yp)/rmse(y[mask],np.zeros(mask.sum()))))}
        out[name]=d
    return out


def random_frequencies_control(u,y,train,validation,test,n_terms,seed=874,count=300):
    rng=np.random.default_rng(seed)
    ut=u[train];yt=y[train]
    out=[]
    for _ in range(count):
        freqs=sorted(rng.uniform(6,65,n_terms))
        coeff=fit_coeff(ut,yt,freqs)
        out.append({'validation_rmse':rmse(y[validation],predict(u[validation],freqs,coeff)),
                    'test_rmse':rmse(y[test],predict(u[test],freqs,coeff))})
    return {'count':count,
            'validation_rmse_percentiles':np.percentile([o['validation_rmse'] for o in out],[5,50,95]).tolist(),
            'test_rmse_percentiles':np.percentile([o['test_rmse'] for o in out],[5,50,95]).tolist(),
            'individual_scores':out}


def integrity_test():
    p=primes_upto(100)
    assert len(p)==25 and p[-1]==97
    x=np.array([10,16,25,49,100],dtype=np.int64)
    a,th,powers=psi_of_x(p,x)
    for xi,computed in zip(x,a):
        direct=0.
        for pp in p[p<=xi]:
            v=int(pp)
            while v<=xi:
                direct+=math.log(int(pp));v*=int(pp)
        assert abs(computed-direct)<1e-10,(xi,computed,direct)
    assert np.allclose(matrix(np.array([0.,1.]),[2.])[0],[1.,1.,0.])
    return 'verified 5 exact small prime-power sums and 2 matrix checks'


def plot_all(out,x,u,y,train,val,test,history,chosen,zeros,control):
    # 1, normalized error, training and held out
    fig,axes=plt.subplots(2,1,figsize=(11,7),sharex=False)
    pred=predict(u,chosen['frequencies'],np.asarray(chosen['coefficients']))
    for ax,mask,label in [(axes[0],train,'Training (known data)'),(axes[1],test,'Unseen distant test')]:
        ax.plot(x[mask],y[mask],linewidth=0.9,alpha=0.7,label='Actual: (psi(x)-x)/sqrt(x)')
        ax.plot(x[mask],pred[mask],linewidth=1.7,label=f'Learned {chosen["k"]}-frequency expression')
        ax.set_xscale('log');ax.set_ylabel('Normalized error')
        ax.set_title(label);ax.grid(alpha=0.2);ax.legend(fontsize=9)
    for ax in axes: ax.set_xlabel('Number scale x (logarithmic)')
    fig.tight_layout();fig.savefig(out/'oscillations.png',dpi=165);plt.close(fig)

    # 2, frequencies recovered vs actual zeta zeros AFTER model selection
    fig,ax=plt.subplots(figsize=(10,4.2))
    selected=sorted(chosen['frequencies'])
    reference=[min(zeros,key=lambda z:abs(z-f)) for f in selected]
    ax.scatter(np.arange(1,len(selected)+1),selected,marker='o',s=70,label='Discovered from primes')
    ax.scatter(np.arange(1,len(selected)+1),reference,marker='x',s=70,label='Nearest known zeta zero (comparison only)')
    for i,(a,b) in enumerate(zip(selected,reference),1):
        ax.plot([i,i],[a,b],alpha=0.5)
    ax.set_xticks(np.arange(1,len(selected)+1));ax.set_xlabel('Learned frequencies, sorted');ax.set_ylabel('Log-frequency')
    ax.set_title('Independent frequency search compared with known zeta zeros')
    ax.legend();ax.grid(alpha=.2);fig.tight_layout();fig.savefig(out/'frequencies.png',dpi=165);plt.close(fig)

    # 3, holdout rmse vs term count; validation and test are separate
    fig,ax=plt.subplots(figsize=(8.5,4.5))
    ks=np.array([0]+[z['k'] for z in history])
    for label,mask in [('Validation',val),('Distant holdout (not used for selection)',test)]:
        vals=[]
        for h in [{'k':0,'frequencies':[],'coefficients':fit_coeff(u[train],y[train],[]).tolist()}]+history:
            vals.append(rmse(y[mask],predict(u[mask],h['frequencies'],np.asarray(h['coefficients']))))
        ax.plot(ks,vals,'o-',label=label)
    ax.axvline(chosen['k'],linestyle='--',alpha=.6,label='Selected on validation')
    ax.set_xlabel('Number of learned frequencies');ax.set_ylabel('Normalized RMSE')
    ax.set_title('Model complexity and generalization');ax.grid(alpha=.2);ax.legend()
    fig.tight_layout();fig.savefig(out/'holdout_curve.png',dpi=165);plt.close(fig)

    # 4 random frequency null distribution (control)
    fig,ax=plt.subplots(figsize=(8.5,4.5))
    scores=[z['test_rmse'] for z in control['individual_scores']]
    ax.hist(scores,bins=25,alpha=0.8,label='Random-frequency models')
    ax.axvline(rmse(y[test],pred[test]),linewidth=2,label='Discovered frequencies')
    ax.axvline(rmse(y[test],np.zeros(test.sum())),linestyle=':',label='No-oscillation baseline')
    ax.set_xlabel('Distant test RMSE');ax.set_ylabel('Number of randomized frequency sets')
    ax.set_title('Control: same model capacity, random frequency selections')
    ax.legend();fig.tight_layout();fig.savefig(out/'random_frequency_control.png',dpi=165);plt.close(fig)


def run(args):
    start=time.monotonic()
    out=Path(args.out);out.mkdir(exist_ok=True,parents=True)
    test_summary=integrity_test()
    print('Arithmetic integrity:',test_summary,flush=True)
    primes=primes_upto(args.maximum)
    x=np.unique(np.floor(np.exp(np.linspace(np.log(args.minimum),np.log(args.maximum),args.points))).astype(np.int64))
    u=np.log(x.astype(np.float64))
    psi,theta,prime_powers=psi_of_x(primes,x)
    y=(psi-x)/np.sqrt(x)
    train=(x>=args.minimum)&(x<=1_000_000)
    valid=(x>1_000_000)&(x<=5_000_000)
    test=x>5_000_000
    assert all(m.sum()>=300 for m in (train,valid,test))
    print(f'Input: {len(primes):,} primes, {len(x):,} log-scale cutoffs, train/val/test={train.sum()}/{valid.sum()}/{test.sum()}',flush=True)
    chosen,history,zero=discover(u,y,train,valid,max_terms=args.max_terms)
    baseline=rmse(y[test],np.zeros(test.sum()))
    test_error=rmse(y[test],predict(u[test],chosen['frequencies'],np.asarray(chosen['coefficients'])))
    print(f'Chosen by validation: k={chosen["k"]}; distant test normalized RMSE {test_error:.6f} vs baseline {baseline:.6f}',flush=True)

    # Only now consult/reference zeta zeros. They do not enter the search or selection.
    zeros=[float(mp.im(mp.zetazero(i))) for i in range(1,max(args.max_terms,10)+1)]
    matched=[]
    for i,w in enumerate(chosen['frequencies']):
        j=int(np.argmin(np.abs(np.asarray(zeros)-w)))
        matched.append({'discovery_order':i+1,'learned_frequency':float(w),
                        'nearest_known_zero_index':j+1,'known_zeta_frequency':float(zeros[j]),
                        'absolute_gap':float(abs(w-zeros[j]))})
    print('Blind-match comparison:',[(round(m['learned_frequency'],4),round(m['known_zeta_frequency'],4)) for m in matched],flush=True)

    controls=random_frequencies_control(u,y,train,valid,test,chosen['k'],count=args.null_sets)
    print('Random-frequency control (test p05/median/p95):',[round(z,4) for z in controls['test_rmse_percentiles']],flush=True)

    # Same algorithm with a shorter or shifted train window, fixed validation and unseen test.
    robust=[]
    for low,hi in [(50_000,1_000_000),(100_000,2_000_000)]:
        t=(x>=low)&(x<=hi)
        v=(x>hi)&(x<=10_000_000)
        tst=x>10_000_000
        selected,records,_=discover(u,y,t,v,max_terms=5,verbose=False)
        prediction=predict(u[tst],selected['frequencies'],np.asarray(selected['coefficients']))
        robust.append({'train_interval':[low,hi],'validation_interval':[hi,10_000_000],
                       'test_interval':[10_000_000,args.maximum],
                       'selected_k':selected['k'],'first_frequency':selected['frequencies'][0] if selected['frequencies'] else None,
                       'selected_frequencies':selected['frequencies'],
                       'test_rmse':rmse(y[tst],prediction),
                       'baseline_test_rmse':rmse(y[tst],np.zeros(tst.sum()))})
    print('Other training windows:',[(r['train_interval'],round(r['first_frequency'],5),round(r['test_rmse'],5)) for r in robust],flush=True)

    # Verify that frequency is present without using the 1/2 exponent as a frequency prior.
    beta_check={}
    for beta in [0.4,0.5,0.6]:
        yy=(psi-x)/np.power(x,beta)
        c,h,_=discover(u,yy,train,valid,max_terms=1,verbose=False)
        beta_check[str(beta)]={'first_frequency':h[0]['frequency_added'],
                               'train_rmse':h[0]['train_rmse']}
    print('Scaling ablation:',beta_check,flush=True)

    # Optional five-frequency symbolic expression, fixed complexity rather than k chosen by test.
    # Optimize its five frequencies jointly using TRAINING only; zeros are never used.
    first_five=np.asarray(history[4]['frequencies'])
    def five_loss(frequencies):
        c=fit_coeff(u[train],y[train],frequencies)
        return float(np.mean((y[train]-predict(u[train],frequencies,c))**2))
    refined=minimize(five_loss,first_five,method='L-BFGS-B',
                     bounds=[(f-0.6,f+0.6) for f in first_five],
                     options={'maxiter':250,'ftol':1e-14,'gtol':1e-9})
    fc=fit_coeff(u[train],y[train],refined.x)
    five={'unrefined_frequencies':first_five.tolist(),
          'refined_frequencies':refined.x.tolist(),'coefficients':fc.tolist(),
          'optimization_success':bool(refined.success),
          'train_rmse':rmse(y[train],predict(u[train],refined.x,fc)),
          'validation_rmse':rmse(y[valid],predict(u[valid],refined.x,fc)),
          'test_rmse':rmse(y[test],predict(u[test],refined.x,fc)),
          'test_improvement_percent':100*(1-rmse(y[test],predict(u[test],refined.x,fc))/baseline),
          'reference_zeros_posthoc':[zeros[i] for i in range(5)],
          'amplitudes':[float(np.hypot(fc[1+2*i],fc[2+2*i])) for i in range(5)],
          'known_explicit_formula_pair_amplitudes':[float(2/math.hypot(0.5,zeros[i])) for i in range(5)]}
    print('Training-only joint refinement of five frequencies:',[round(f,5) for f in refined.x],
          f'test RMSE={five["test_rmse"]:.6f}',flush=True)

    output={'question':'Can a sparse expression search recover known logarithmic prime oscillation frequencies from prime data alone?',
            'method':'Greedy log-frequency scanning and least squares with validation-selected complexity; prime power psi computed directly from primes',
            'settings':vars(args),'arithmetic_integrity':test_summary,
            'n_primes':len(primes),'n_prime_power_events':len(prime_powers),'n_cutoffs':len(x),
            'data_windows':{'train':[args.minimum,1_000_000],'validation':[1_000_000,5_000_000],'test':[5_000_000,args.maximum]},
            'no_oscillation_test_rmse':baseline,'selected':chosen,'test_rmse':test_error,
            'test_improvement_percent':100*(1-test_error/baseline),
            'all_terms':history,'frequency_comparison_post_hoc':matched,
            'fixed_five_term_training_only_joint_refinement':five,
            'number_of_random_control_sets':args.null_sets,
            'random_control_test_rmse_percentiles':controls['test_rmse_percentiles'],
            'fraction_random_control_sets_beating_selected':float(np.mean([z['test_rmse']<=test_error for z in controls['individual_scores']])),
            'robustness_train_windows':robust,'ablation_error_normalization_power':beta_check,
            'interpretation':'Recovery of known zeros expected from von Mangoldt explicit formula, not new theory, proof or RH result.',
            'runtime_seconds':round(time.monotonic()-start,2)}
    (out/'results.json').write_text(json.dumps(output,indent=2))
    plot_all(out,x,u,y,train,valid,test,history,chosen,zeros,controls)
    (out/'run.log').write_text('\n'.join([
      f'Primes: {len(primes)}',f'Selected K: {chosen["k"]}',
      f'Frequencies: {chosen["frequencies"]}',
      f'Normalized test RMSE: {test_error:.8f}', f'Zero baseline: {baseline:.8f}',
      f'Improvement: {output["test_improvement_percent"]:.2f}%',
      f'Total wall seconds: {output["runtime_seconds"]}']))
    print(f'Done after {output["runtime_seconds"]:.2f}s; files in {out}',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',default='prime_zero_frequency_discovery')
    parser.add_argument('--minimum',type=int,default=20_000)
    parser.add_argument('--maximum',type=int,default=100_000_000)
    parser.add_argument('--points',type=int,default=9000)
    parser.add_argument('--max-terms',type=int,default=8)
    parser.add_argument('--null-sets',type=int,default=300)
    run(parser.parse_args())
