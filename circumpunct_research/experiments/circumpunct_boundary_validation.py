from circumpunct_boundary_model import *
for T,seed in [(6000,43),(12000,44)]:
 for ctrl in [False,True]:
  h,w=run(24,1.,T=T,seed=seed,random_control=ctrl)
  for th in [1.5,2,3]:
   a=[metric(x,y,th) for x,y in zip(h,w)];v=[x for x in a if x[0]]; print(T,seed,ctrl,th,len(v),np.round(np.mean([x[1:3] for x in v],axis=0),3) if v else '-', 'sizes', [list(map(int,x[3])) for x in a[:4]],flush=True)
  if not ctrl:
   # average within group/outgroup relative attention, using detected groups from first half and weights from second half
   vals=[]
   for x,y in zip(h,w):
    mask,sizes=groups(y[:len(y)//2].mean(0)); z=y[len(y)//2:].mean(0)
    if mask.any() and (~mask).any(): vals.append([z[mask].sum()/z.sum(),mask.mean(),z[mask].mean()/z[~mask].mean()])
   print('attention fractions',np.round(np.mean(vals,axis=0),3),flush=True)
