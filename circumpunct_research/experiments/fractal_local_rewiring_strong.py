import csv, random
from fractal_local_rewiring import make,step,metrics,ROOT
rows=[]
for kind in ['random','cubic']:
    for rep in range(3):
        seed=2000+rep;base=make(8,kind,seed)
        for strength in [2,4]:
            g=[s.copy() for s in base]; rng=random.Random(seed+strength); attempts=15*len(g)
            accepted=sum(step(g,rng,-2,strength) for _ in range(attempts))
            rows.append(dict(n=len(g),start=kind,rep=rep,strength=strength,attempts=attempts,accepted=accepted,**metrics(g)))
with (ROOT/'fractal_local_rewiring_strong.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
# Connected counterexample: ring of 18 six-by-six complete bipartite blocks.
# Replace one bond per block by a cyclic cross-block bond; degrees remain six.
n=216;g=[set() for _ in range(n)]
for k in range(18):
    for i in range(6):
        for j in range(6,12):
            if (i,j)!=(0,6):
                a,b=12*k+i,12*k+j;g[a].add(b);g[b].add(a)
    a,b=12*k,12*((k+1)%18)+6;g[a].add(b);g[b].add(a)
result=metrics(g)
with (ROOT/'fractal_local_rewiring_counterexample.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=result.keys());w.writeheader();w.writerow(result)
print(result)
