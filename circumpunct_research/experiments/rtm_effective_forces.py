"""Dimensionless effective interactions: continuum 1D NLS and 3D lattice Green functions. Different closures of local exchange, not physical force unification. Requires NumPy and SciPy."""
import numpy as np
from scipy.fft import irfftn
import csv
from pathlib import Path
OUT=Path(__file__).resolve().parent

def soliton(r,phase,h,dt,T=2):
    n=round(64/h); x=(np.arange(n)-n//2)*h
    u=1/np.cosh(x+r/2)+np.exp(1j*phase)/np.cosh(x-r/2)
    k=2*np.pi*np.fft.fftfreq(n,h); lin=np.exp(-.5j*k*k*dt); q0=h*np.sum(abs(u)**2)
    ts=[]; ds=[]; err=0
    for i in range(round(T/dt)+1):
        if i%round(.1/dt)==0:
            rho=abs(u)**2; a=x<0; b=x>0
            ds.append(np.sum(x[b]*rho[b])/sum(rho[b])-np.sum(x[a]*rho[a])/sum(rho[a]));ts.append(i*dt)
            err=max(err,abs(h*sum(rho)-q0)/q0)
        if i==round(T/dt):break
        u*=np.exp(.5j*dt*abs(u)**2)
        u=np.fft.ifft(lin*np.fft.fft(u));u*=np.exp(.5j*dt*abs(u)**2)
    t=np.array(ts)
    coef=np.linalg.lstsq(np.array([np.ones(len(ts)),t**2,t**4]).T,ds,rcond=None)[0]
    return 2*coef[1],ds[0],ds[-1],err

def green(N,mu):
    k=2*np.pi*np.fft.fftfreq(N); kz=2*np.pi*np.fft.rfftfreq(N)
    eig=2*(1-np.cos(k)); eigz=2*(1-np.cos(kz))
    den=eig[:,None,None]+eig[None,:,None]+eigz[None,None,:]+mu**2
    if mu==0:den[0,0,0]=np.inf # uniform neutralizing background
    U=irfftn(1/den,s=(N,N,N),axes=(0,1,2))
    rows=[]
    for r in range(3,25):
        f=(U[r-1,0,0]-U[r+1,0,0])/2
        theory=np.exp(-mu*r)*(1+mu*r)/(4*np.pi*r*r)
        rows.append(dict(N=N,mu=mu,r=r,green=U[r,0,0],force=f,continuum_force=theory,ratio=f/theory))
    return rows

def save(name,rows):
    with (OUT/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)

def main():
    rows=[]
    for h,dt in [(.125,.005),(.0625,.0025)]:
        for r in range(5,13):
            for phase in [0,np.pi/2,np.pi]:
                a,d0,d1,err=soliton(r,phase,h,dt)
                rows.append(dict(h=h,dt=dt,r=r,phase_deg=round(phase*180/np.pi),acceleration=a,initial_centroid_distance=d0,final_centroid_distance=d1,norm_error=err))
    save('rtm_effective_soliton_forces.csv',rows)
    for phase in [0,90,180]:
        sub=[a for a in rows if a['h']==.0625 and a['phase_deg']==phase]
        print('soliton phase',phase,[(a['r'],round(a['acceleration'],8)) for a in sub])
        if phase!=90:
            x=np.array([a['r'] for a in sub if a['r']>=7]); y=np.log(abs(np.array([a['acceleration'] for a in sub if a['r']>=7])))
            slope,intercept=np.polyfit(x,y,1); pred=slope*x+intercept
            slope2,intercept2=np.polyfit(np.log(x),y,1); pred2=slope2*np.log(x)+intercept2
            print('exponential alpha',-slope,'log RMSE',np.sqrt(np.mean((pred-y)**2)),'power exponent',-slope2,'log RMSE',np.sqrt(np.mean((pred2-y)**2)))
    print('max norm error',max(a['norm_error'] for a in rows))
    print('max abs acceleration difference between resolutions',max(abs(a['acceleration']-b['acceleration']) for a,b in zip(rows[:24],rows[24:])))
    field=[]
    for N in [96,160]:
        for mu in [0,.15,.3]:
            sub=green(N,mu);field+=sub
            s=[a for a in sub if 6<=a['r']<=16];r=np.array([a['r'] for a in s]);f=np.array([a['force'] for a in s]);ratio=np.array([a['ratio'] for a in s]);
            print('field',N,mu,'power exponent',-np.polyfit(np.log(r),np.log(f),1)[0],'max relative error',max(abs(ratio-1)), 'r=8,16',[(a['r'],a['force'],a['ratio']) for a in sub if a['r'] in [8,16]])
    save('rtm_effective_field_forces.csv',field)
if __name__=='__main__':main()
