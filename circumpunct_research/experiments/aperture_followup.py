from reversible_wave_aperture import *
r,f,*_=radial(3,600)
for name,cases in [('weak',[(5,.7,128,.1,0,True),(10,.7,128,.1,0,True),(15,.7,128,.1,0,True),(10,1.,128,.1,0,True),(5,1.,128,.1,0,True),(10,.7,192,.05,0,True),(10,.7,128,.1,1,True)]),('controls',[(5,.7,192,.05,0,True),(5,.7,128,.1,0,False),(2,1.4,128,.1,0,True),(2,1.4,128,.1,0,False),(3,1.,128,.1,0,True),(3,1.,128,.1,0,False)])]:
 rows=[];times=[]
 for M,k,N,dt,seed,back in cases:
  row,ts,arr=run(r,f,M,k,N=N,dt=dt,seed=seed,back=back);rows.append(row);times.extend([dict(case=len(rows),**s) for s in ts]);print(name,row,flush=True);save(f'reversible_wave_aperture_{name}.csv',rows);save(f'reversible_wave_aperture_{name}_timeseries.csv',times)
