import numpy as np, json, pathlib, itertools, collections
P=pathlib.Path(__file__).parent
M=6; FRAME=128; BASE=.065; NFFT=1024
def motifs(r):
 a=np.array(list(itertools.permutations([0,1,2,3]))); r.shuffle(a); return a[:M]
def render(r,ms,ids,amp=.86):
 notes=[]; parts=[]; bounds=[0]; last=None
 for i in ids:
  choices=[s for s in range(4) if last is None or ms[i,0]+s!=last]
  s=r.choice(choices); ns=ms[i]+s; notes.extend(ns); last=ns[-1]
 for n in notes:
  d=int(r.integers(3,6))*FRAME; t=np.arange(d); f=BASE*2**(n/4); phase=r.uniform(0,2*np.pi)
  parts.append(np.where(r.random(d)<(1+amp*np.cos(2*np.pi*f*t+phase))/2,1,-1).astype(np.int8)); bounds.append(bounds[-1]+d)
 return np.concatenate(parts),np.array(notes),np.array(bounds)
def perceive(x):
 a=x.reshape(-1,FRAME).astype(float); a-=a.mean(1,keepdims=True)
 spec=np.abs(np.fft.rfft(a*np.hanning(FRAME),n=NFFT,axis=1))**2
 lo,hi=int(.05*NFFT),int(.22*NFFT); k=lo+np.argmax(spec[:,lo:hi],axis=1)
 p=np.log(np.maximum(np.take_along_axis(spec,k[:,None]+np.arange(-1,2),axis=1),1e-12)); den=p[:,0]-2*p[:,1]+p[:,2]; off=.5*(p[:,0]-p[:,2])/np.where(abs(den)>1e-10,den,-1e-10)
 raw=np.rint(4*np.log2((k+np.clip(off,-.5,.5))/NFFT/BASE)).astype(int)
 z=np.median(np.stack([np.r_[raw[0],raw[:-1]],raw,np.r_[raw[1:],raw[-1]]]),axis=0).astype(int)
 ix=np.r_[0,np.flatnonzero(np.diff(z))+1,len(z)]; out=[]; b=[0]
 for i,j in zip(ix[:-1],ix[1:]):out.append(int(z[i])); b.append(int(j*FRAME))
 return tuple(out),np.array(b)
def key(a):return tuple(int(v-a[0]) for v in a)
def chunks(a,lo=3,hi=6):
 for l in range(lo,hi+1):
  for i in range(len(a)-l+1):yield i,l,key(a[i:i+l])
def learn(seqs,maxdict=6,lo=3,hi=6):
 avail=[np.ones(len(a),bool) for a in seqs]; occ=collections.defaultdict(list)
 for j,a in enumerate(seqs):
  for i,l,k in chunks(a,lo,hi):occ[k].append((j,i,l))
 vocab=[]; gains=[]
 for _ in range(maxdict):
  best=None; bg=0; bo=[]
  for k,os in occ.items():
   if k in vocab:continue
   used=[]; last={}
   for j,i,l in os:
    if i>=last.get(j,0) and avail[j][i:i+l].all():used.append((j,i,l));last[j]=i+l
   gain=len(used)*(len(k)-1)-(len(k)+1)
   if gain>bg:best=k;bg=gain;bo=used
  if best is None:break
  vocab.append(best);gains.append(bg)
  for j,i,l in bo:avail[j][i:i+l]=False
 return vocab,gains
def parse(a,v):
 n=len(a); dp=[0]*(n+1); path=[None]*n; d={k:i for i,k in enumerate(v)}; lengths=sorted(set(map(len,v)))
 for i in range(n-1,-1,-1):
  dp[i]=1+dp[i+1];path[i]=(i+1,-1)
  for l in lengths:
   if i+l<=n and key(a[i:i+l]) in d and 1+dp[i+l]<dp[i]:dp[i]=1+dp[i+l];path[i]=(i+l,d[key(a[i:i+l])])
 out=[];i=0
 while i<n:
  j,k=path[i];out.append((i,j,k));i=j
 return out
def phrase_parse(tokens,vocab):
 out=[]; i=0
 while i<len(tokens):
  k=tuple(tokens[i:i+2])
  if len(k)==2 and k in vocab:out.append(('phrase',vocab.index(k)));i+=2
  else:out.append(('unit',tokens[i]));i+=1
 return out
def run(seed):
 r=np.random.default_rng(seed); ms=motifs(r); truth=[key(m) for m in ms]; nbits=0
 def observe(ids,amp=.86):
  nonlocal nbits
  x,n,b=render(r,ms,ids,amp); a,bb=perceive(x);nbits+=len(x); return a,tuple(n),b,bb
 train=[observe(r.integers(M,size=12))[0] for _ in range(36)]
 v,g=learn(train); mapping=[truth.index(k) if k in truth else -1 for k in v]
 pairs=[(i,(i+1)%M) for i in range(M)]; held=[(i,(i+2)%M) for i in range(M)]
 train2=[]; t2=[]
 for _ in range(36):
  ids=sum((list(pairs[i]) for i in r.integers(M,size=6)),[]); a,*_=observe(ids);train2.append(a); t2.append([k for _,_,k in parse(a,v)])
 ct=collections.Counter(tuple(t[i:i+2]) for t in t2 for i in range(len(t)-1) if min(t[i:i+2])>=0)
 phrases=[k for k,c in ct.most_common(M) if c>2]; pm=[tuple(mapping[j] for j in k) for k in phrases]
 flat,fg=learn(train2,maxdict=M,lo=8,hi=8)
 out={}; example=None
 for name in ['familiar','unseen','weak','shuffled']:
  stats=[]
  for _ in range(60):
   pool=held if name=='unseen' else pairs
   ids=sum((list(pool[i]) for i in r.integers(M,size=5)),[])
   if name=='shuffled':r.shuffle(ids)
   a,n,b,bb=observe(ids,.44 if name=='weak' else .86); p=parse(a,v); tokens=[k for _,_,k in p]; decoded=[mapping[k] if k>=0 else -1 for k in tokens]
   target={(int(b[4*i]),int(b[4*i+4]),int(c)) for i,c in enumerate(ids)}
   predicted={(int(bb[i]),int(bb[j]),mapping[k]) for i,j,k in p if k>=0 and mapping[k]>=0}
   tp=len(target&predicted); bt=set(b[1:-1]); bp=set(bb[1:-1]); btp=len(bt&bp)
   known={(int(b[4*i]),int(b[4*i+8]),tuple(ids[i:i+2])) for i in range(0,len(ids),2) if tuple(ids[i:i+2]) in pairs}
   pp=phrase_parse(tokens,phrases); predp=set();pos=0
   for ty,k in pp:
    if ty=='phrase':predp.add((int(bb[p[pos][0]]),int(bb[p[pos+1][1]]),pm[k]));pos+=2
    else:pos+=1
   flatp=parse(a,flat); flatmatches=sum(1 for i,j,k in flatp if k>=0 and int(bb[i]) in set(b[::8]) and int(bb[j]) in set(b[::8]));
   stats.append([tp/len(target),tp/max(1,len(predicted)),btp/max(1,len(bt)),btp/max(1,len(bp)),len(known&predp)/max(1,len(known)),len(predp-known)/5,len(p)/len(a),len(pp)/len(a),flatmatches/5,float(decoded==ids),len(a)==len(n)])
   if seed==12001 and name=='unseen' and example is None:example={'true_ids':ids,'decoded':decoded,'notes':list(a),'vocabulary':v,'phrase_vocabulary':phrases,'true_note_boundaries':b.tolist(),'inferred_note_boundaries':bb.tolist()}
  out[name]=np.mean(stats,axis=0).tolist()
 return {'seed':seed,'vocabulary':v,'mapping':mapping,'gains':g,'phrases':pm,'motif_recall':sum(i>=0 for i in mapping)/M,'phrase_recall':len(set(pm)&set(pairs))/M,'bits':nbits,'conditions':out,'example':example}
METRICS=['motif_recall','motif_precision','boundary_recall','boundary_precision','phrase_recall','false_or_misaligned_phrases_per_true_pair','level1_tokens_per_note','level2_tokens_per_note','flat_phrase_aligned_coverage','exact_motif_sequence','exact_note_count']
def agg(rows):return {'motif_dictionary_recall':float(np.mean([a['motif_recall'] for a in rows])),'phrase_dictionary_recall':float(np.mean([a['phrase_recall'] for a in rows])),'conditions':{k:dict(zip(METRICS,np.mean([a['conditions'][k] for a in rows],axis=0).tolist())) for k in rows[0]['conditions']},'bits':sum(a['bits'] for a in rows)}
if __name__=='__main__':
 rows=[]
 for seed in range(12001,12013):
  a=run(seed);rows.append(a);print(seed,a['mapping'],a['phrases'],np.round(a['conditions']['unseen'][:4],3),flush=True)
  (P/'circumpunct_recursive_perception_120_results.json').write_text(json.dumps({'primary':agg(rows[:8]),'replication':agg(rows[8:]) if len(rows)>8 else None,'all':agg(rows),'seeds':rows},indent=2))
 (P/'circumpunct_recursive_perception_120_example.json').write_text(json.dumps(rows[0]['example'],indent=2))
 print(json.dumps(agg(rows),indent=2))
