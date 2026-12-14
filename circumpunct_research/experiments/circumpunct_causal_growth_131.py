"""131: learn unknown linear DAG from paired interventions. No actual external actions.
Column j of T is the response to unit hard clamp of j relative to baseline zero.
For acyclic B, T=(I-B)^-1. Controller sees only noisy responses, not B or order.
"""
import numpy as np,json
from pathlib import Path
N=10; STEPS=240; SEEDS=list(range(13101,13133)); TH=.25; SIG=.28
I=np.eye(N); MASK=~np.eye(N,dtype=bool)

def world(r):
    order=r.permutation(N); pairs=[(order[b],order[a]) for a in range(N) for b in range(a+1,N)]
    ids=r.choice(len(pairs),14,replace=False); B=np.zeros((N,N))
    for idx in ids:
        i,j=pairs[idx]; B[i,j]=r.choice([-1,1])*r.uniform(.45,.85)
    C=B.copy(); gone=r.choice(ids,4,replace=False)
    for idx in gone:C[pairs[idx]]=0
    for idx in r.choice(np.setdiff1d(np.arange(len(pairs)),ids),4,replace=False):C[pairs[idx]]=r.choice([-1,1])*r.uniform(.45,.85)
    return B,C

def fit(T):
    # ridge stabilized inverse; diagonal fixed because actuator is calibrated
    B=I-np.linalg.solve(T.T@T+.002*I,T.T); np.fill_diagonal(B,0)
    return B

def sparse(B):return np.where(abs(B)>=TH,B,0)

def score(B,true):
    pred=(abs(B)>=TH)&MASK; actual=(true!=0)&MASK
    tp=(pred&actual).sum(); fp=(pred&~actual).sum(); fn=(~pred&actual).sum()
    return [float(2*tp/max(2*tp+fp+fn,1)),float(tp/max(tp+fp,1)),float(tp/max(tp+fn,1)),float(np.sqrt(np.mean((B[MASK]-true[MASK])**2)))]

def prediction(B,A,vals):
    U=np.setdiff1d(np.arange(N),A); x=np.zeros(N);x[A]=vals
    x[U]=np.linalg.solve(I[np.ix_(U,U)]-B[np.ix_(U,U)], B[np.ix_(U,A)]@vals)
    return x

def testmulti(r,B,ests):
    err={k:[] for k in ests};err['naive_superposition']=[]; T=np.linalg.inv(I-B)
    for _ in range(80):
        A=r.choice(N,2,replace=False); vals=r.choice([-1.,1.],2); true=prediction(B,A,vals); U=np.setdiff1d(np.arange(N),A)
        for k,b in ests.items():
            p=prediction(sparse(b),A,vals);err[k].append(np.mean((p[U]-true[U])**2))
        p=T[:,A]@vals;err['naive_superposition'].append(np.mean((p[U]-true[U])**2))
    return {k:float(np.mean(v)) for k,v in err.items()}

def run(seed):
    r=np.random.default_rng(seed); B,C=world(r); TB=np.linalg.inv(I-B);TC=np.linalg.inv(I-C)
    # same noise by time and action for all policies; paired observation difference noise
    noise=r.normal(0,SIG,(STEPS,N,N)); rand=r.integers(N,size=STEPS); order=r.permutation(N)
    # Passive two observations per intervention: observational regression using simultaneous samples
    obs=r.normal(size=(STEPS*2,N))@TB.T+r.normal(0,SIG/np.sqrt(2),(STEPS*2,N))
    out={}; models={}
    for policy in ['round_robin','random','adaptive','passive','total_as_direct']:
        S=np.zeros((N,N)); counts=np.zeros(N); trace={}; T=I.copy()
        for t in range(STEPS):
            if policy=='passive':
                if t+1 in [20,40,80,120,240]:
                    cov=np.cov(obs[:2*(t+1)].T)+.01*I; prec=np.linalg.inv(cov); est=-prec/np.diag(prec)[:,None];np.fill_diagonal(est,0);trace[str(t+1)]=score(est,B)
                continue
            if policy=='random':a=rand[t]
            elif policy=='adaptive':
                # one per node initially; then allocate based on estimated inverse sensitivity
                if t<N:a=order[t]
                else:
                    inv=np.linalg.inv(T); sensitivity=np.sum(inv**2,axis=1)*np.sum(inv**2)
                    a=int(np.argmax(sensitivity/(counts+1)/(counts+2)))
            else:a=order[t%N]
            S[:,a]+=TB[:,a]+noise[t,a];counts[a]+=1
            T[:,a]=S[:,a]/counts[a];T[a,a]=1
            if t+1 in [20,40,80,120,240]:
                est=(T-I) if policy=='total_as_direct' else fit(T);trace[str(t+1)]=score(est,B)
        out[policy]=trace;models[policy]=est
    multi=testmulti(r,B,{k:v for k,v in models.items() if k!='total_as_direct' and k!='passive'})
    # Reversal: same interventions and observations, differing memory rules.
    change={}
    for policy in ['cumulative','rolling_6','rolling_12','frozen']:
        queues=[[] for _ in range(N)]; T=I.copy(); trace={}
        for t in range(STEPS):
            a=order[t%N]; true= B if t<120 else C; response=(TB if t<120 else TC)[:,a]+noise[t,a]
            if policy!='frozen' or t<120:
                queues[a].append(response)
                lim=6 if policy=='rolling_6' else 12 if policy=='rolling_12' else STEPS
                queues[a]=queues[a][-lim:];T[:,a]=np.mean(queues[a],axis=0);T[a,a]=1
            if t+1 in [120,140,160,180,200,240]:trace[str(t+1)]=score(fit(T),true)
        change[policy]=trace
    # Interleaved context-dependent worlds, 240 total paired trials, context supplied.
    ctx={}; lab=np.tile([0,1],STEPS//2); actions=np.repeat(np.tile(order,STEPS//(2*N)),2)
    for policy in ['pooled','contextual']:
        S=np.zeros((2,N,N)); counts=np.zeros((2,N)); Ts=np.tile(I,(2,1,1))
        for t,(c,a) in enumerate(zip(lab,actions)):
            k=c if policy=='contextual' else 0; S[k,:,a]+=(TB if c==0 else TC)[:,a]+noise[t,a];counts[k,a]+=1
            Ts[k,:,a]=S[k,:,a]/counts[k,a];Ts[k,a,a]=1
        ctx[policy]=np.mean([score(fit(Ts[c if policy=='contextual' else 0]),b) for c,b in enumerate([B,C])],axis=0).tolist()
    return {'static':out,'change':change,'context':ctx,'multi':multi}

def avg(vals):
    v=vals[0]
    if isinstance(v,dict):return {k:avg([x[k] for x in vals]) for k in v}
    return np.mean(vals,axis=0).tolist()

if __name__=='__main__':
    rows=[]
    for s in SEEDS:
        rows.append(run(s));print('completed',s,flush=True)
    result={'seeds':SEEDS,'n':N,'steps':STEPS,'noise':SIG,'threshold':TH,'metric_order':['F1','precision','recall','weight_RMSE'],'primary':avg(rows[:24]),'replication':avg(rows[24:]),'all':avg(rows),'runs':rows}
    p=Path(__file__).with_name('circumpunct_causal_growth_131_results.json');p.write_text(json.dumps(result,indent=2));print(json.dumps(result['all'],indent=2))
