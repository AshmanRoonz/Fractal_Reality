import numpy as np
from scipy.linalg import eigh
import csv
from pathlib import Path
OUT=Path(__file__).resolve().parent

def spectrum(n,omegas,sites,g=.3):
    m=len(omegas); K=np.zeros((n+m,n+m)); K[:n,:n]=3*np.eye(n)-np.roll(np.eye(n),1,axis=0)-np.roll(np.eye(n),-1,axis=0)
    for i,(o,s) in enumerate(zip(omegas,sites)):
        K[n+i,n+i]=o*o; K[n+i,s]=K[s,n+i]=-g
    vals,V=eigh(K); assert vals[0]>0
    return np.sqrt(vals),V,K

def evolution(w,V,K,n,t):
    # Initially displace first internal oscillator by 1, all other coordinates and momenta zero.
    coeff=V[n,:]; phase=w[:,None]*t[None,:]
    x=V@(coeff[:,None]*np.cos(phase)); p=V@(-w[:,None]*coeff[:,None]*np.sin(phase))
    E=.5*np.sum(p*p+x*(K@x),axis=0); E0=.5*K[n,n]
    bare=(p[n:]**2+np.diag(K)[n:,None]*x[n:]**2)/2/E0
    return bare, np.max(np.abs(E/E0-1))

def pair(n,d,o2,g=.3):
    w,V,K=spectrum(n,[.8,o2],[0,d],g); low=w[w<1]; split=low[1]-low[0]; tbeat=np.pi/split
    t=np.linspace(0,tbeat,1501); bare,err=evolution(w,V,K,n,t)
    return dict(n=n,separation=d,omega2=o2,g=g,mode1=low[0],mode2=low[1],split=split,half_beat=tbeat,receiver_peak=bare[1].max(),receiver_at_half_beat=bare[1,-1],energy_error=err)

def single(n,o):
    w,V,K=spectrum(n,[o],[0]); t=np.linspace(50,100,1001); bare,err=evolution(w,V,K,n,t); outside=(w<1)|(w>np.sqrt(5)); frac=np.sum((w[outside]*V[n,outside])**2)/o**2
    return dict(n=n,omega=o,low_mode=w[0],high_mode=w[-1],out_of_band_energy=frac,late_bare_mean=bare.mean(),energy_error=err)

if __name__=='__main__':
    pairs=[pair(n,d,o) for n in [256,512] for d,o in [(1,.8),(2,.8),(4,.8),(8,.8),(12,.8),(4,.82),(4,.85),(4,.9)]]
    single_rows=[single(n,o) for n in [256,512] for o in [.6,.8,1.,1.2,1.5,2.,2.4]]
    for fname,rows in [('fractal_internal_resonance_pairs.csv',pairs),('fractal_internal_resonance_single.csv',single_rows)]:
        with (OUT/fname).open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    for r in pairs+single_rows:
        if r['n']==256: print(r)
