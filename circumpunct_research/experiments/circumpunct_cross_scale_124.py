"""Cross-scale attention on learned Experiment 123 dictionaries. Synthetic additive property task."""
import json, pathlib, collections as C, numpy as np
P=pathlib.Path(__file__).parent
DATA=json.loads((P/'circumpunct_metabolism_123_results.json').read_text())
DICTS=[r for r in DATA if r['definitions'] and r['policy']=='context' and r['exposure']=='staged']
POL=['flat','hierarchical','flat_audit','hierarchical_audit','hierarchical_full_refresh','stale']
T=240
class Graph:
 def __init__(self,defs):
  self.d={int(k):tuple(v) for k,v in defs.items()};self.nodes=sorted(self.d);self.parents=C.defaultdict(set);self.count={i:C.Counter({i:1}) for i in range(16)};self.depth={i:0 for i in range(16)}
  for j in self.nodes:
   self.count[j]=C.Counter();self.depth[j]=1+max(self.depth[c] for c in self.d[j])
   for c in self.d[j]:self.parents[c].add(j);self.count[j].update(self.count[c])
  self.roots=[j for j in self.nodes if self.depth[j]>=2];self.mat=np.array([[self.count[j][i] for i in range(16)] for j in range(max(self.nodes)+1)])
  self.aff={i:self.ancestors(i) for i in range(16)}
 def ancestors(self,leaf):
  s=set();todo=list(self.parents[leaf])
  while todo:
   j=todo.pop()
   if j not in s:s.add(j);todo.extend(self.parents[j])
  return s

def run(g,seed,scenario,noise,policy):
 rng=np.random.default_rng(seed);initial=rng.normal(0,.4,16);truth=initial.copy();est=initial.copy();queries=rng.choice(g.roots,T);z=rng.normal(size=(T,len(g.mat),3)); audit=rng.permutation(16);root=int(max(g.roots,key=lambda j:sum(g.count[j].values())))
 pairs=[(a,b) for a in g.count[root] for b in g.count[root] if a<b and g.count[root][a]==g.count[root][b]];assert pairs
 a,b=pairs[seed%len(pairs)];leaf=int(rng.choice(list(g.count[root])));cache={i:float(est[i]) for i in range(16)};ops=0;probes=0;updates=0;trace=[];pre=[];post=[];latent=[];audit_n=0;affected=[]
 def refresh(nodes):
  nonlocal ops
  for j in sorted(nodes):cache[j]=sum(cache[c] for c in g.d[j]);ops+=len(g.d[j])-1
 def value(j):
  nonlocal ops
  if policy=='flat_count':
   if j<16:return float(est[j])
   ops+=len(g.count[j])-1
   return sum(float(est[c])*n for c,n in g.count[j].items())
  if policy.startswith('flat'):
   if j<16:return float(est[j])
   vals=[value(c) for c in g.d[j]];ops+=len(vals)-1;return sum(vals)
  return cache[j]
 def measure(j,t):
  nonlocal probes
  probes+=1;return float(g.mat[j]@truth+noise*z[t,j].mean())
 def correct(j,v):
  nonlocal updates
  if abs(v-est[j])<=max(.001,noise*(2.5 if policy=='hierarchical_guard_audit' else .9)):return
  est[j]=v;cache[j]=v;updates+=1;aff=g.aff[j];affected.append(len(aff))
  if not policy.startswith('flat'):refresh(g.nodes if policy=='hierarchical_full_refresh' else aff)
 if not policy.startswith('flat'):refresh(g.nodes)
 for t in range(T):
  if scenario=='local' and t in [48,120,184]:truth[leaf if t==48 else (leaf+t)%16]+=(.9 if t!=120 else -1.0)
  if scenario=='global' and t in [48,144]:truth+=(.6 if t==48 else -.9)
  if scenario=='cancel':
   if t==48:truth[a]+=.9;truth[b]-=.9
   if 48<=t<144:queries[t]=root
  j=int(queries[t]);actual=float(g.mat[j]@truth);p=value(j);pre.append(abs(p-actual));obs=actual+noise*z[t,j,0];threshold=max(.001,noise*3.5)
  seen={};visited=set()
  def inspect(k):
   if k in visited:return
   visited.add(k);v=measure(k,t);seen[k]=v
   if k<16:correct(k,v)
   elif abs(v-value(k))>threshold:
    for c in dict.fromkeys(g.d[k]):inspect(c)
  if policy!='stale' and abs(obs-p)>threshold:
   if policy.startswith('flat'):
    for k in g.count[j]:
     v=measure(k,t);seen[k]=v;correct(k,v)
   else:
    for k in dict.fromkeys(g.d[j]):inspect(k)
  if policy.endswith('_audit') and t%5==0:
   k=int(audit[(t//5)%16]);audit_n+=1;correct(k,seen[k] if k in seen else measure(k,t))
  q=value(j);post.append(abs(q-actual));latent.append(float(np.mean(abs(est-truth))))
  if not policy.startswith('flat') and t%24==0:assert all(abs(cache[k]-g.mat[k]@est)<1e-9 for k in g.nodes)
  if seed==12401 and noise==0 and scenario=='cancel' and t in [0,47,48,49,64,80,112,143,144,160,239]:trace.append(dict(t=t,query=j,pre=pre[-1],post=post[-1],latent=latent[-1],probes=probes,ops=ops))
 return dict(seed=seed,scenario=scenario,noise=noise,policy=policy,pre=float(np.mean(pre)),post=float(np.mean(post)),latent=float(np.mean(latent)),cancel_hidden=float(np.mean(latent[48:144])),cancel_root=float(np.mean(pre[48:144])),final_latent=latent[-1],ops=ops,probes=probes,root_checks=T,updates=updates,audits=audit_n,avg_affected=float(np.mean(affected)) if affected else 0,trace=trace)

def main():
 rows=[];meta=[]
 for di,d in enumerate(DICTS):
  g=Graph(d['definitions']);meta.append(dict(variable=d['variable'],concepts=len(g.nodes),depth=max(g.depth.values()),roots=len(g.roots),edges=sum(map(len,g.d.values()))))
  for seed in range(12401,12413):
   for scenario in ['local','global','cancel','noise_only']:
    for noise in [0,.08]:
     for policy in POL:
      r=run(g,seed,scenario,noise,policy);r['dictionary']=di;rows.append(r)
   print('completed',di,seed,flush=True)
  (P/'circumpunct_cross_scale_124_results.json').write_text(json.dumps(dict(meta=meta,runs=rows),indent=1))
 print('runs',len(rows),'cycles',len(rows)*T,'graphs',meta)
 for noise in [0,.08]:
  for scenario in ['local','global','cancel','noise_only']:
   print('\n',noise,scenario)
   for p in POL:
    a=[r for r in rows if r['noise']==noise and r['scenario']==scenario and r['policy']==p];print(p, {k:round(float(np.mean([r[k] for r in a])),5) for k in ['pre','post','latent','cancel_hidden','cancel_root','ops','probes','updates']})
if __name__=='__main__':main()
