"""RCI R7: hidden change localization and residual-driven specialist discovery.
Run: python rci_discovery.py --out results --worlds 400
Dependencies: numpy. All comparisons use matched worlds and pre-generated noise.
"""
import argparse, csv, json
from pathlib import Path
import numpy as np


def localization(n, seed=72103):
    rng=np.random.default_rng(seed); m=8; steps=80; noise=.06
    parity=np.array([i.bit_count()%2 for i in range(16)],dtype=np.int8)
    contexts=np.array([[0,1,2],[0,3,4],[1,3,5],[2,4,6],[0,5,7],[1,6,7],[2,3,7],[4,5,6]])
    old=rng.integers(1,16,(n,m)); changed=rng.integers(0,m,n)
    new=rng.integers(1,15,n); new+=new>=old[np.arange(n),changed]
    # Hypotheses: no change, or one of 14 alternative masks for one module.
    mods=np.r_[-1,np.repeat(np.arange(m),14)]; H=len(mods)
    alt=np.zeros((n,H),dtype=int)
    for i in range(m):
        v=np.broadcast_to(np.arange(1,15),(n,14)).copy();v+=v>=old[:,i,None];alt[:,1+i*14:1+(i+1)*14]=v
    hmask=np.broadcast_to(old[:,None,:],(n,H,m)).copy()
    for i in range(m): hmask[:,1+i*14:1+(i+1)*14,i]=alt[:,1+i*14:1+(i+1)*14]
    actual=old.copy();actual[np.arange(n),changed]=new
    x=rng.integers(0,16,(steps,n,m)); context=rng.integers(0,len(contexts),(steps,n))
    rootavail=rng.random((steps,n))<.25; rootavail &= context!=0 # target context has no upper feedback
    probeavail=rng.random((steps,n))<.25
    rootnoise=rng.random((steps,n))<noise; localnoise=rng.random((steps,n,m))<noise
    uniform=rng.integers(0,m,(steps,n)); ix=np.arange(n)
    affected=np.isin(changed,contexts[0]); rows=[]
    for policy in ['frozen','root_only','uniform','entropy','oracle']:
        post=np.full((n,H),.65/(H-1));post[:,0]=.35
        correct=np.zeros(n);target=np.zeros(n);tn=np.zeros(n);early=np.zeros(n);en=np.zeros(n);loc=np.zeros(n);probes=np.zeros(n);hit=np.zeros(n)
        for t in range(steps):
            bits=parity[hmask & x[t,:,None,:]]
            truebits=parity[actual & x[t]]
            selected=contexts[context[t]]
            hyp=np.bitwise_xor.reduce(np.take_along_axis(bits,selected[:,None,:],axis=2),axis=2)
            true=np.bitwise_xor.reduce(np.take_along_axis(truebits,selected,axis=1),axis=1)
            pred=(post*hyp).sum(1)>=.5; ok=pred==true; correct+=ok
            is_target=context[t]==0;target+=ok & is_target;tn+=is_target
            if t<30:early+=ok & is_target;en+=is_target
            if policy!='frozen':
                observed=true^rootnoise[t]; likelihood=np.where(hyp==observed[:,None],1-noise,noise)
                post*=np.where(rootavail[t,:,None],likelihood,1);post/=post.sum(1,keepdims=True)
            if policy in ('uniform','entropy','oracle'):
                # Local observation selected using only current posterior and inputs, no location hint.
                q=np.einsum('nh,nhm->nm',post,bits)
                j=uniform[t] if policy=='uniform' else changed if policy=='oracle' else np.argmax(q*(1-q),axis=1)
                observed=truebits[ix,j]^localnoise[t,ix,j]
                like=np.where(bits[ix,:,j]==observed[:,None],1-noise,noise)
                post*=np.where(probeavail[t,:,None],like,1);post/=post.sum(1,keepdims=True)
                probes+=probeavail[t];hit+=probeavail[t]&(j==changed)
            pm=post[:,1:].reshape(n,m,14).sum(2);loc+=np.argmax(pm,axis=1)==changed
        for i in range(n):rows.append(dict(world=i,policy=policy,affected=int(affected[i]),accuracy=correct[i]/steps,target_correct=int(target[i]),target_count=int(tn[i]),early_correct=int(early[i]),early_count=int(en[i]),localization=loc[i]/steps,probes=int(probes[i]),hits=int(hit[i])))
    return rows


def discovery(n,seed=72104):
    rng=np.random.default_rng(seed); pairs=[(i,j,g) for i in range(4,8) for j in range(i+1,8) for g in range(3)]
    # Candidate feature grammar: null, XOR, AND, OR of raw channels not used by existing anchors.
    # No candidate specialist is initially active. Its parameters must be inferred and validated.
    inputs=np.arange(256);b=(inputs[:,None]>>np.arange(8))&1
    library=np.column_stack([np.zeros(256,dtype=int)]+[b[:,i]^b[:,j] if g==0 else b[:,i]&b[:,j] if g==1 else b[:,i]|b[:,j] for i,j,g in pairs]); H=library.shape[1]
    rows=[]
    for world in range(n):
        novelty=world%3!=0; hidden=int(rng.integers(1,H)) if novelty else 0
        # Three contexts supply residual evidence, fourth is untouched control; two new contexts test reuse.
        x=rng.integers(0,256,(4,64)); active=np.array([hidden,hidden,hidden,0]); clean=library[x,active[:,None]]
        # Residual is y XOR existing anchor; no hidden-feature labels are supplied independently.
        obs=clean ^ (rng.random(clean.shape)<.08)
        # Training only: pool residuals from contexts whose existing anchor has substantial error.
        selected=np.mean(obs[:,:24],axis=1)>.16
        if selected.any():
            errors=np.sum(library[x[selected,:24]]!=obs[selected,:24,None],axis=(0,1)); proposed=1+int(np.argmin(errors[1:]))
        else: proposed=0
        # Held-out validation: require >=4 fewer errors than old anchor in >=2 contexts, and <= 25% error.
        val=obs[:,24:48]; pred=library[x[:,24:48],proposed]; olderr=val.sum(1); newerr=(pred!=val).sum(1)
        good=(olderr-newerr>=4)&(newerr<=6); accepted=proposed!=0 and good.sum()>=2
        shared=proposed if accepted else 0
        # Few-shot transfer: two new contexts, one uses shared latent relation, one does not.
        xx=rng.integers(0,256,(2,132)); tt=np.array([hidden,0]); clean2=library[xx,tt[:,None]]; obs2=clean2^(rng.random(clean2.shape)<.08)
        for shots in [2,4,8,16]:
            for p in ['existing_only','independent_search','shared_discovery']:
                candidates=np.array([0]) if p=='existing_only' else np.arange(H) if p=='independent_search' else np.unique([0,shared])
                err=(library[xx[:,:shots,None],candidates]!=obs2[:,:shots,None]).sum(1);chosen=candidates[np.argmin(err,axis=1)]
                pred2=library[xx[:,16:],chosen[:,None]];acc=(pred2==clean2[:,16:]).mean(1)
                rows.append(dict(world=world,novelty=int(novelty),policy=p,shots=shots,accepted=int(accepted),correct_discovery=int(shared==hidden),exact_nonzero=int(shared==hidden and hidden!=0),false_birth=int(accepted and not novelty),unaffected_attachment=int(accepted and good[3]),novel_accuracy=acc[0],control_accuracy=acc[1],mean_accuracy=acc.mean(),candidate_count=len(candidates)))
    return rows


def write(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def summarize(a,b):
    loc={}
    for p in dict.fromkeys(x['policy'] for x in a):
        z=[x for x in a if x['policy']==p]; v=[x for x in z if x['affected']]
        loc[p]=dict(accuracy=np.mean([x['accuracy'] for x in z]),affected_worlds=len(v),target_accuracy=sum(x['target_correct'] for x in v)/sum(x['target_count'] for x in v),early_target_accuracy=sum(x['early_correct'] for x in v)/sum(x['early_count'] for x in v),localization=np.mean([x['localization'] for x in z]),probes=np.mean([x['probes'] for x in z]),hit_rate=sum(x['hits'] for x in z)/max(1,sum(x['probes'] for x in z)))
    c=[x for x in b if x['shots']==4 and x['policy']=='shared_discovery']; novel=[x for x in c if x['novelty']];control=[x for x in c if not x['novelty']]
    disc=dict(novel_worlds=len(novel),control_worlds=len(control),birth_rate=np.mean([x['accepted'] for x in novel]),exact_discovery=np.mean([x['exact_nonzero'] for x in novel]),false_birth=np.mean([x['false_birth'] for x in control]),unaffected_attachment=np.mean([x['unaffected_attachment'] for x in novel]),transfer={})
    for shots in [2,4,8,16]:
        disc['transfer'][str(shots)]={}
        for p in dict.fromkeys(x['policy'] for x in b):
            v=[x for x in b if x['shots']==shots and x['policy']==p and x['novelty']]
            disc['transfer'][str(shots)][p]={k:float(np.mean([x[k] for x in v])) for k in ['novel_accuracy','control_accuracy','mean_accuracy','candidate_count']}
    return dict(localization=loc,discovery=disc)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--worlds',type=int,default=400);ap.add_argument('--out',type=Path,default=Path('results'));args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    a=localization(args.worlds);b=discovery(args.worlds);write(args.out/'rci_r7_localization.csv',a);write(args.out/'rci_r7_discovery.csv',b);s=summarize(a,b);s['worlds_per_experiment']=args.worlds;(args.out/'rci_r7_summary.json').write_text(json.dumps(s,indent=2));print(json.dumps(s,indent=2))
