"""Reciprocal graph-wave attention; calibrated adjoint replay, not physical EM.
Requires experiments 90,91,92,109 and the 91 example JSON."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,json
from pathlib import Path
from circumpunct_field_92 import graph
from circumpunct_fractal_attention_109 import scenario,wrap,circmean,N,G,L,T,DT,STAGES,PROBE_THRESHOLD
O=Path(__file__).parent
POLICIES=['wave','wave_audit','random_phase','incoherent','axis','direct_credit','central','round_robin','audit_round_robin','wave_tip_budget','tip_round_robin']
def channels(seed):
 rng=np.random.default_rng(seed+1); e=json.loads((O/'circumpunct_surface_91_example.json').read_text())['ring']; H,nodes,_,tip,axis=graph(e)
 A=-H.copy();np.fill_diagonal(A,0); p=np.triu(rng.uniform(.85,1.15,A.shape),1);A*=p+p.T;H=np.diag(A.sum(1))-A
 ids={n:i for i,n in enumerate(nodes)}; src=[ids[(t,3,k)] for t in (0,2,4) for k in (0,4,2,5)]
 d,Q=np.linalg.eigh(H);phase=np.exp(-1j*np.outer(np.arange(.5,24.01,.5),d)); out={}
 for name,obs in [('ring',tip),('axis',axis)]:
  U=np.einsum('ok,tk,nk->ton',Q[obs],phase,Q,optimize=True).reshape(-1,len(H)); B=U[:,src];out[name]=(B.conj().T@B,U,B)
 return out,src

def static(ch,src,seed):
 rng=np.random.default_rng(seed+2);out={}
 for name,(M,U,B) in ch.items():
  one=[];pair=[];opposite=[];full=[];cross=[]
  for j in range(N):
   e=abs(U.conj().T@B[:,j])**2;one.append(int(e[src].argmax()==j));full.append(e[src[j]]/e.sum());cross.append(e[src[j]]/e[src].sum())
  for _ in range(120):
   p=rng.choice(N,2,replace=False);q=np.zeros(N,complex);q[p]=1
   for target in (pair,opposite):
    en=abs(M@q)**2;target.append(len(set(np.argsort(en)[-2:])&set(p))/2);q[p[1]]=-1
  out[name]=dict(single_peak=float(np.mean(one)),full_focus_fraction=float(np.mean(full)),branch_focus_fraction=float(np.mean(cross)),pair_recall=float(np.mean(pair)),opposite_pair_recall=float(np.mean(opposite)),condition_number=float(np.linalg.cond(M)))
 return out

def simulate(seed,policy,ch,budget_trace=None):
 freq,kicks,noise,obs,theta=scenario(seed);rng=np.random.default_rng(seed+3);est=np.zeros(N);age=np.zeros(N);act=np.zeros(N);credit=np.zeros(N);pointer=diag=useful=0; audit=False; counts=[]; rows=[];events=[]; M=ch['axis' if policy=='axis' else 'ring'][0]
 for t in range(T):
  theta=wrap(theta+kicks[t]);q=theta.reshape(G,L);group=circmean(q,1);root=circmean(group)
  theta=wrap(theta+DT*(freq[t]-est+(.53*np.sin(group[:,None]-q)+.12*np.sin(root-group)[:,None]).ravel())+noise[t]);age+=1
  if t%5==0:
   q=wrap(theta+obs[t]).reshape(G,L);group=circmean(q,1);root=circmean(group);raw=(abs(wrap(q-group[:,None]))+.65*abs(wrap(group-root))[:,None]).ravel();act=.35*act+.65*(np.maximum(raw-.08,0)+.075*np.minimum(age/120,2.))
   if policy in ('central','round_robin','audit_round_robin','tip_round_robin'):
    n=budget_trace[t//5]
    if policy=='central':selected=np.argsort(-act,kind='stable')[:n].tolist()
    else:selected=[(pointer+i)%N for i in range(n)];pointer=(pointer+n)%N
   else:
    if policy=='direct_credit': e=act**2
    elif policy=='incoherent':e=abs(M)**2@act**2
    else:
     a=act.astype(complex)
     if policy=='random_phase':a*=np.exp(1j*rng.uniform(0,2*np.pi,N))
     e=abs(M@a)**2
    if policy=='wave_tip_budget':
     credit+=.95*e/max(float(np.vdot(a,M@a).real)*float(np.diag(M).real.mean()),1e-15)
    else:credit+=.95*e/max(e.sum(),1e-15)
    selected=np.flatnonzero(credit>=1).tolist();credit[selected]-=1
    if policy=='wave_audit' and audit:selected=list(range(N));audit=False;credit[:]=0
   counts.append(len(selected))
   for j in selected:
    reading=freq[t,j]+obs[t,j];diag+=1;age[j]=0;useful+=int(abs(freq[t,j]-est[j])>PROBE_THRESHOLD)
    if abs(reading-est[j])>PROBE_THRESHOLD:
     if policy=='wave_audit' and len(selected)<N and raw[j]<.12:audit=True
     est[j]=reading
   if selected:events.append([t,selected])
  rows.append([abs(np.exp(1j*theta).mean()),abs(freq[t]-est).mean(),diag,useful])
 x=np.asarray(rows);r={'coherence':float(x[:,0].mean()),'mae':float(x[:,1].mean()),'probes':diag,'useful':useful,'stages':{s:{'mae':float(x[i*100:(i+1)*100,1].mean()),'coherence':float(x[i*100:(i+1)*100,0].mean())} for i,s in enumerate(STAGES)}}
 return r,counts,events,x

def agg(rows):return {**{k:float(np.mean([r[k] for r in rows])) for k in ('coherence','mae','probes','useful')},'stages':{s:{k:float(np.mean([r['stages'][s][k] for r in rows])) for k in ('mae','coherence')} for s in STAGES}}
def main():
 seeds=list(range(11100,11132));allr={p:[] for p in POLICIES};stat=[];trace={}
 for seed in seeds:
  ch,src=channels(seed);stat.append(static(ch,src,seed)); budgets={}
  for p in POLICIES:
   r,counts,events,x=simulate(seed,p,ch,budgets.get('wave_audit' if p=='audit_round_robin' else 'wave_tip_budget' if p=='tip_round_robin' else 'wave'));allr[p].append(r)
   if p in ('wave','wave_audit','wave_tip_budget'):budgets[p]=counts
   if seed==seeds[0]:trace[p]={'columns':['coherence','mae','cumulative_probes','cumulative_useful'],'values':x.tolist(),'events':events,'counts':counts}
  if (seed-seeds[0]+1)%8==0:print('completed',seed-seeds[0]+1,flush=True)
 def stagg(rr):return {p:{k:float(np.mean([r[p][k] for r in rr])) for k in rr[0][p]} for p in rr[0]}
 out={'primary_seeds':seeds[:24],'replication_seeds':seeds[24:],'steps':T,'static':{'primary':stagg(stat[:24]),'replication':stagg(stat[24:])},'results':{p:{'primary':agg(rr[:24]),'replication':agg(rr[24:]),'per_seed':rr} for p,rr in allr.items()}}
 (O/'circumpunct_wave_attention_111_results.json').write_text(json.dumps(out,indent=2));(O/'circumpunct_wave_attention_111_trace.json').write_text(json.dumps(trace,indent=2));print('static',out['static']);
 for p,r in out['results'].items():print(p,{k:round(v,5) for k,v in r['primary'].items() if k!='stages'},'stages',[round(v['mae'],4) for v in r['primary']['stages'].values()],'rep',round(r['replication']['mae'],5))
if __name__=='__main__':main()
