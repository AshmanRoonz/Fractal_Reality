import numpy as np, networkx as nx, json
from scipy.linalg import eigh
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
from pathlib import Path
N=128

def nested(seed, strength=1):
    rng=np.random.default_rng(seed); g=nx.Graph();g.add_nodes_from(range(N))
    for a in range(16):
        ids=range(a*8,a*8+8)
        for i in ids:
            for j in range(i+1,a*8+8):g.add_edge(i,j)
    for a in range(4):
        for i in range(a*4,a*4+4):
            for j in range(i+1,a*4+4):
                for _ in range(2*strength):g.add_edge(8*i+int(rng.integers(8)),8*j+int(rng.integers(8)))
    for i in range(4):
        for j in range(i+1,4):
            for _ in range(strength):g.add_edge(32*i+int(rng.integers(32)),32*j+int(rng.integers(32)))
    return g

def analyze(g,seed,truth=False):
    rng=np.random.default_rng(seed+1000); order=rng.permutation(N).tolist()
    A=nx.to_numpy_array(g,nodelist=order); L=np.diag(A.sum(axis=1))-A
    vals,V=eigh(L); vals=np.maximum(0,vals)
    # No candidate labels or expected counts used in selection.
    gaps=[(k,float(vals[k]/max(vals[k-1],1e-14))) for k in range(2,N)]
    # criterion chosen in advance: adjacent rates differ by factor >= 3
    selected=[(k,ratio) for k,ratio in gaps if ratio>=3]
    out={'edges':g.number_of_edges(),'selected':[],'largest_gaps':sorted(gaps,key=lambda x:-x[1])[:5], 'eigenvalues':vals.tolist()}
    labels={}
    for k,ratio in selected:
        pred=KMeans(n_clusters=k,n_init=10,random_state=seed).fit_predict(V[:,:k]);labels[k]=pred
        t=1/np.sqrt(vals[k-1]*vals[k]); slow=np.exp(-t*vals[k-1]);fast=np.exp(-t*vals[k]);
        E=np.eye(k)[pred]; E=E/np.sqrt(E.sum(axis=0)); P=E@E.T
        H=(V*np.exp(-t*vals))@V.T
        # Relative Frobenius mismatch of propagator against projection at selected time
        row={'k':k,'ratio':ratio,'slow_rate':float(vals[k-1]),'fast_rate':float(vals[k]),'time':float(t),'slow_survival':float(slow),'fast_survival':float(fast),'cluster_sizes':sorted(np.bincount(pred).tolist()),'projector_overlap':float(np.linalg.norm(E.T@V[:,:k],'fro')**2/k),'heat_projector_error':float(np.linalg.norm(H-P,'fro')/np.linalg.norm(P,'fro'))}
        if truth:row['ari_fine']=float(adjusted_rand_score(np.array(order)//8,pred));row['ari_coarse']=float(adjusted_rand_score(np.array(order)//32,pred))
        out['selected'].append(row)
    if 4 in labels and 16 in labels:
        p,q=labels[4],labels[16];out['nested_impurity']=int(sum(sum(q==j)-max(np.bincount(p[q==j],minlength=4)) for j in range(16)))
    return out

out={}
for seed in range(10):
    g=nested(seed);out[f'nested_{seed}']=analyze(g,seed,True)
    h=g.copy();nx.double_edge_swap(h,nswap=10*g.number_of_edges(),max_tries=100*g.number_of_edges(),seed=seed);out[f'rewired_{seed}']=analyze(h,seed)
    # increase cross group connectivity, keeping same elementary edge strength
    out[f'mixed_{seed}']=analyze(nested(seed,8),seed,True)
g=nx.convert_node_labels_to_integers(nx.grid_2d_graph(8,16,periodic=True));out['grid']=analyze(g,0)
p=Path(__file__).with_name('circumpunct_natural_scales_results.json');p.write_text(json.dumps(out,indent=2))
for typ in ['nested','rewired','mixed','grid']:
    rows=[v for k,v in out.items() if k.startswith(typ)]
    print(typ, [ [r['k'] for r in v['selected']] for v in rows])
    for k in (4,16):
        sel=[r for v in rows for r in v['selected'] if r['k']==k]
        if sel: print(k,{key:round(float(np.mean([r[key] for r in sel])),6) for key in ['ratio','time','projector_overlap','heat_projector_error','slow_survival','fast_survival']+(['ari_coarse','ari_fine'] if 'ari_coarse' in sel[0] else [])})
    print('example top gaps',rows[0]['largest_gaps']); print('impurities',[v.get('nested_impurity') for v in rows])
