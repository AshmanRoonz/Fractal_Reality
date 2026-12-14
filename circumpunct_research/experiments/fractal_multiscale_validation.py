"""Held-out multiscale test. Run with OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1. Requires fractal_autonomous.py, numpy, sklearn, networkx."""
import numpy as np,json
from pathlib import Path
from sklearn.cluster import KMeans
from fractal_autonomous import run,norm

def eig(w):
 d=w.sum(1); v,u=np.linalg.eigh(w/np.sqrt(np.outer(d,d))); return v[::-1],u[:,::-1]/np.sqrt(d[:,None]),d/d.sum()
def shuffle(w,rng):
 i,j=np.triu_indices(len(w),1); z=np.zeros_like(w); z[i,j]=rng.permutation(w[i,j]); z[j,i]=z[i,j]; np.fill_diagonal(z,np.diag(w)); return z
def gaps(v,cut=.6,kmax=16):
 return [k for k in range(2,min(kmax,len(v)-1)+1) if v[k-1]>=max(.6,cut) and (1-v[k])/max(1-v[k-1],1e-12)>=1.5]
def membership(w,k,seed):
 v,u,pi=eig(w); z=u[:,1:k]; z=z/np.sqrt(np.sum(pi[:,None]*z*z,axis=0)); km=KMeans(n_clusters=k,n_init=10,random_state=seed).fit(z,sample_weight=pi); c=km.cluster_centers_; ds=((z[:,None]-c[None,:])**2).sum(2); cc=((c[:,None]-c[None,:])**2).sum(2); np.fill_diagonal(cc,np.inf); tau=.12*np.median(cc.min(1)); return norm(np.exp(-(ds-ds.min(1,keepdims=True))/max(tau,1e-12)))
def flux(w,m):return m.T@w@m
def simplex(x):
 u=np.sort(x,axis=1)[:,::-1]; css=np.cumsum(u,axis=1)-1; j=np.arange(1,x.shape[1]+1); rho=np.maximum((u-css/j>0).sum(1),1); return np.maximum(x-(css[np.arange(len(x)),rho-1]/rho)[:,None],0)
def fit(w,m):
 p=norm(w); pi=w.sum(1)/w.sum(); gram=m.T@(pi[:,None]*m); rhs=m.T@(pi[:,None]*(p@m)); q=norm(flux(w,m)); step=1/max(np.linalg.eigvalsh(gram)[-1],1e-12)
 for _ in range(300):
  z=simplex(q-step*(gram@q-rhs))
  if np.max(np.abs(z-q))<1e-10:break
  q=z
 return z
def scores(w,m,q):
 p=norm(w); pi=w.sum(1)/w.sum(); center=pi@m; var=np.sum(pi[:,None]*(m-center)**2); a=m.copy(); b=m.copy(); out={}
 for t in range(1,21):
  a=p@a; b=b@q
  if t in (1,5,20):
   e=np.sum(pi[:,None]*(a-b)**2); base=np.sum(pi[:,None]*(a-center)**2); out[str(t)]={'tv':float(np.sum(pi*np.abs(a-b).sum(1))/2),'max_tv':float(np.abs(a-b).sum(1).max()/2),'nrmse':float(np.sqrt(e/max(var,1e-30))),'skill':float(1-e/max(base,1e-30)),'signal':float(np.sqrt(base/max(var,1e-30)))}
 return out
def assess(w0,w1,seed):
 rng=np.random.default_rng(seed+900000); v,_,pi=eig(w0); cutoff=float(np.quantile([eig(shuffle(w0,rng))[0][1] for _ in range(12)],.95)); gs=gaps(v,cutoff); row={'seed':seed,'cutoff':cutoff,'eigenvalues':v[:18].tolist(),'gaps':gs,'fine_k':0,'coarse_k':0,'qualified':False}
 if not gs:return row
 k=max(gs); m=membership(w0,k,seed); a=flux(w0,m); vf,_,_=eig(a); cg=gaps(vf,kmax=k-1); both=[l for l in cg if l in gs and l<k]; q=fit(w0,m); row.update(fine_k=k,coarse_gaps=cg,coarse_eigenvalues=vf.tolist(),fine=scores(w1,m,q))
 if not both:return row
 l=min(both); h=membership(a,l,seed); c=m@h; r=fit(a,h); direct=membership(w0,l,seed); pred=scores(w1,c,r); controls=[]
 for _ in range(12):
  cm=c[rng.permutation(len(c))]; controls.append(scores(w1,cm,fit(w0,cm)))
 random={t:{key:float(np.mean([x[t][key] for x in controls])) for key in controls[0][t]} for t in controls[0]}
 e1=np.abs(norm(w0)@m-m@q).sum(1).max()/2; e2=np.abs(q@h-h@r).sum(1).max()/2; e12=np.abs(norm(w0)@c-c@r).sum(1).max()/2
 ok=pred['1']['nrmse']<=.15 and pred['5']['skill']>=.5 and pred['5']['signal']>=.2
 row.update(coarse_k=l,qualified=bool(ok),recursive=pred,composed_direct_fit=scores(w1,c,fit(w0,c)),independent=scores(w1,direct,fit(w0,direct)),random=random,train=scores(w0,c,r),bound=[float(e1),float(e2),float(e12)],coarse_mass=(pi@c).tolist(),fine_mass=(pi@m).tolist()); return row
def planted(seed,n=128):
 rng=np.random.default_rng(seed); f=np.arange(n)//16; c=f//4; base=np.where(f[:,None]==f[None,:],1.,np.where(c[:,None]==c[None,:],.10,.012)); out=[]
 for _ in range(2):
  z=rng.normal(0,.06,(n,n)); out.append(np.where(np.eye(n),0,base*np.exp((z+z.T)/2)))
 return out
def main():
 results={}
 for mode in ['planted_positive','coupled','single','no_context_learning','shuffled_context']:
  rows=[]
  for seed in range(500,516):
   if mode=='planted_positive':w0,w1=planted(seed)
   else:
    kw=dict(context=50,r=.15,feedback=.05); kw.update({'mode':'single'} if mode=='single' else {'context':0} if mode=='no_context_learning' else {'mode':'shuffle'} if mode=='shuffled_context' else {})
    w0=run(seed,T=200,**kw)[1][2]; w1=run(seed,T=400,**kw)[1][2]
   row=assess(w0,w1,seed); rows.append(row); print(mode,seed,row['fine_k'],row['coarse_k'],row['qualified'],flush=True)
  results[mode]=rows; Path(__file__).with_name('fractal_multiscale_validation_results.json').write_text(json.dumps(results,indent=2))
 for mode,rows in results.items():
  nested=[r for r in rows if r['coarse_k']]; print(mode,'fine',sum(r['fine_k']>0 for r in rows),'nested',len(nested),'qualified',sum(r['qualified'] for r in rows),flush=True)
  if nested:
   for tag in ['recursive','composed_direct_fit','independent','random']:
    print(tag,{t:{k:round(float(np.mean([r[tag][t][k] for r in nested])),5) for k in ['tv','nrmse','skill','signal']} for t in ['1','5','20']},flush=True)
if __name__=='__main__':main()
