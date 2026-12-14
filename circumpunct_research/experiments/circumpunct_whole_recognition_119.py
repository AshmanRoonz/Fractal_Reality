import numpy as np,json,pathlib
P=pathlib.Path(__file__).parent
N=8; C=8; TRAIN=8; VAL=8; TEST=12
KINDS=['familiar','pitch_shift','speed_change','combined','weak_signal','timing_jitter','novel_order','reversed_order','noise']
METHODS=['absolute_order','relative_order','relative_bag','relative_oracle_boundaries']
def make_motifs(r):
 notes=np.array([0,2,4,5,7,9,11,12]); motifs=[]
 while len(motifs)<16:
  m=r.permutation(notes)
  if all(np.sum(m!=a)>=5 and np.sum(m!=a[::-1])>=5 for a in motifs):motifs.append(m)
 return np.array(motifs)
def sample(r,m,kind):
 base=r.uniform(.075,.09); speed=1.; amp=.78; jitter=0.
 if kind in ['pitch_shift','combined','weak_signal','timing_jitter','novel_order','reversed_order','noise','validation']:base*=2**(r.choice([-1,1])*r.uniform(4,10)/12)
 if kind in ['speed_change','combined','weak_signal','timing_jitter','novel_order','reversed_order','noise','validation']:speed=r.uniform(.60,1.55)
 if kind in ['combined','timing_jitter','novel_order','reversed_order','validation']:amp=r.uniform(.62,.87)
 if kind=='weak_signal':amp=.29
 if kind=='timing_jitter':jitter=.45
 ns=np.round(512*speed*r.uniform(1-jitter,1+jitter,N)).astype(int); bounds=np.r_[0,np.cumsum(ns)]; bits=[]
 for k,n in enumerate(ns):
  f=base*2**(m[k]/12); a=amp*r.uniform(.85,1.05); ph=r.uniform(-np.pi,np.pi)
  prob=(1+a*np.cos(2*np.pi*f*np.arange(n)+ph))/2 if kind!='noise' else np.full(n,.5)
  bits.append(2*(r.random(n)<prob).astype(np.int8)-1)
 return np.concatenate(bits),bounds
def estimate(x,bounds):
 fs=[]
 for a,b in zip(bounds[:-1],bounds[1:]):
  d=int((b-a)*.14); y=x[a+d:b-d].astype(float); y-=y.mean(); nfft=2048
  power=np.abs(np.fft.rfft(y*np.hanning(len(y)),n=nfft))**2
  lo,hi=int(.025*nfft),int(.36*nfft); k=lo+np.argmax(power[lo:hi]); p=np.log(np.maximum(power[k-1:k+2],1e-20)); den=p[0]-2*p[1]+p[2]; off=.5*(p[0]-p[2])/den if abs(den)>1e-12 else 0
  fs.append((k+np.clip(off,-.5,.5))/nfft)
 return 12*np.log2(fs)
def features(x,b):
 eq=np.round(np.linspace(0,len(x),N+1)).astype(int); a=estimate(x,eq); o=a if np.array_equal(eq,b) else estimate(x,b); rel=a-a.mean(); return np.array([a,rel,np.sort(rel),o-o.mean()])
def predict(F,templates):
 d=np.sqrt(np.mean((F[:,None,:]-templates)**2,axis=-1)); return np.argmin(d,axis=1),np.min(d,axis=1)
def seedrun(seed):
 r=np.random.default_rng(seed); motifs=make_motifs(r); tr=[]; truth=[]; nbits=0
 for c in range(C):
  for _ in range(TRAIN):
   x,b=sample(r,motifs[c],'familiar'); nbits+=len(x);tr.append(features(x,b));truth.append(c)
 tr=np.array(tr); truth=np.array(truth); templates=np.stack([tr[truth==c].mean(0) for c in range(C)],axis=1); val=[]
 for c in range(C):
  for _ in range(VAL):
   x,b=sample(r,motifs[c],'validation'); nbits+=len(x); F=features(x,b);val.append(np.sqrt(np.mean((F-templates[:,c,:])**2,axis=-1)))
 thresh=np.quantile(val,.95,axis=0); out={}; example=None
 for kind in KINDS:
  correct=[]; accepted=[]; recognized=[]; distances=[]; errors=[]
  for c in range(C):
   for j in range(TEST):
    m=motifs[c+C] if kind=='novel_order' else motifs[c][::-1] if kind=='reversed_order' else motifs[c]
    x,b=sample(r,m,kind); nbits+=len(x); F=features(x,b); pred,d=predict(F,templates); accept=d<=thresh; known=kind not in ['novel_order','reversed_order','noise']; correct.append(pred==c);accepted.append(accept);recognized.append((pred==c)&accept if known else ~accept);distances.append(d);errors.append(np.sqrt(np.mean((F[1]-(m-m.mean()))**2)))
    if seed==11901 and kind=='combined' and c==0 and j==0:example={'motif':m.tolist(),'estimated_relative_pitch':F[1].tolist(),'template':templates[1,c].tolist(),'distance':d.tolist(),'threshold':thresh.tolist(),'predicted':pred.tolist(),'bits':x[:256].tolist()}
  out[kind]={'closed_accuracy':np.mean(correct,axis=0).tolist(),'acceptance':np.mean(accepted,axis=0).tolist(),'open_accuracy':np.mean(recognized,axis=0).tolist(),'mean_distance':np.mean(distances,axis=0).tolist(),'pitch_rmse':float(np.mean(errors))}
 return {'seed':seed,'threshold':thresh.tolist(),'conditions':out,'bits':nbits,'example':example}
def aggregate(rows):
 return {k:{m:np.mean([r['conditions'][k][m] for r in rows],axis=0).tolist() for m in rows[0]['conditions'][k]} for k in KINDS}
if __name__=='__main__':
 rows=[]
 for seed in range(11901,11925):
  row=seedrun(seed);rows.append(row)
  print(seed,'combined',np.round(row['conditions']['combined']['closed_accuracy'],3),'novel rejection',np.round(row['conditions']['novel_order']['open_accuracy'],3),flush=True)
  (P/'circumpunct_whole_recognition_119_results.json').write_text(json.dumps({'methods':METHODS,'kinds':KINDS,'seeds':rows,'primary':aggregate(rows[:16]),'replication':aggregate(rows[16:]) if len(rows)>16 else None,'all':aggregate(rows),'bits':sum(r['bits'] for r in rows)},indent=2))
 (P/'circumpunct_whole_recognition_119_example.json').write_text(json.dumps(rows[0]['example'],indent=2))
