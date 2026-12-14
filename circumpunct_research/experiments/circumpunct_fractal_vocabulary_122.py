import numpy as np, json, collections, pathlib
P=pathlib.Path(__file__).parent
# Predictive discovery over a clean categorical event stream, with a raw binary front-end check.
# Training, validation and test are contiguous and disjoint; only train/validation select structure.

def predict(x,phase,order=2):
    n=len(x); A=int(x.max())+1; K=int(phase.max())+1
    t=np.arange(order,n); y=x[t]; c=x[t-1] if order==1 else x[t-1]*A+x[t-2]; C=A**order
    a=int(.6*len(t)); b=int(.8*len(t)); idx=(phase[t]*C+c)*A+y
    counts=np.bincount(idx[:a],minlength=K*C*A).reshape(K,C,A)
    pooled=counts.sum(0); uni=(pooled.sum(0)+.5);uni/=uni.sum()
    back=(pooled+3*uni)/(pooled.sum(1,keepdims=True)+3)
    pr=(counts+3*back[None])/(counts.sum(2,keepdims=True)+3)
    loss=-np.log2(pr[phase[t],c,y]); return loss,t,a,b

def candidates(x):
    n=len(x);t=np.arange(n); base,tt,a,b=predict(x,np.zeros(n,int)); flat=base[a:b].mean(); rows=[]
    for L in range(2,9):
        ph=t%L; loss,tt,a,b=predict(x,ph); means=[loss[a:b][ph[tt[a:b]]==j].mean() for j in range(L)]
        offset=int(np.argmax(means)); bd=np.arange(offset,n,L); rows.append((float(loss[a:b].mean()),'fixed',L,offset,bd,float(loss[b:].mean())))
    # Candidate resets from high outgoing conditional entropy of observed token (causal).
    A=int(x.max())+1; stop=int(.6*n); tr=np.bincount(x[:stop-1]*A+x[1:stop],minlength=A*A).reshape(A,A)+.2
    pr=tr/tr.sum(1,keepdims=True); H=-(pr*np.log2(pr)).sum(1); used=np.bincount(x[:stop],minlength=A)>=10
    ranks=np.unique(np.round(H[used],10));
    for threshold in (ranks[:-1]+ranks[1:])/2:
        ends=H>=threshold; bd=np.r_[0,np.flatnonzero(ends[x[:-1]])+1]; gaps=np.diff(bd)
        if len(gaps)<50 or np.mean(gaps)<1.8 or np.mean(gaps)>8 or np.percentile(gaps,90)>12:continue
        phase=np.minimum(t-np.maximum.accumulate(np.where(np.r_[True,ends[x[:-1]]],t,0)),8)
        loss,tt,a,b=predict(x,phase); rows.append((float(loss[a:b].mean()),'variable',int(ends.sum()),float(threshold),bd,float(loss[b:].mean())))
    # smallest fixed model within .04 bits of best, prefer it over a variable model if comparable.
    best=min(r[0] for r in rows); chosen=min([r for r in rows if r[0]<=best+.04],key=lambda r:(r[1]!='fixed',r[2],r[0]))
    return chosen,float(flat),float(base[b:].mean()),[(r[1],r[2],r[3],r[0]) for r in rows]

def generate(r,mode):
    if mode=='iid':return r.integers(0,8,24000),[],[]
    if mode=='periodic':return np.tile([0,1,2,3],6000),[],[]
    levels=[]; A=8; Ls=[]
    for lev in range(3):
        L=int(r.integers(3,6) if lev==0 else r.integers(2,5)); Ls.append(L); M=6; vocab=[]
        while len(vocab)<M:
            if mode=='variable' and lev==0:
                l=int(r.integers(3,7)); p=tuple(r.integers(0,6,l-1))+ (int(r.integers(6,8)),)
            else:p=tuple(r.integers(0,A,L))
            if p not in vocab:vocab.append(p)
        levels.append(vocab);A=M
    top=r.integers(0,6,1100); seq=top; spans=[None]*3
    # Expand with labels for evaluation only; bottom-up spans in original event coordinates.
    base=[]; truths=[[],[],[]]
    def expand(lev,k):
        start=len(base)
        if lev==0:base.extend(levels[0][k])
        else:
            for c in levels[lev][k]:expand(lev-1,c)
        truths[lev].append((start,len(base),int(k)))
    for k in top:expand(2,k)
    return np.array(base),levels,truths

def run(seed,mode,raw=False):
    r=np.random.default_rng(seed); x,vocab,truth=generate(r,mode); original=x.copy(); nbits=0
    if raw:
        # Each symbolic event encoded as a sinusoid in binary input. Adjacent equal tokens cannot be separated without a clock.
        # Alternating register by event parity prevents identical adjacent physical frequencies; receiver discards register.
        from circumpunct_recursive_perception_120 import perceive,FRAME,BASE
        # Use shorter prefix at a complete top boundary to bound memory.
        limit=truth[-1][min(149,len(truth[-1])-1)][1];x=x[:limit];original=x.copy();truth=[[z for z in lev if z[1]<=limit] for lev in truth]
        # Direct frame-aligned event duration is supplied here; use spectral extraction per event, not autonomous boundaries.
        L=384;t=np.arange(L); arr=np.where(r.random((len(x),L))<(1+.82*np.cos(2*np.pi*(.055*2**(x[:,None]/5))*t+r.uniform(0,2*np.pi,(len(x),1))))/2,1,-1)
        nbits=arr.size; spec=abs(np.fft.rfft(arr*np.hanning(L),n=2048,axis=1)); f=np.argmax(spec[:,int(.04*2048):int(.19*2048)],axis=1)+int(.04*2048);x=np.clip(np.rint(5*np.log2(f/2048/.055)).astype(int),0,7)
    spans=np.c_[np.arange(len(x)),np.arange(1,len(x)+1)]; n=len(x); rows=[]; hist=[]
    # Do not supply depth, motif length, alignment, vocabulary size or truth to learner.
    for lev in range(5):
        if len(x)<250 or int(x.max())>32:break
        # remap categorical labels to compact IDs
        _,x=np.unique(x,return_inverse=True)
        ch,flat,flat_test,allc=candidates(x); val,kind,L,off,bd,test=ch
        improve=flat-val; row=dict(level=lev+1,kind=kind,scale=L,offset=off,val_gain=float(improve),test_gain=float(flat_test-test),input_tokens=len(x),flat_test=float(flat_test),model_test=float(test))
        if improve<.065:row['accepted']=False;rows.append(row);break
        row['accepted']=True; bd=np.unique(np.r_[bd,len(x)]); bd=bd[bd>=0]; a=int(.6*len(x)); tr=collections.Counter(tuple(x[i:j]) for i,j in zip(bd[:-1],bd[1:]) if j<=a)
        # Train vocabulary only, preserve unrecognized units as single unknown tokens; evaluate coverage separately.
        dictionary={k:i for i,(k,c) in enumerate(tr.most_common()) if c>=max(5,.006*sum(tr.values()))}; unknown=len(tr)+1
        new=[]; ss=[]; covered=[]
        for i,j in zip(bd[:-1],bd[1:]):
            k=tuple(x[i:j]);new.append(dictionary.get(k,unknown));ss.append((int(spans[i,0]),int(spans[j-1,1])));covered.append(k in dictionary)
        ss=np.array(ss); testmask=ss[:,0]>=int(.8*n); pred={tuple(s) for s in ss[testmask]}; true={(i,j) for i,j,k in truth[lev] if i>=int(.8*n)} if lev<len(truth) else set(); hit=len(pred&true)
        # Correct dictionary type = a recurring true full expansion in raw event space, independent of symbolic IDs.
        true_types={tuple(original[i:j]) for i,j,k in truth[lev] if j<=int(.6*n)} if lev<len(truth) else set(); found={tuple(original[i:j]) for (i,j),ok in zip(ss,covered) if ok and j<=int(.6*n)}
        row.update(vocab=len(dictionary),boundary_precision=hit/max(1,len(pred)),boundary_recall=hit/max(1,len(true)),vocab_precision=len(found&true_types)/max(1,len(found)),vocab_recall=len(found&true_types)/max(1,len(true_types)),test_coverage=float(np.mean(np.array(covered)[testmask])) if testmask.any() else 0,output_tokens=len(new));rows.append(row)
        hist.append(dict(level=lev+1,examples=[list(k) for k in list(dictionary)[:12]],candidate_scores=allc,segments=ss[:30].tolist()))
        x=np.array(new);spans=ss
    return dict(seed=seed,mode=mode,raw=raw,events=n,bits=nbits,levels=rows,example=hist if seed==12201 else None,raw_event_accuracy=float(np.mean(original==x)) if False else None)

def main():
    rows=[]
    for seed in range(12201,12225):
        for mode in ['fixed','variable','iid','periodic']:
            a=run(seed,mode);rows.append(a)
        if seed<12209:rows.append(run(seed,'fixed',True))
        print(seed,[(a['mode'],a['raw'],[(b['kind'],b['scale'],round(b['val_gain'],3),round(b.get('boundary_recall',0),2)) for b in a['levels']]) for a in rows[-(5 if seed<12209 else 4):]],flush=True)
        (P/'circumpunct_fractal_vocabulary_122_results.json').write_text(json.dumps(rows,indent=2,default=lambda o:o.item()))
if __name__=='__main__':main()
