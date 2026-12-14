from rtm_coupled_wholes import *
rows=[]
for n,L,dt in [(48,24,.02),(64,32,.04)]:
 f=Field(n,L,0,G);p=f.ground(); print('ground',n,L,dt,f.measure(p,False),flush=True)
 for d in [5,7,9]:
  a=f.shift(p,-d/2);b=f.shift(p,d/2)
  for phase in [0,np.pi]:
   result=f.evolve(f.norm(a+np.exp(1j*phase)*b,2*M),dt=dt)
   row=dict(n=n,L=L,dt=dt,distance=d,phase=round(phase,5),**result);rows.append(row);print(row,flush=True)
with open(OUT/'rtm_coupled_wholes_check.csv','w') as fp:
 w=csv.DictWriter(fp,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
