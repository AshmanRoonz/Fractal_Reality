"""Additional controls: direct response estimation, and transfer with unknown external gains.
The topology of new connections is supplied for reuse_gainfit; all new-context probes matched.
"""
import numpy as np,json
from pathlib import Path
from circumpunct_causal_wholes_132 import *
def run_control(seed):
    r=np.random.default_rng(seed+20000); B,cs,gs=make(r); n=len(B); C1,C2,C3=cs; k=len(gs)
    A1=learn(B+C1,r,REPS);A2=learn(B+C2,r,REPS);G=(abs(A1)+abs(A2))/2; pred,_=discover(G);mask=cut(G,pred);inner=(A1+A2)/2;inner[mask]=0
    q=np.sort([v for g in gs for v in (g[0],g[-1])]);true=response(B+C3);ref=true[np.ix_(q,q)]; rows={}
    # with no knowledge of new wiring, retain prior wiring (frozen), or estimate cross edges using new measurements
    for rep in [2,8,36]:
        T=true+r.normal(0,SIG/np.sqrt(rep),true.shape)
        D=infer(T); X=inner.copy();X[mask]=D[mask]
        # New wiring support known, but coefficients unknown. Estimate its weights by least squares
        # x_i - inner_i x = C_ij x_j. Fit to all observed responses (no latent true values).
        # Account for observation noise via simple ridge; diagonal intervention input is known.
        S=T-inner@T-np.eye(n); W=np.zeros_like(B); V=np.zeros_like(B)
        ext=(G*mask)>TH/2; inputs=np.where(ext.any(1))[0]; outputs=np.where(ext.any(0))[0]
        for i in inputs:
            jj=outputs[mask[i,outputs]]
            if len(jj):
                Z=T[jj,:]; v=np.linalg.solve(Z@Z.T+.04*np.eye(len(jj)),Z@S[i]); V[i,jj]=np.where(abs(v)>.13,v,0)
        for i in range(n):
            jj=np.where(C3[i]!=0)[0]
            if len(jj):
                Z=T[jj,:];W[i,jj]=np.linalg.solve(Z@Z.T+.01*np.eye(len(jj)),Z@S[i])
        def predm(A):return mse(response(A)[np.ix_(q,q)],ref)
        rows[str(rep)]={'direct_response':mse(T[np.ix_(q,q)],ref),'scratch_inverse':predm(D),'reuse_unknown_wiring':predm(X),'reuse_discovered_ports':predm(inner+V),'reuse_known_support':predm(inner+W),'reuse_known_wiring':predm(inner+C3),'frozen':predm(A1)}
    return rows
if __name__=='__main__':
    rows=[run_control(s) for s in SEEDS]; result={'seeds':[s+20000 for s in SEEDS],'primary':mean(rows[:28]),'replication':mean(rows[28:]),'all':mean(rows),'runs':rows};Path(__file__).with_name('circumpunct_causal_wholes_132_control_results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result['all'],indent=2))
