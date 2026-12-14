"""Phase interventions across inferred material boundaries, compared to matched random intervals."""
import json
from pathlib import Path
import numpy as np
from circumpunct_emergent_harmonics import ops,dist
from circumpunct_emergent_boundaries import material
from circumpunct_mediated_partitions import solve
P=Path(__file__).parent; EPS=1e-4; T=4.; SAMPLE=.1; M=512

def baseline(n,dt,seed):
 L=128.;x,D,step=ops(n,L,dt);k=2*np.pi*np.fft.fftfreq(n,L/n);rng=np.random.default_rng(seed);u=np.zeros(n);v=u.copy()
 for j in range(1,25):
  u+=rng.normal()*np.cos(2*np.pi*j*x/L)+rng.normal()*np.sin(2*np.pi*j*x/L);v+=rng.normal()*np.cos(2*np.pi*j*x/L)+rng.normal()*np.sin(2*np.pi*j*x/L)
 p=.5+.001*(u+1j*v)/np.sqrt(np.mean(u*u+v*v));m=np.fft.fft(abs(p)**2)/D;w=np.zeros(n,complex);rs=[];js=[];states={}
 for i in range(round(108/dt)+1):
  t=round(i*dt,8)
  if t>=72:
   rs.append(abs(p)**2);js.append(2*np.imag(p.conj()*np.fft.ifft(1j*k*np.fft.fft(p))))
   if t in (80,88,96,104):states[t]=(p.copy(),m.copy(),w.copy())
  if i<round(108/dt):p,m,w=step(p,m,w)
 ts,X,R=material(x,np.array(rs),np.array(js),dt,M)
 return x,states,ts+72,X

def test(state,x,dt,ends,eps=EPS):
 n=len(x);L=n*(x[1]-x[0]);dx=L/n;_,D,step=ops(n,L,dt);p,m,w=state;A=ends[0,:,0];B=ends[0,:,1];width=(B-A)%L;d=np.minimum(1.5,np.minimum(width,L-width)/4);center=np.stack([(B-d)%L,(B+d)%L],axis=1).ravel();rad=np.repeat(.8*d,2);z=dist(x[None,:],center[:,None],L)/rad[:,None];W=np.where(abs(z)<1,.5*(1+np.cos(np.pi*z)),0);count=len(center)
 ps=np.concatenate([p[None,:]*np.exp(1j*eps*W),p[None,:]*np.exp(-1j*eps*W),p[None,:]*np.exp(.1j*W),np.tile(p,(2*count,1)),p[None,:]]);ms=np.tile(m,(len(ps),1));ws=np.tile(w,(len(ps),1));kick=np.fft.fft(W,axis=-1)*eps;ms[3*count:4*count]+=kick;ms[4*count:5*count]-=kick;medkick_tot=np.zeros(count);medkick_inside=np.zeros(count);medkick_power=dx*np.sum(W*W,axis=1);tot=np.zeros((2,count));inside=tot.copy();finite=[];baseline_err=[];probe_mass=dx*np.sum(W*abs(p)**2,axis=1);input_power=dx*np.sum(W*W*abs(p)**2,axis=1)
 for i in range(round(T/dt)+1):
  if i%round(SAMPLE/dt)==0:
   j=round(i*dt/SAMPLE);a=ends[j,:,0];b=ends[j,:,1];l=(b-a)%L;pos=(x[None,:]-a[:,None])%L
   # fractional overlap of grid cells with periodic interval
   mask=np.maximum(0,np.minimum(pos+dx/2,l[:,None])-np.maximum(pos-dx/2,0))/dx
   pos=pos-L;mask+=np.maximum(0,np.minimum(pos+dx/2,l[:,None])-np.maximum(pos-dx/2,0))/dx;mask=np.repeat(mask,2,axis=0)
   dr=(abs(ps[:count])**2-abs(ps[count:2*count])**2)/(2*eps);dm=np.fft.ifft((ms[:count]-ms[count:2*count])/(2*eps),axis=-1).real
   for h,r in enumerate([dr,dm]):
    power=dx*r*r;tot[h]+=power.sum(axis=1);inside[h]+=(power*mask).sum(axis=1)
   drm=(abs(ps[3*count:4*count])**2-abs(ps[4*count:5*count])**2)/(2*eps);pw=dx*drm*drm;medkick_tot+=pw.sum(axis=1);medkick_inside+=(pw*mask).sum(axis=1);r0=abs(ps[-1])**2;rf=abs(ps[2*count:3*count])**2;err=np.sqrt(dx*np.sum(mask*(rf-r0)**2,axis=1)/np.maximum(dx*np.sum(mask*r0*r0,axis=1),1e-30));finite.append(err);baseline_err.append(float(abs(dx*np.sum(r0)-dx*np.sum(abs(p)**2))))
  if i<round(T/dt):ps,ms,ws=step(ps,ms,ws)
 finite=np.array(finite);f=inside/np.maximum(tot,1e-30);out=[]
 for j in range(len(width)):
  i=2*j;out.append(dict(width=float(width[j]),mediator_kick_density_gain=(SAMPLE*medkick_tot[i:i+2]/np.maximum(medkick_power[i:i+2],1e-30)).tolist(),mediator_kick_outside_density_gain=float(SAMPLE*medkick_inside[i+1]/max(medkick_power[i+1],1e-30)),probe_distance=float(d[j]),probe_mass=probe_mass[i:i+2].tolist(),input_power=input_power[i:i+2].tolist(),density_gain=(SAMPLE*tot[0,i:i+2]/np.maximum(input_power[i:i+2],1e-30)).tolist(),mediator_gain=(SAMPLE*tot[1,i:i+2]/np.maximum(input_power[i:i+2],1e-30)).tolist(),outside_density_gain=float(SAMPLE*inside[0,i+1]/max(input_power[i+1],1e-30)),outside_mediator_gain=float(SAMPLE*inside[1,i+1]/max(input_power[i+1],1e-30)),density_inside_retained=float(f[0,i]),density_outside_entered=float(f[0,i+1]),mediator_inside_retained=float(f[1,i]),mediator_outside_entered=float(f[1,i+1]),density_power=tot[0,i:i+2].tolist(),mediator_power=tot[1,i:i+2].tolist(),finite_peak=finite[:,i:i+2].max(axis=0).tolist(),finite_final=finite[-1,i:i+2].tolist(),recovery_ratio=(finite[-1,i:i+2]/np.maximum(finite[:,i:i+2].max(axis=0),1e-30)).tolist(),norm_drift=max(baseline_err)))
 return out

def main():
 old=json.loads((P/'circumpunct_emergent_boundaries_results.json').read_text());out={'runs':[],'controls':[],'parameters':dict(T=T,eps=EPS,finite_phase=.1,mediator_kick=EPS,sample=SAMPLE,labels=M,selection='training cuts only; 2<=physical width<=32 and .03<=mass fraction<=.5; max four ranked by lowest summed training permeability; same material mass random shifts, closest width among 12 candidates')}
 for run in old['runs']:
  n,dt,seed=run['n'],run['dt'],run['seed'];x,states,ts,X=baseline(n,dt,seed);rng=np.random.default_rng(100+seed);rows=[]
  for t,state in states.items():
   row=next(r for r in run['rows'] if r['M']==M and r['start']==t-80);lev=row['levels'][0];ids=lev['cuts'];score=dict(zip(ids,lev['train_scores']));held=set(lev['held']);sel=np.where((ts>=t-1e-7)&(ts<=t+T+1e-7))[0];xx=X[sel];opts=[]
   if len(ids)<2:continue
   for a,b in zip(ids,np.roll(ids,-1)):
    size=(int(b)-a)%M;width=(xx[0,b]-xx[0,a])%128
    if .03<=size/M<=.5 and 2<=width<=32:opts.append((score[a]+score[int(b)],int(a),int(b)))
   pairs=[];meta=[]
   for _,a,b in sorted(opts)[:4]:
    size=(b-a)%M;width=(xx[0,b]-xx[0,a])%128;choices=rng.integers(0,M,12);choices=[int(c) for c in choices if c not in ids and (c+size)%M not in ids];choices=[c for c in choices if 2<=(xx[0,(c+size)%M]-xx[0,c])%128<=32]
    if not choices:continue
    c=min(choices,key=lambda c:abs(np.log(((xx[0,(c+size)%M]-xx[0,c])%128)/width)));dd=(c+size)%M;pairs += [(a,b),(c,dd)];meta.append(dict(t=t,a=a,b=b,control_a=c,control_b=dd,mass=size/M,both_held=a in held and b in held))
   if not pairs:continue
   ends=xx[:,np.array(pairs)];vals=test(state,x,dt,ends)
   for i,z in enumerate(meta):rows.append(dict(**z,inferred=vals[2*i],control=vals[2*i+1]))
  out['runs'].append(dict(n=n,dt=dt,seed=seed,rows=rows));print(n,seed,len(rows),flush=True);(P/'circumpunct_causal_individuality_results.json').write_text(json.dumps(out,indent=2))
 for n,dt in [(256,.01),(512,.005)]:
  L=48.;x,D,_=ops(n,L,dt);r,(_,a,*_)=solve(n,L,1.,1.,4.,4.,False)
  for name,p in [('stationary',a.astype(complex)),('uniform',np.full(n,np.sqrt(4/L),complex))]:
   state=(p,np.fft.fft(abs(p)**2)/D,np.zeros(n,complex));ends=np.tile(np.array([[20.,28.],[16.,32.]]),(round(T/SAMPLE)+1,1,1));v=test(state,x,dt,ends);out['controls'].append(dict(n=n,dt=dt,kind=name,stationary_residual=r['residual'] if name=='stationary' else None,rows=v));print(name,n,[(q['density_inside_retained'],q['density_outside_entered']) for q in v],flush=True)
 (P/'circumpunct_causal_individuality_results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
