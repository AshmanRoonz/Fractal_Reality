"""Finite binary-tree experiment: heterogeneous local truth and recursive summaries.
All leaves have paired noisy observations; all internal nodes summarize descendants.
No claim of consciousness or physical scale invariance. Run with NumPy.
"""
import numpy as np
import csv
from pathlib import Path

SEED=20261212
TRIALS=64
PAIRS=32
SIGMA=.4
rng=np.random.default_rng(SEED)
rows=[]
for depth in (3,6,9,12):
    N=2**depth
    metrics=[]
    for _ in range(TRIALS):
        # Shared group context plus local differences. Values need not be positive.
        truth=np.array([.8])
        for level in range(1,depth+1):
            truth=np.repeat(truth,2)+rng.normal(0,.35*2**(-(level-1)/4),size=2**level)
        bias=rng.normal(.3,.2,N)
        plus=truth[:,None]+bias[:,None]+rng.normal(0,SIGMA,(N,PAIRS))
        minus=-truth[:,None]+bias[:,None]+rng.normal(0,SIGMA,(N,PAIRS))
        estimate=(plus-minus).mean(axis=1)/2
        # Summary: count, sum, sum of squares. All leaves retain their estimates.
        summaries=np.stack([np.ones(N),estimate,estimate**2],axis=1)
        oracle=np.stack([np.ones(N),truth,truth**2],axis=1)
        max_merge=0.; scale_sq=[]
        while len(summaries)>1:
            summaries=summaries.reshape(-1,2,3).sum(axis=1)
            oracle=oracle.reshape(-1,2,3).sum(axis=1)
            scale_sq.append(np.mean((summaries[:,1]/summaries[:,0]-oracle[:,1]/oracle[:,0])**2))
        n,s,s2=summaries[0]
        mean=s/n
        variance=s2/n-mean**2
        # correct known contribution of independent observation noise
        corrected=max(0,variance-(1-1/n)*SIGMA**2/(2*PAIRS))
        max_merge=max(abs(mean-estimate.mean()),abs(variance-estimate.var()))
        # Shared gain error: paired reversal cannot detect this.
        bad=estimate+.25*truth
        # Missing observations: all leaves above median withheld, known missing count.
        seen=truth<=np.median(truth)
        metrics.append([np.mean((mean-truth)**2),np.mean((estimate-truth)**2), (mean-truth.mean())**2,
                        truth.var(),corrected,abs(corrected-truth.var()),max_merge,
                        abs(bad.mean()-truth.mean()),abs(estimate[seen].mean()-truth.mean()),
                        scale_sq[0],scale_sq[-1]])
    m=np.mean(metrics,axis=0)
    rows.append(dict(depth=depth,leaves=N,forced_consensus_local_rmse=np.sqrt(m[0]),preserved_local_rmse=np.sqrt(m[1]),root_mean_rmse=np.sqrt(m[2]),true_variance=m[3],estimated_variance=m[4],variance_mean_abs_error=m[5],mean_merge_roundoff=m[6],gain_error_mean_abs=m[7],selective_missing_mean_abs=m[8],pair_mean_rmse=np.sqrt(m[9])))
path=Path(__file__).with_name('fractal_multiscale_truth_results.csv')
with path.open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
for row in rows: print(row)
