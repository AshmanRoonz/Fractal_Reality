from circumpunct_persistent_60 import *
path=OUT/'circumpunct_persistent_60_trace.json'
d=json.loads(path.read_text()); cp=d['checkpoint']; events=d['events']
def replay(events, posterior=None, gate=False, gate_model=None, head='0'*64, seen=None, duplicate=False):
    p=np.full(256,1/256,np.float32) if posterior is None else np.array(posterior,np.float32)
    gm=np.zeros(64,bool) if gate_model is None else np.array(gate_model,bool)
    seen={} if seen is None else seen.copy(); skips=0
    for e in events:
        incoming=[e,e] if duplicate and e['type']=='observation' and e['step']%7==0 else [e]
        for item in incoming:
            if item['id'] in seen:
                assert item==seen[item['id']]; skips+=1; continue
            ev={k:v for k,v in item.items() if k!='hash'}
            head=hash_event(head,ev); assert head==item['hash']; seen[item['id']]=item
            if item['type']=='observation':
                p=p*(1-HAZARD)+HAZARD/256
                p=(p*np.where(P[:,item['query']]==item['value'],1-NOISE,NOISE)).astype(np.float32); p/=p.sum()
            else:
                gm=ROOT[p.argmax()].copy(); errors=int((gm[item['inputs']]!=np.array(item['observations'])).sum()); gate=errors/V<=.15
                assert errors==item['errors'] and gate==item['passed']
    return p,gate,gm,head,seen,skips
before=[e for e in events if e['step']<cp['next_step']]; after=[e for e in events if e['step']>=cp['next_step']]
a=replay(before); b=replay(events); c=replay(after,cp['posterior'],cp['gate'],cp['gate_model'],cp['head_hash'],a[4],True); dd=replay(events,duplicate=True)
r={'checkpoint_prefix_error':float(np.max(np.abs(a[0]-cp['posterior']))),'resume_posterior_error':float(np.max(np.abs(b[0]-c[0]))),'resume_gate_equal':bool(b[1]==c[1] and np.array_equal(b[2],c[2])),'resume_hash_equal':b[3]==c[3],'duplicates_received_and_ignored':dd[5],'duplicate_replay_error':float(np.max(np.abs(b[0]-dd[0]))),'duplicate_gate_equal':bool(b[1]==dd[1] and np.array_equal(b[2],dd[2]))}
assert r['resume_posterior_error']==0 and r['duplicate_replay_error']==0 and r['resume_gate_equal'] and r['resume_hash_equal']
p=OUT/'circumpunct_persistent_60_results.json'; j=json.loads(p.read_text()); j['replay_verification']=r; p.write_text(json.dumps(j,indent=2)); print(r)
