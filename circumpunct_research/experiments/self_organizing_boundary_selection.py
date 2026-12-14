"""Independent validation of whether to adopt a hierarchy; imports main experiment."""
from self_organizing_corrigibility import *

def main():
    rows=[]
    for seed in range(SEEDS):
        rng=np.random.default_rng(9100+seed)
        true=rng.permutation(N); new=rng.permutation(N)
        train=events(rng,true,TRAIN); p=train.mean()
        for regime in ['structured','iid','changed']:
            if regime=='iid':
                tr=(rng.random((TRAIN,N))<p).astype(np.uint8)
                valid=(rng.random((200,N))<p).astype(np.uint8)
                test=(rng.random((TEST,N))<p).astype(np.uint8)
            else:
                tr=train
                valid=events(rng,true if regime=='structured' else new,200)
                test=events(rng,true if regime=='structured' else new,TEST)
            order=learn(tr)
            vb=report(valid,order,np.zeros_like(valid))[2]
            tb=report(test,order,np.zeros_like(test))[2]
            # Require >= 10% expected saving; independent validation costs are counted separately.
            adopt=vb<=.9*N
            rows.append(dict(seed=seed,regime=regime,validation_bits=vb,test_hierarchy_bits=tb,adopt=adopt,chosen_test_bits=tb if adopt else N))
    path=Path(__file__).with_suffix('.csv')
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    for r in ['structured','iid','changed']:
        a=[x for x in rows if x['regime']==r]
        print(r, sum(x['adopt'] for x in a), np.mean([x['validation_bits'] for x in a]), np.mean([x['chosen_test_bits'] for x in a]))
if __name__=='__main__':main()
