import numpy as np, json, pathlib
from scipy.optimize import minimize_scalar
from scipy.signal import find_peaks
from scipy.optimize import linear_sum_assignment
P=pathlib.Path(__file__).parent
N=384; V=128; H=128; L=N+V+H; BLOCKS=8; SEEDS=12
FMIN=.018; FMAX=.43; THRESH=.012; MAXMODES=4

def design(t,fs):
    t=np.asarray(t); f=np.asarray(fs)
    a=2*np.pi*t[:,None]*f[None,:]
    return np.column_stack((np.ones(len(t)),np.cos(a),np.sin(a)))
def fit(y,fs):
    return np.linalg.lstsq(design(np.arange(len(y)),fs),y,rcond=None)[0]
def pred(b,fs,t):
    # real part of independently rotating complex modes
    k=len(fs); t=np.asarray(t)
    return b[0]+np.real(np.exp(2j*np.pi*t[:,None]*np.asarray(fs))@(b[1:k+1]-1j*b[k+1:]))
def prob(v):return np.clip((v+1)/2,.001,.999)
def score(y,v):return np.mean((y-v)**2)
def refine(y,fs,passes=1):
    fs=list(fs); n=len(y)
    for _ in range(passes):
        for j,f in enumerate(fs):
            lo=max(FMIN,f-1/n); hi=min(FMAX,f+1/n)
            def loss(v):
                z=fs.copy();z[j]=v
                if any(abs(v-q)<2/n for i,q in enumerate(z) if i!=j):return 10.
                return score(y,pred(fit(y,z),z,np.arange(n)))
            res=minimize_scalar(loss,bounds=(lo,hi),method='bounded',options={'xatol':1e-7})
            if res.fun<loss(f):fs[j]=float(res.x)
    return fs

def candidates(res,fs,registry):
    n=len(res); nfft=4096
    freq=np.fft.rfftfreq(nfft); mag=np.abs(np.fft.rfft(res*np.hanning(n),nfft))
    ix=find_peaks(mag)[0]; ix=ix[(freq[ix]>=FMIN)&(freq[ix]<=FMAX)]
    ordered=ix[np.argsort(mag[ix])[::-1]][:8]
    pool=list(freq[ordered])+list(registry)
    pool=[float(f) for f in pool if all(abs(f-q)>2/n for q in fs)]
    if not pool:return []
    # correlation with residual ranks possible new modes, including retained ones
    val=np.abs(np.exp(-2j*np.pi*np.asarray(pool)[:,None]*np.arange(n))@res)
    return [pool[i] for i in np.argsort(val)[::-1][:3]]

def discover(y,registry=(),validated=True):
    a=y[:N]; v=y[N:N+V]; fs=[]; vt=np.arange(N,N+V)
    best=score(v,pred(fit(a,fs),fs,vt))
    for _ in range(MAXMODES if validated else 3):
        residual=a-pred(fit(a,fs),fs,np.arange(N)); pool=candidates(residual,fs,registry)
        if not pool:break
        options=[]
        for f in pool[:(3 if validated else 1)]:
            z=fs+[f]; loss=score(v,pred(fit(a,z),z,vt)); options.append((loss,z))
        loss,z=min(options,key=lambda p:p[0])
        if validated and best-loss<THRESH:break
        best,fs=loss,refine(a,z)
    fs=refine(y,fs,1)
    return fs,fit(y,fs)

def ar_forecast(y):
    l=48; X=np.lib.stride_tricks.sliding_window_view(y,l+1); A=np.column_stack((np.ones(len(X)),X[:,:-1])); reg=np.eye(l+1)*10;reg[0,0]=0
    b=np.linalg.solve(A.T@A+reg,A.T@X[:,-1]); q=list(y)
    for _ in range(H):q.append(float(np.clip(b[0]+np.dot(b[1:],q[-l:]),-1,1)))
    return np.array(q[-H:])

def frequencies(rng):
    while True:
        f=np.sort(rng.uniform(.025,.38,3))
        if np.min(np.diff(f))>.04:return f

def generate(seed,kind):
    rng=np.random.default_rng(seed); f1=frequencies(rng); f2=frequencies(rng)
    while np.min(abs(f1[:,None]-f2[None,:]))<.015:f2=frequencies(rng)
    for k in range(BLOCKS):
        f=f2 if kind=='shift' and k>=4 else f1; t=np.arange(L)
        phase=rng.uniform(0,2*np.pi,3); amps=np.array([.42,.32,.20])
        latent=np.cos(2*np.pi*t[:,None]*f+phase)@amps
        if kind=='noise':latent*=0; truth=[]
        elif kind=='transient':latent[N:]=0;truth=[]
        else:truth=f.tolist()
        bits=(rng.random(L)<(latent+1)/2).astype(float)*2-1
        yield bits,truth,latent,f.tolist()

def match(fs,truth):
    if not fs or not truth:return 0
    d=abs(np.array(fs)[:,None]-np.array(truth)[None,:]); i,j=linear_sum_assignment(d)
    return int(np.sum(d[i,j]<.003))

def run():
    rows=[]; trace=[]; kinds=['stable','shift','noise','transient']; methods=['adaptive','fresh','unvalidated','ar48','mean','oracle']
    for seed in range(SEEDS):
        for kind in kinds:
            registry=[]
            for k,(bits,truth,latent,source) in enumerate(generate(117000+seed,kind)):
                y=bits[:N+V]; target=bits[N+V:]; t=np.arange(N+V,L); predictions={}; freqs={}
                for m,reg,valid in [('adaptive',registry,True),('fresh',[],True),('unvalidated',[],False)]:
                    fs,b=discover(y,reg,valid);freqs[m]=fs;predictions[m]=pred(b,fs,t)
                for f in freqs['adaptive']:
                    if not registry or min(abs(f-q) for q in registry)>.003:registry.append(f)
                # Retain frequency identities; active set is newly verified per block.
                predictions['ar48']=ar_forecast(y);predictions['mean']=np.full(H,np.mean(y));predictions['oracle']=pred(fit(y,truth),truth,t);freqs['oracle']=truth
                for m in methods:
                    v=predictions[m]; p=prob(v); fs=freqs.get(m,[])
                    rows.append(dict(seed=seed,kind=kind,block=k,method=m,brier=float(np.mean((p-(target+1)/2)**2)),accuracy=float(np.mean((p>=.5)==(target>0))),latent_mse=float(score(latent[N+V:],v)),found=len(fs),matched=match(fs,truth),true=len(truth),registry=len(registry) if m=='adaptive' else 0))
                if seed==0:trace.append(dict(kind=kind,block=k,truth=truth,source=source,active=freqs['adaptive'],registry=registry.copy(),bits=bits.astype(int).tolist(),forecast=predictions['adaptive'].tolist(),latent=latent.tolist()))
        (P/'circumpunct_self_tuning_117_checkpoint.json').write_text(json.dumps({'rows':rows,'trace':trace})); print('completed seeds',seed+1,flush=True)
    def aggregate(r):
        return {**{a:float(np.mean([x[a] for x in r])) for a in ['brier','accuracy','latent_mse','found','matched','true','registry']},'precision':sum(x['matched'] for x in r)/max(1,sum(x['found'] for x in r)),'recall':sum(x['matched'] for x in r)/max(1,sum(x['true'] for x in r)),'any_active':float(np.mean([x['found']>0 for x in r])),'blocks':len(r)}
    summary={}
    for split,seedrange in [('all',range(SEEDS)),('primary',range(8)),('replication',range(8,12))]:
        summary[split]={kind:{m:aggregate([x for x in rows if x['seed'] in seedrange and x['kind']==kind and x['method']==m]) for m in methods} for kind in kinds}
    summary['shift_blocks']={str(k):{m:aggregate([x for x in rows if x['kind']=='shift' and x['block']==k and x['method']==m]) for m in methods} for k in range(BLOCKS)}
    # Check the complex oscillator synthesis against real sine/cosine design.
    f=[.07,.19,.31]; b=np.arange(7)*.13; tt=np.arange(128)
    check=float(np.max(np.abs(pred(b,f,tt)-design(tt,f)@b)))
    result={'parameters':dict(seeds=SEEDS,blocks=BLOCKS,train=N,validation=V,forecast=H,threshold=THRESH),'summary':summary,'synthesis_max_abs_error':check,'rows':rows}
    (P/'circumpunct_self_tuning_117_results.json').write_text(json.dumps(result,indent=2));(P/'circumpunct_self_tuning_117_trace.json').write_text(json.dumps(trace))
    for kind in kinds:
        print(kind)
        for m,a in summary['all'][kind].items():print(m, 'brier',round(a['brier'],5),'acc',round(a['accuracy'],4),'found',round(a['found'],3),'prec',round(a['precision'],3),'recall',round(a['recall'],3),'active',round(a['any_active'],3))
    print('synthesis check',check)
if __name__=='__main__':run()
