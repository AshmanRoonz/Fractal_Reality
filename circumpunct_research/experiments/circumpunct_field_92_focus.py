"""Adjoint wave refocusing, a complementary test to Experiment 92."""
from circumpunct_field_92 import *
def focus(H,src,obs,times,rng):
    d,Q=np.linalg.eigh(H);U=np.einsum('ok,tk,nk->ton',Q[obs],np.exp(-1j*np.outer(times,d)),Q,optimize=True).reshape(-1,len(H))
    stats={k:[] for k in ['matched','random_phase','single_time']}; hits={k:[] for k in stats}
    for j in src:
        mask=rng.random(len(U))<.5;B=U[mask];y=B[:,j];
        for k,z in [('matched',B.conj().T@y),('random_phase',B.conj().T@(np.abs(y)*np.exp(1j*rng.uniform(0,2*np.pi,len(y))))),('single_time',U[14*len(obs):15*len(obs)].conj().T@U[14*len(obs):15*len(obs),j])]:
            E=abs(z)**2;stats[k].append(float(E[j]/E.sum()));hits[k].append(int(E.argmax()==j))
    return {k:{'fraction':float(np.mean(stats[k])),'peak':float(np.mean(hits[k]))} for k in stats}
if __name__=='__main__':
    data=json.loads((O/'circumpunct_field_92_results.json').read_text());rows=[]
    for row in data['trials']:
        _,e=run(row['seed'],'ring',.04);H,nodes,src,tip,axis=graph(e);r=focus(H,src,tip,np.array(data['time_samples']),np.random.default_rng(row['seed']+1));rows.append({'seed':row['seed'],**r})
    def agg(rows):return {k:{m:float(np.mean([r[k][m] for r in rows])) for m in ['fraction','peak']} for k in ['matched','random_phase','single_time']}
    result={'primary':agg(rows[:10]),'replication':agg(rows[10:]),'trials':rows};(O/'circumpunct_field_92_focus_results.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='trials'}))
