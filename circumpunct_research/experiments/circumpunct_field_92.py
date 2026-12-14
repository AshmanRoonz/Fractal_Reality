"""Experiment 92: graph wave propagation through learned surfaces from experiment 91.
Finite graph Schrodinger model, not Maxwell electromagnetism. Calibrated impulse
responses form a dictionary for locating historical sources from tip signals.
Run alongside experiments 90 and 91 modules."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np, json
from pathlib import Path
from circumpunct_surface_91 import run
O=Path(__file__).parent

def graph(e,vol=True):
    layers=e['layers']; L=len(layers); K=len(e['xy']); R=3
    nodes=[(t,r,k) for t in range(L) for r in (range(1,R+1) if vol else [R]) for k in layers[t]['occupied']]
    if vol:nodes += [(t,0,-1) for t in range(L)]
    ids={v:i for i,v in enumerate(nodes)};A=np.zeros((len(nodes),len(nodes)))
    def link(x,y,w):
        if x in ids and y in ids:A[ids[x],ids[y]]=A[ids[y],ids[x]]=w
    for t,row in enumerate(layers):
        for r in (range(1,R+1) if vol else [R]):
            for a,b in row['edges']:link((t,r,a),(t,r,b),.8)
            for k in row['occupied']:
                link((t,r,k),(t+1,r,k),1.)
                if vol:link((t,r,k),(t,r-1,k) if r>1 else (t,0,-1),1. if r>1 else 1/np.sqrt(K))
        if vol:link((t,0,-1),(t+1,0,-1),1.)
    H=np.diag(A.sum(1))-A
    src=[ids[(t,R,k)] for t in range(L-1) for k in layers[t]['occupied']]
    tip=[ids[(L-1,R,k)] for k in layers[-1]['occupied']]
    axis=[ids[(L-1,0,-1)]] if vol else []
    return H,nodes,src,tip,axis

def impulse(H,src,obs,times):
    d,Q=np.linalg.eigh(H); ph=np.exp(-1j*np.outer(times,d));
    return np.einsum('ok,tk,sk->tos',Q[obs],ph,Q[src],optimize=True).reshape(-1,len(src))

def unit(D):return D/np.maximum(np.linalg.norm(D,axis=0),1e-14)
def scores(D,y):return np.abs(unit(D).conj().T@y)
def retrieval(D,rng,noise,repeat=6,abs_only=False,model=None):
    hits=0;total=0
    for j in range(D.shape[1]):
        for _ in range(repeat):
            mask=rng.random(D.shape[0])<.5
            a=D[mask,j]; sig=np.linalg.norm(a)/np.sqrt(len(a));y=a+noise*sig*(rng.normal(size=len(a))+1j*rng.normal(size=len(a)))/np.sqrt(2)
            B=(D if model is None else model)[mask]
            if abs_only:B=np.abs(B);y=np.abs(y)
            hits+=int(np.argmax(scores(B,y))==j);total+=1
    return hits/total

def pairs(D,rng,noise=.5,repeat=240):
    h1=h2=0
    for _ in range(repeat):
        p=rng.choice(D.shape[1],2,replace=False);mask=rng.random(D.shape[0])<.5;B=unit(D[mask]);
        amp=np.array([1,np.exp(1j*rng.uniform(0,2*np.pi))]);y=B[:,p]@amp
        y+=noise*np.linalg.norm(y)/np.sqrt(len(y))*(rng.normal(size=len(y))+1j*rng.normal(size=len(y)))/np.sqrt(2)
        s=scores(B,y);top=np.argsort(s)[-2:];h1+=int(set(top)==set(p))
        j=int(np.argmax(s));res=y-B[:,j]*np.vdot(B[:,j],y);s2=scores(B,res);s2[j]=-1;k=int(np.argmax(s2));h2+=int({j,k}==set(p))
    return h1/repeat,h2/repeat

def main():
    times=np.arange(1,17,.5); rows=[]; example=None
    for s in range(16):
        r,e=run(92000+s,'ring',.04)
        if not r['cylinder'] or len(e['xy'])!=8: print('excluded',s,r['cylinder'],len(e['xy']),flush=True);continue
        H,nodes,src,tip,axis=graph(e);Hs,ns,ss,ts,_=graph(e,False)
        D=impulse(H,src,tip,times);Ds=impulse(Hs,ss,ts,times);Da=impulse(H,src,axis,times)
        rng=np.random.default_rng(100000+s)
        vals={'seed':92000+s,'nodes':len(nodes),'sources':len(src),'surface_nodes':len(ns)}
        for name,noise in [('clean',0),('moderate',.5),('high',1.5)]:
            for method,B,abs_only,model in [('volume',D,False,None),('surface',Ds,False,None),('amplitude',D,True,None),('axis',Da,False,None),('mismatched',D,False,Ds)]:
                vals[name+'_'+method]=retrieval(B,np.random.default_rng(110000+s),noise,abs_only=abs_only,model=model)
        vals['pair_top2'],vals['pair_residual']=pairs(D,rng)
        d,Q=np.linalg.eigh(H);j=src[0];p=Q@(np.exp(-1j*10*d)*Q[j]);vals['energy_error']=float(abs(np.vdot(p,p).real-1))
        q=Q@(np.exp(-1j*10*d)*(Q[src[0]]-Q[src[1]]));p2=Q@(np.exp(-1j*10*d)*Q[src[1]]);vals['superposition_error']=float(np.max(np.abs(q-(p-p2))))
        rows.append(vals);print(vals,flush=True)
        if example is None:example=(H,nodes,src,tip,D,times,e)
    def agg(rr):return {k:float(np.mean([r[k] for r in rr])) for k in rr[0] if k!='seed'}
    result={'primary':agg([r for r in rows if r['seed']<92012]),'replication':agg([r for r in rows if r['seed']>=92012]),'trials':rows,'attempted':16,'noise_definition':'complex RMS additive noise / observed signal RMS; half samples masked','time_samples':times.tolist()}
    (O/'circumpunct_field_92_results.json').write_text(json.dumps(result,indent=2));print('SUMMARY',json.dumps({k:v for k,v in result.items() if k!='trials'}),flush=True)
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    H,nodes,src,tip,D,times,e=example;fig,ax=plt.subplots(1,3,figsize=(15,4.7));j=0
    im=ax[0].imshow(np.abs(D[:,j]).reshape(len(times),len(tip)).T,aspect='auto',origin='lower',extent=[times[0],times[-1],-.5,len(tip)-.5]);ax[0].set(xlabel='Time after pulse',ylabel='Tip sensor',title='Measured wave amplitude');fig.colorbar(im,ax=ax[0],fraction=.045)
    for key,label in [('volume','Volume, complex'),('surface','Surface only'),('amplitude','Volume, magnitude only'),('axis','Axis only'),('mismatched','Wrong calibration')]:ax[1].plot([0,.5,1.5],[100*result['primary'][n+'_'+key] for n in ('clean','moderate','high')],marker='o',label=label)
    ax[1].set(xlabel='Relative noise RMS',ylabel='Source identification (%)',ylim=(0,105),title='Half of samples visible');ax[1].legend(fontsize=8)
    ax[2].bar(['Two largest\nscores','Residual\nsubtraction'],[100*result['primary']['pair_top2'],100*result['primary']['pair_residual']]);ax[2].set(ylabel='Both locations correct (%)',ylim=(0,105),title='Two simultaneous sources')
    fig.suptitle('Experiment 92 | calibrated waves on a learned cable graph');fig.tight_layout();fig.savefig(O/'circumpunct_field_92.png',dpi=160)
if __name__=='__main__':main()
