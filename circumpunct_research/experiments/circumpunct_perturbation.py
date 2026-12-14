import numpy as np
from circumpunct_local_law import N, F, k, Du, Dv, lap, init, peaks

def step(u,v):
    r=u*v*v
    return u+Du*lap(u)-r+F*(1-u),v+Dv*lap(v)+r-(F+k)*v

def simulate(seed):
    u,v=init(seed,'seeded')
    for t in range(6000): u,v=step(u,v)
    xy=peaks(v); coords=np.indices(v.shape)
    # strongest peak, measured after emergence, not assigned beforehand
    x,y=xy[np.argmax(v[tuple(xy.T)])]
    def radius(x,y):
        return np.hypot((coords[0]-x+N/2)%N-N/2,(coords[1]-y+N/2)%N-N/2)
    r=radius(x,y); q=radius((x+N//2)%N,(y+N//2)%N)
    core=r<=2; shell=(r>=4)&(r<=7); far=(q>=4)&(q<=7)
    states=[(u.copy(),v.copy()) for _ in range(4)]
    # equal additive substrate pulses on equal-size annuli; core pulse separate
    states[1][0][shell]+=.05; states[2][0][far]+=.05; states[3][0][core]+=.05
    out=[]
    for t in range(1,101):
        states=[step(a,b) for a,b in states]
        if t in (10,25,50,100):
            base=states[0][1]
            out.append((t,*[float(np.sqrt(np.mean((states[i][1][mask]-base[mask])**2))) for i,mask in [(1,core),(2,core),(3,shell)]]))
    return (int(x),int(y)),out
if __name__=='__main__':
    for seed in range(3):print(seed,simulate(seed))
