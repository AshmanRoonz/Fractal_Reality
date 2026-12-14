import numpy as np
import networkx as nx
import matplotlib.pyplot as plt
from scipy.spatial import Delaunay
from scipy.ndimage import gaussian_filter

def run(seed,memory):
 r=np.random.default_rng(seed); p=r.uniform(-1,1,(80,2)); tri=Delaunay(p).simplices; edges=np.unique(np.sort(np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[0,2]]]),axis=1),axis=0); a,b=edges.T; dist=np.linalg.norm(p[a]-p[b],axis=1); local=np.exp(-dist**2/.12); w=np.zeros(len(a)); x=r.random(80); hist=[]; snaps=[]
 for t in range(600):
  drive=0 if 350<=t<450 else .22*np.exp(-np.sum(p*p,axis=1)/.7)
  signal=local*(.3+.7*np.minimum(x[a],x[b])); w=.97*w+.03*signal if memory else signal
  if t==250: x[:20]=0; w[(a<20)|(b<20)]=0
  incoming=np.zeros(80); degree=np.zeros(80); np.add.at(incoming,a,w*x[b]); np.add.at(incoming,b,w*x[a]); np.add.at(degree,a,local); np.add.at(degree,b,local)
  x=np.clip(.75*x+drive+.24*incoming/(degree+1e-9),0,1)
  g=nx.Graph();g.add_nodes_from(range(80));g.add_edges_from(edges[w>.35]); cycles=nx.cycle_basis(g); hist.append([g.number_of_edges(),sum(d>=3 for _,d in g.degree()),len(cycles),x.mean()]);
  if t in [249,349,449,599]: snaps.append((w.copy(),x.copy()))
 return p,edges,np.array(hist),snaps
if __name__=='__main__':
 results={m:[run(s,m) for s in range(5)] for m in [False,True]}; fig,ax=plt.subplots(2,4,figsize=(13,7));
 for i,m in enumerate(results):
  p,e,h,sn=results[m][0]
  for j,(w,x) in enumerate(sn):
   z=ax[i,j];z.scatter(*p.T,c=x,vmin=0,vmax=1,s=18,cmap='viridis');
   for (a,b),v in zip(e,w):
    if v>.35:z.plot(*p[[a,b]].T,color='gray',alpha=.6,lw=.7)
   z.set_title(('Memory' if m else 'Instant')+' '+['baseline','recovery','sleep','wake'][j]);z.set_aspect('equal');z.axis('off')
  h=np.mean([v[2] for v in results[m]],axis=0); print(m,h[[249,349,449,599]])
 fig.tight_layout();fig.savefig('/mnt/data/circumpunct_experiment12.png',dpi=150)
 np.savez('/mnt/data/circumpunct_experiment12.npz',instant=np.array([v[2] for v in results[False]]),memory=np.array([v[2] for v in results[True]]))
