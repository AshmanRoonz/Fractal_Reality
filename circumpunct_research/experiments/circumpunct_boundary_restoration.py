"""Matched density-fill interventions; full reciprocal feedback versus baseline mediator replay."""
import numpy as np,json
from pathlib import Path
from circumpunct_causal_individuality import baseline
from circumpunct_emergent_harmonics import dist
P=Path(__file__).parent; T=8.; SAMPLE=.1

def test(state,x,dt,centers):
 n=len(x); dx=x[1]-x[0]; L=n*dx; k=2*np.pi*np.fft.fftfreq(n,dx); D=1+16*k*k; om=np.sqrt(D)/4; kin=np.exp(-.5j*dt*k*k); c=np.cos(om*dt); s=np.sin(om*dt); so=s/om; co=(1-c)/om**2
 p,m,w=state; Q=dx*np.sum(abs(p)**2); mean=Q/L; ps=[p]; replay=[False]; rows=[]
 for i,b in enumerate(centers):
  W=np.exp(-.5*(dist(x,b,L)/.6)**2); phase=np.angle(np.sum(p*W))
  for amp in [.5,1.]:
   v=p+amp*np.sqrt(mean)*W*np.exp(1j*phase); v*=np.sqrt(Q/(dx*np.sum(abs(v)**2)))
   rows.append(dict(boundary=i,amp=amp,kick_norm=float(dx*np.sum(abs(v-p)**2)),idx=len(ps))); ps.extend([v.copy(),v.copy()]); replay.extend([False,True])
 ps=np.array(ps); replay=np.array(replay); ms=np.tile(m,(len(ps),1)); ws=np.tile(w,(len(ps),1)); ids=np.array([z['boundary'] for z in rows for _ in (0,1)]); xx=np.r_[x,L]
 def cdf(r):return np.c_[np.zeros(len(r)),np.cumsum(.5*dx*(r+np.roll(r,-1,axis=1)),axis=1)]/Q
 C=cdf(abs(ps)**2); lab0=np.array([np.interp(b,xx,C[0]) for b in centers]); lab=np.array([np.interp(centers[i],xx,C[j+1]) for j,i in enumerate(ids)]); flux=np.zeros(len(ps))
 def current():return 2*np.imag(ps[:,0].conj()*np.fft.ifft(1j*k*np.fft.fft(ps,axis=-1),axis=-1)[:,0])
 def energy():
  r=abs(ps)**2; mm=np.fft.ifft(ms,axis=-1).real; mx=np.fft.ifft(1j*k*ms,axis=-1).real; mt=np.fft.ifft(ws,axis=-1).real; px=np.fft.ifft(1j*k*np.fft.fft(ps,axis=-1),axis=-1);return dx*np.sum(abs(px)**2-.5*r*r+.5*(mm*mm+16*mx*mx+16*mt*mt)-mm*r,axis=1)
 prev=current(); e0=energy(); ed=np.zeros(len(ps)); nd=0.; traces=[]
 for it in range(round(T/dt)+1):
  if it%round(SAMPLE/dt)==0:
   r=abs(ps)**2; C=cdf(r); bc=np.array([np.interp((v+flux[0]/Q)%1,C[0],xx) for v in lab0]); pc=np.array([np.interp((v+flux[j+1]/Q)%1,C[j+1],xx) for j,v in enumerate(lab)]); bc2=bc[ids]
   def measure(r,pos):
    g=np.exp(-.5*(dist(x[None,:],pos[:,None],L)/.4)**2);return np.sum(g*(r/mean)**2,axis=1)/g.sum(axis=1)
   ref=measure(np.tile(r[0],(len(bc),1)),bc); fixed=measure(r[1:],bc2); moving=measure(r[1:],pc); smooth=np.fft.ifft(np.fft.fft((r/mean)**2,axis=-1)*np.exp(-.5*(k*.4)**2),axis=-1).real; near=np.abs(dist(x[None,:],bc2[:,None],L))<=1.2; low=np.min(np.where(near,smooth[1:],np.inf),axis=1)
   traces.append((ref,fixed,moving,low,np.abs(dist(pc,bc2,L)))); ed=np.maximum(ed,abs(energy()-e0)/np.maximum(abs(e0),1e-12)); nd=max(nd,float(np.max(abs(dx*r.sum(axis=1)-Q))))
  if it==round(T/dt):break
  ps=np.fft.ifft(np.fft.fft(ps,axis=-1)*kin,axis=-1); r=abs(ps)**2; eq=np.fft.fft(r,axis=-1)/D; eq[replay]=eq[0]; old=ms-eq; integ=eq*dt+old*so+ws*co; ms=eq+old*c+ws*so; ws=-old*om*s+ws*c; ps*=np.exp(1j*(r*dt+np.fft.ifft(integ,axis=-1).real)); ps=np.fft.ifft(np.fft.fft(ps,axis=-1)*kin,axis=-1); j=current();flux+=dt*.5*(j+prev);prev=j
 for i,z in enumerate(rows):
  z.update(energy_injected=float(e0[z['idx']]-e0[0]),energy_drift=float(ed[z['idx']]),baseline_energy_drift=float(ed[0]),norm_drift=nd); ref=np.array([q[0][z['boundary']] for q in traces]); z['reference']=ref.tolist();late=slice(-21,None)
  for typ,j in [('full',2*i),('replay',2*i+1)]:
   a,b,low,off=[np.array([q[k][j] for q in traces]) for k in (1,2,3,4)]; initial=a[0]-ref[0]; err=float(np.mean(abs(a[late]-ref[late]))/max(initial,1e-12)); merr=float(np.mean(abs(b[late]-ref[late]))/max(initial,1e-12)); eligible=bool(initial>.05 and ref[0]<.25 and np.mean(ref[late])<.25); restored=bool(eligible and np.mean(a[late])<.25 and err<.25); z[typ]=dict(fixed=a.tolist(),moving=b.tolist(),near_min=low.tolist(),offset=off.tolist(),initial_excess=float(initial),late_ref=float(np.mean(ref[late])),late_fixed=float(np.mean(a[late])),late_moving=float(np.mean(b[late])),late_error_ratio=err,late_moving_error_ratio=merr,eligible=eligible,restored=restored,material_restored=bool(restored and np.mean(b[late])<.25 and merr<.25))
 return rows

def main():
 old=json.loads((P/'circumpunct_causal_individuality_results.json').read_text());out={'parameters':dict(T=T,sample=SAMPLE,amplitudes=[.5,1.],kick_width=.6,probe_width=.4,near_search=1.2,selection='first two previously selected matched intervals per time; right boundaries',criteria='initial excess>.05, baseline initial and late mean <.25; restored: late fixed mean<.25 and absolute error ratio<.25; material restored also moving criterion'),'runs':[]}
 for run in old['runs']:
  n,dt,seed=run['n'],run['dt'],run['seed'];x,states,ts,X=baseline(n,dt,seed);res=[]
  for t,state in states.items():
   meta=[r for r in run['rows'] if r['t']==t][:2];info=[];centers=[];ix=np.argmin(abs(ts-t))
   for a in meta:
    for typ,b in [('inferred',a['b']),('control',a['control_b'])]:centers.append(float(X[ix,b]));info.append(dict(kind=typ,t=t,label=b))
   if not centers:continue
   for q in test(state,x,dt,centers):q.update(info[q['boundary']]);res.append(q)
  out['runs'].append(dict(n=n,dt=dt,seed=seed,rows=res));(P/'circumpunct_boundary_restoration_results.json').write_text(json.dumps(out,indent=2));print(n,seed,len(res),flush=True)
if __name__=='__main__':main()
