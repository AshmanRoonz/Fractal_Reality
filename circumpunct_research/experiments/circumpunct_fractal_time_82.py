import heapq,itertools,json
from pathlib import Path
import numpy as np
G=4; N=5; END=120.; SLEEP=(40.,65.)
MODES=['nested','no_top_feedback','no_divider','local_sleep','frequency_shift','one_group_shift']
WINDOWS={'before':(15,35),'sleep':(45,60),'after':(75,85),'late':(100,120)}
def run(seed,mode):
 rng=np.random.default_rng(seed); base=rng.uniform(.88,1.12,G); T=(base[:,None]*rng.uniform(.95,1.05,(G,N))).tolist(); delay=rng.uniform(.035,.065,(G,N)).tolist(); topdelay=rng.uniform(.10,.18,G).tolist(); phase=rng.random((G,N)).tolist(); updated=[[0.]*N for _ in range(G)]; gen=[[0]*N for _ in range(G)]; recent=[[-100.]*N for _ in range(G)]; last=[-100.]*G; counts=[0]*G; upper=[-100.]*G; last_top=-100.; asleep=False
 q=[]; seq=itertools.count(); local=[[] for _ in range(G)]; roots=[]; fires=[[] for _ in range(G)]; reports=[[] for _ in range(G)]; top_pulses=[]; divider=1 if mode=='no_divider' else 3
 def push(t,k,g=-1,i=-1,v=0): heapq.heappush(q,(float(t),next(seq),k,g,i,v))
 def schedule(g,i,t,p):
  phase[g][i]=p; updated[g][i]=t; gen[g][i]+=1; push(t+(1-p)*T[g][i],'fire',g,i,gen[g][i])
 def reset(g,t):
  for i in range(N): schedule(g,i,t,0.)
  recent[g]=[-100.]*N
 for g in range(G):
  for i in range(N): schedule(g,i,0,phase[g][i])
  push(topdelay[g],'top_pulse',g)
 push(SLEEP[0],'sleep'); push(SLEEP[1],'wake')
 if mode in ('frequency_shift','one_group_shift'): push(85,'shift')
 while q:
  t,_,k,g,i,v=heapq.heappop(q)
  if t>=END: break
  if k=='fire':
   if v!=gen[g][i]: continue
   fires[g].append(t); schedule(g,i,t,0.); push(t+delay[g][i],'arrival',g,i)
  elif k=='arrival':
   recent[g][i]=t
   if t-last[g]>=.45 and sum(t-x<=.20 for x in recent[g])>=4:
    local[g].append(t); last[g]=t; recent[g]=[-100.]*N
    if not(asleep and mode=='local_sleep'): push(t+.075,'local_pulse',g)
    counts[g]+=1
    if counts[g]>=divider:
     counts[g]=0; reports[g].append(t); push(t+.04,'report',g)
  elif k=='local_pulse':
   if not(asleep and mode=='local_sleep'): reset(g,t)
  elif k=='top_pulse':
   if not asleep: reset(g,t); counts[g]=0; top_pulses.append((t,g))
  elif k=='report':
   if asleep: continue
   upper[g]=t
   if t-last_top>=.75 and sum(t-x<=.55 for x in upper)>=3:
    roots.append(t); last_top=t; upper=[-100.]*G
    if mode!='no_top_feedback':
     for j in range(G): push(t+topdelay[j],'top_pulse',j)
  elif k=='sleep': asleep=True; upper=[-100.]*G
  elif k=='wake': asleep=False; upper=[-100.]*G
  elif k=='shift':
   for j in (range(G) if mode=='frequency_shift' else [0]):
    for l in range(N):
     p=min(max(phase[j][l]+(t-updated[j][l])/T[j][l],0),1-1e-12); T[j][l]*=1.35; schedule(j,l,t,p)
   recent=[[-100.]*N for _ in range(G)]; upper=[-100.]*G
 def metrics(a,b):
  rr=[x for x in roots if a<=x<b]; ll=[[x for x in xs if a<=x<b] for xs in local]; ff=sum(sum(a<=x<b for x in xs) for xs in fires); intervals=np.diff(rr); li=[d for xs in ll for d in np.diff(xs)]; participation=[sum(any(0<=x-(y+.04)<=.55 for y in ys) for ys in reports) for x in rr]
  return dict(root_rate=len(rr)/(b-a),local_rate=sum(map(len,ll))/(G*(b-a)),leaf_rate=ff/(G*N*(b-a)),root_period=float(np.mean(intervals)) if len(intervals) else None,local_period=float(np.mean(li)) if li else None,root_coverage=float(np.mean(np.histogram(rr,bins=np.linspace(a,b,6))[0]>0)),participation=float(np.mean(participation)) if participation else None,local_min_rate=min(map(len,ll))/(b-a),local_max_rate=max(map(len,ll))/(b-a))
 result={w:metrics(*ab) for w,ab in WINDOWS.items()}; result['first_after_wake']=next((t-65 for t in roots if t>=65),None); result['trace']=dict(local=local,roots=roots,reports=reports,top_pulses=top_pulses); return result

def main():
 p=Path(__file__).parent; out={}; traces={}
 for label,seeds in [('primary',range(24)),('replication',range(100,112))]:
  out[label]={}
  for mode in MODES:
   runs=[run(s,mode) for s in seeds]; agg={}
   for w in WINDOWS:
    agg[w]={k:float(np.mean([r[w][k] for r in runs if r[w][k] is not None])) if any(r[w][k] is not None for r in runs) else None for k in runs[0][w]}
   agg['wake_fraction']=float(np.mean([r['first_after_wake'] is not None for r in runs])); agg['wake_median']=float(np.median([r['first_after_wake'] for r in runs if r['first_after_wake'] is not None])) if agg['wake_fraction'] else None; agg['sustained_late']=float(np.mean([r['late']['root_coverage']>=.8 for r in runs])); out[label][mode]=agg
   if label=='primary': traces[mode]=runs[0]['trace']
   print(label,mode,[(w,round(agg[w]['root_rate'],3),round(agg[w]['local_rate'],3),round(agg[w]['leaf_rate'],3)) for w in WINDOWS], 'wake',agg['wake_fraction'],agg['wake_median'],'sustain',agg['sustained_late'],flush=True)
 (p/'circumpunct_fractal_time_82_results.json').write_text(json.dumps(out,indent=2)); (p/'circumpunct_fractal_time_82_trace.json').write_text(json.dumps(traces))
 import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
 fig,ax=plt.subplots(3,1,figsize=(11,9),layout='constrained')
 for j,m in enumerate(['nested','local_sleep']):
  tr=traces[m]; a=ax[j]
  for i,ts in enumerate(tr['local']): a.scatter(ts,[i]*len(ts),s=5)
  a.scatter(tr['roots'],[4]*len(tr['roots']),s=13,marker='|',label='Whole'); a.axvspan(*SLEEP,alpha=.15,color='gray'); a.set(yticks=range(5),yticklabels=['Group 1','Group 2','Group 3','Group 4','Whole'],xlim=(0,120),title=m.replace('_',' '),xlabel='Simulated time')
 x=np.arange(len(MODES))
 for i,w in enumerate(WINDOWS): ax[2].bar(x+(i-1.5)*.19,[out['primary'][m][w]['root_rate'] for m in MODES],width=.19,label=w)
 ax[2].set(xticks=x,xticklabels=[m.replace('_','\n') for m in MODES],ylabel='Whole events / time',title='Primary seeds (24 per condition)'); ax[2].legend(ncol=4); fig.savefig(p/'circumpunct_fractal_time_82.png',dpi=160)
if __name__=='__main__': main()
