"""Two-state spectral participation. Run with OPENBLAS_NUM_THREADS=1. Two macrostates prescribed, memberships inferred. Fit at t=200 and freeze through t=400."""
import numpy as np, json
from pathlib import Path
from sklearn.metrics import adjusted_rand_score
from fractal_autonomous import run, qualified, norm

def fit(w):
 d=w.sum(1); pi=d/d.sum(); p=norm(w)
 vals,vecs=np.linalg.eigh(w/np.sqrt(d[:,None]*d[None,:])); lam=float(vals[-2]); v=vecs[:,-2]/np.sqrt(d)
 m=(v-v.min())/(v.max()-v.min()); mu=pi@m
 q=np.array([(1-lam)*mu+lam,(1-lam)*mu]); return m,q,lam,pi,p

def regress(m,p,pi):
 x=np.column_stack([m,1-m]); q=np.linalg.lstsq(x*np.sqrt(pi[:,None]),(p@m)*np.sqrt(pi),rcond=None)[0]; return np.clip(q,0,1)

def error(p,m,q,pi):
 e=np.abs(p@m-(m*q[0]+(1-m)*q[1]));return {'max':float(e.max()),'mean':float(pi@e)}

def shuffle(w,rng):
 i,j=np.triu_indices(len(w),1); v=rng.permutation(w[i,j]); z=np.zeros_like(w);z[i,j]=v;z[j,i]=v;return z

def main():
 rows=[]
 for seed in range(200,224):
  kw=dict(context=50,r=.15,feedback=.05)
  a0,(f0,b0,w0)=run(seed,T=200,**kw); a,(f,b,w)=run(seed,T=400,**kw)
  m,q,lam,pi0,p0=fit(w0); p=norm(w); pi=w.sum(1)/w.sum(); m1,q1,lam1,_,_=fit(w); h=(m>=.5).astype(float); qh=regress(h,p0,pi0)
  rng=np.random.default_rng(seed+1234); random=[]
  for _ in range(20):
   mr=rng.permutation(m); qr=regress(mr,p0,pi0); random.append(error(p,mr,qr,pi))
  z=shuffle(w0,rng); mz,qz,lz,piz,pz=fit(z)
  row=dict(seed=seed,qualified=qualified(a),k=a['k'],k2=a['k2'],lambda200=lam,lambda400=lam1,shuffled_lambda=lz,soft_train=error(p0,m,q,pi0),soft_future=error(p,m,q,pi),hard_future=error(p,h,qh,pi),random_future={key:float(np.mean([r[key] for r in random])) for key in ('max','mean')},confidence=float(pi0@np.abs(2*m-1)),soft_std=float(np.sqrt(pi0@((m-pi0@m)**2))),shuffled_soft_std=float(np.sqrt(piz@((mz-piz@mz)**2))),shuffled_train=error(pz,mz,qz,piz),membership_corr=float(abs(np.corrcoef(m,m1)[0,1])),ari_broad=float(adjusted_rand_score(b,h)),retention=float(np.trace(np.eye(len(set(f)))[f].T@w@np.eye(len(set(f)))[f])/w.sum()),q=q.tolist(),membership=m.tolist())
  rows.append(row); print(seed,row['qualified'],round(lam,3),round(row['soft_future']['max'],3),round(row['hard_future']['max'],3),round(row['membership_corr'],3),flush=True)
 def summary(rs):
  out={'n':len(rs)}
  for k in ['lambda200','lambda400','shuffled_lambda','confidence','soft_std','shuffled_soft_std','membership_corr','ari_broad','retention']:
   out[k]=float(np.mean([r[k] for r in rs]))
  for k in ['soft_train','soft_future','hard_future','random_future','shuffled_train']:
   out[k]={j:float(np.mean([r[k][j] for r in rs])) for j in ['max','mean']}
  return out
 out={'description':__doc__,'all':summary(rows),'qualified_subset':summary([r for r in rows if r['qualified']]),'trials':rows}
 Path(__file__).with_name('fractal_soft_identity_results.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items() if k!='trials'},indent=2))
if __name__=='__main__':main()
