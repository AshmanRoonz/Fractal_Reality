"""132: discover modules from noisy additive interventions; reuse and audit them.
All interventions are simulated. Matrix B maps x to Bx, x=(I-B)^-1 u.
"""
import numpy as np, networkx as nx, json
from pathlib import Path
from scipy.optimize import linear_sum_assignment
SIG=.18; REPS=36; TH=.22; SEEDS=list(range(13201,13241))
def infer(T,th=TH):
    B=np.eye(len(T))-np.linalg.solve(T.T@T+.001*np.eye(len(T)),T.T)
    np.fill_diagonal(B,0); return np.where(abs(B)>=th,B,0)
def response(B):return np.linalg.inv(np.eye(len(B))-B)
def learn(B,r,k):return infer(response(B)+r.normal(0,SIG/np.sqrt(k),B.shape))
def mse(a,b):return float(np.mean((a-b)**2))
def make(r,modular=True):
    k=int(r.integers(3,6)); sizes=r.integers(4,7,k); n=sum(sizes); p=r.permutation(n); groups=list(np.split(p,np.cumsum(sizes)[:-1])); B=np.zeros((n,n))
    for g in groups:
        for i in range(1,len(g)):
            B[g[i],g[i-1]]=r.uniform(.65,.9)
        for i in range(2,len(g)):
            for j in range(i-1):
                if r.random()<.70:B[g[i],g[j]]=r.uniform(.42,.75)*r.choice([-1,1],p=[.2,.8])
    def cross(order):
        C=np.zeros_like(B)
        for i,j in zip(order[:-1],order[1:]): C[groups[j][0],groups[i][-1]]=r.uniform(.24,.38)
        return C
    if modular:
        a=r.permutation(k); C1=cross(a); C2=cross(a[::-1]); C3=cross(r.permutation(k))
    else:
        # unstructured DAG, comparable size but no planted module partition
        B[:]=0; order=r.permutation(n)
        for i in range(1,n):
            for j in range(i):
                if r.random()<min(1,4/n): B[order[i],order[j]]=r.uniform(.4,.85)*r.choice([-1,1])
        C1=C2=C3=np.zeros_like(B)
    return B, [C1,C2,C3],groups

def discover(A):
    G=nx.from_numpy_array(abs(A)+abs(A.T)); groups=nx.community.louvain_communities(G,seed=7,weight='weight',resolution=1.)
    return [np.array(sorted(g)) for g in groups],nx.community.modularity(G,groups,weight='weight')
def overlap(g,h,n):
    m=np.array([[len(set(x)&set(y)) for y in h] for x in g]); i,j=linear_sum_assignment(-m);return float(m[i,j].sum()/n)
def exact(g,h):return {frozenset(x) for x in g}=={frozenset(x) for x in h}
def cut(A,g):
    labels=np.zeros(len(A),int)
    for i,x in enumerate(g):labels[x]=i
    return labels[:,None]!=labels[None,:]
def reduction(B,groups,query):
    mask=cut(B,groups); ext=(abs(B)*mask)>1e-12; ports=np.unique(np.r_[query,np.where(ext.any(0)|ext.any(1))[0]]); h=np.setdiff1d(np.arange(len(B)),ports)
    R=B[np.ix_(ports,ports)].copy()
    if len(h):R+=B[np.ix_(ports,h)]@np.linalg.solve(np.eye(len(h))-B[np.ix_(h,h)],B[np.ix_(h,ports)])
    return ports,response(R)
def run(seed):
    r=np.random.default_rng(seed); B,cs,gs=make(r); n=len(B);k=len(gs);C1,C2,C3=cs
    # Each context uses independent measurements. No group labels used for discovery.
    A1=learn(B+C1,r,REPS);A2=learn(B+C2,r,REPS);A=(A1+A2)/2
    # take union of graph evidence for boundary discovery, use average absolute magnitudes
    G=(abs(A1)+abs(A2))/2; pred,mod=discover(G); rand=list(np.split(r.permutation(n),np.cumsum([len(g) for g in pred])[:-1]));
    # infer ports from crossing edges in the union of both learned graphs
    mask=cut(G,pred); ex=(G*mask)>TH/2; ports=np.where(ex.any(0)|ex.any(1))[0]; trueports=np.array([v for g in gs for v in (g[0],g[-1])]);
    # new external wiring supplied; retain learned internal connections by discovered partition
    inner=A.copy();inner[mask]=0; new=inner+C3; true=B+C3; scratch=learn(true,r,2); frozen=A1; q=np.sort(trueports); ref=response(true)[np.ix_(q,q)]
    p,R=reduction(new,pred,q); loc=np.searchsorted(p,q); red=R[np.ix_(loc,loc)]; full=response(new)[np.ix_(q,q)]
    pr,rr=reduction(new,rand,q)
    result={'n':n,'k':k,'found':len(pred),'exact':int(exact(gs,pred)),'overlap':overlap(gs,pred,n),'random_overlap':overlap(gs,rand,n),'modularity':mod,'port_recall':len(set(ports)&set(trueports))/len(trueports),'port_precision':len(set(ports)&set(trueports))/max(1,len(ports)),'reduced_n':len(p),'random_reduced_n':len(pr),'transfer_mse':{'reused':mse(red,ref),'scratch':mse(response(scratch)[np.ix_(q,q)],ref),'frozen':mse(response(frozen)[np.ix_(q,q)],ref)},'equivalence':float(np.max(abs(red-full))),'internal_edges':int(np.count_nonzero(B)), 'training_probes':2*n*REPS,'scratch_probes':2*n}
    # Audit on exact recovered partitions only; local actuator access is supplied.
    if exact(gs,pred):
        # use known direction of boundary ports from actual supplied external wiring in both contexts
        f=int(r.integers(k)); g=gs[f]; changed=B.copy(); changed[g[-1],g[-2]]*=.15; target=changed+C3
        # measure all external ports for all input stimuli, using same samples across policies
        inp=np.array([g[0] for g in gs]); out=np.array([g[-1] for g in gs]); U=np.eye(n)[:,inp]; X=response(target)@U
        # independent sensor noise averaged over 12 repetitions per input
        Xobs=X+r.normal(0,.05/np.sqrt(12),X.shape)
        gains=np.array([response(inner[np.ix_(g,g)])[-1,0] for g in gs]); res=np.sqrt(np.mean((Xobs[out]-gains[:,None]*Xobs[inp])**2,axis=1)); chosen=int(np.argmax(res)); random=int(r.integers(k))
        repairs=[learn(changed[np.ix_(g,g)],r,12) for g in gs]
        def update(ids):
            z=inner.copy()
            for j in ids:z[np.ix_(gs[j],gs[j])]=repairs[j]
            return mse(response(z+C3)[np.ix_(q,q)],response(target)[np.ix_(q,q)])
        # Exact port-invisible internal changes: change two output weights orthogonal to input response.
        local=B[np.ix_(g,g)]; x=response(local)[:,0]; v=x[1:3]; delta=np.array([v[1],-v[0]]);delta*=.5/max(np.linalg.norm(delta),1e-12); hidden=B.copy();hidden[g[-1],g[1:3]]+=delta
        result['audit']={'correct':int(chosen==f),'random_correct':int(random==f),'before':update([]),'targeted':update([chosen]),'random':update([random]),'full':update(range(k)),'targeted_probes':12*len(gs[chosen]),'random_probes':12*len(gs[random]),'full_probes':12*n,'screening_probes':12*k,'hidden_port_difference':float(np.max(abs(response(hidden+C3)[np.ix_(q,q)]-response(B+C3)[np.ix_(q,q)]))),'hidden_internal_difference':float(np.linalg.norm(hidden-B)),'chosen':chosen,'fault':f}
    # unstructured control: modularity alone can produce communities in random graphs
    B0,_,g0=make(r,False); pred0,mod0=discover(abs(learn(B0,r,REPS))); result['control']={'found':len(pred0),'modularity':mod0,'overlap_arbitrary_partition':overlap(g0,pred0,len(B0))}
    return result

def mean(rows):
    return {k:(mean([r[k] for r in rows if k in r]) if isinstance(v,dict) else float(np.mean([r[k] for r in rows if k in r]))) for k,v in rows[0].items() if k not in ('audit','chosen','fault')}
if __name__=='__main__':
    rows=[]
    for s in SEEDS:
        rows.append(run(s)); print('completed',s,'exact',rows[-1]['exact'],flush=True)
    def summarize(rows):
        a=[r['audit'] for r in rows if 'audit'in r];return {**mean(rows),'audit_n':len(a),'audit':mean(a) if a else {}}
    result={'seeds':SEEDS,'training_repeats_per_node_per_context':REPS,'noise':SIG,'primary':summarize(rows[:28]),'replication':summarize(rows[28:]),'all':summarize(rows),'runs':rows}
    Path(__file__).with_name('circumpunct_causal_wholes_132_results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result['all'],indent=2))
