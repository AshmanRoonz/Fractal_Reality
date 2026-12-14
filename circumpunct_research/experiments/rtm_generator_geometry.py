import numpy as np, csv, math
from collections import deque
from itertools import combinations
from pathlib import Path
OUT=Path(__file__).resolve().parent
rng=np.random.default_rng(20261211)
def make_torus(lengths, redundant=False):
    n=math.prod(lengths); x=np.arange(n).reshape(lengths); label=rng.permutation(n); perms=[]
    for j in range(len(lengths)):
        p=np.empty(n,dtype=int); p[label]=label[np.roll(x,-1,axis=j).ravel()]; perms.append(p)
    if redundant: perms.append(perms[0][perms[1]])
    return perms, int(label[0])
def bfs(perms,start):
    n=len(perms[0]); adj=np.stack(perms+[np.argsort(p) for p in perms]); dist=np.full(n,-1); dist[start]=0; frontier=np.array([start]); step=0
    while len(frontier):
        nxt=np.unique(adj[:,frontier]); nxt=nxt[dist[nxt]<0]; step+=1; dist[nxt]=step; frontier=nxt
    return dist
rows=[]
for d,lengths in enumerate([(4096,), (64,64),(16,16,16),(8,8,8,8),(8,8,4,4,4),(4,4,4,4,4,4)],1):
    p,s=make_torus(lengths); dist=bfs(p,s); assert np.all(dist>=0)
    exact=sum((l//2)/2 for l in lengths); assert abs(np.mean(dist)-exact)<1e-9
    rows.append(dict(name=f'{d}D torus',generators=d,degree=2*d,commuting=1,mean_distance=np.mean(dist),diameter=max(dist),ball1=sum(dist<=1),ball2=sum(dist<=2),ball3=sum(dist<=3)))
p,s=make_torus((64,64),True); dist=bfs(p,s); rows.append(dict(name='2D + redundant generator',generators=3,degree=6,commuting=1,mean_distance=np.mean(dist),diameter=max(dist),ball1=sum(dist<=1),ball2=sum(dist<=2),ball3=sum(dist<=3)))
for k in [2,3,4]:
    stats=[]
    for _ in range(20):
        p=[rng.permutation(4096) for i in range(k)]; dist=bfs(p,0); assert np.all(dist>=0)
        comm=np.mean([np.mean(a[b]==b[a]) for a,b in combinations(p,2)])
        stats.append([comm,np.mean(dist),max(dist),sum(dist<=1),sum(dist<=2),sum(dist<=3), np.mean([len(set(v)) for v in np.stack(p+[np.argsort(z) for z in p]).T])])
    m=np.mean(stats,axis=0); rows.append(dict(name=f'Random {k} generators (20 mean)',generators=k,degree=m[6],commuting=m[0],mean_distance=m[1],diameter=m[2],ball1=m[3],ball2=m[4],ball3=m[5]))
# Infinite balls, measured purely by transformations: Heisenberg group normal form
# A(x,y,z)=(x+1,y,z), B(x,y,z)=(x,y+1,z+x), inverses exact.
seen={(0,0,0)}; front=seen.copy(); growth=[]
for r in range(1,33):
    nxt=set()
    for x,y,z in front:
        nxt.update(((x+1,y,z),(x-1,y,z),(x,y+1,z+x),(x,y-1,z-x)))
    front=nxt-seen; seen.update(front)
    growth.append(dict(radius=r,heisenberg=len(seen),abelian2=1+2*r*(r+1),abelian3=sum(2**j*math.comb(3,j)*math.comb(r,j) for j in range(min(r,3)+1))))
for data,name in [(rows,'rtm_generator_geometry_results.csv'),(growth,'rtm_generator_growth.csv')]:
    with open(OUT/name,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0])); w.writeheader();w.writerows(data)
for row in rows: print(row)
for r in [4,8,16,32]: print(growth[r-1])
for key in ['heisenberg','abelian2','abelian3']:
    print(key,'growth exponent 16->32',math.log(growth[31][key]/growth[15][key],2))
for c in [0,0.5,1,2,4,5,8,16,24,64,1100]:
    best=min(rows[:6],key=lambda r:r['mean_distance']+c*r['generators']); print('cost',c,best['name'],best['mean_distance']+c*best['generators'])
