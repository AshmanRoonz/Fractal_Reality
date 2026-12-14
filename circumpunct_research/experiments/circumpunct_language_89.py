"""Experiment 89. Requires torch, numpy, Experiment 88 module."""
import json
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from circumpunct_grammar_88 import X,Y,COST,TASKS
OUT=Path(__file__).resolve().parent
torch.set_num_threads(1)
V,T=17,6
truth=np.stack(list(TASKS.values()))
class TinyLM(nn.Module):
 def __init__(self):
  super().__init__(); d=32
  self.emb=nn.Embedding(V,d); self.pos=nn.Parameter(torch.randn(T,d)*.02)
  self.layer=nn.TransformerEncoderLayer(d,4,64,dropout=0,batch_first=True,norm_first=True)
  self.norm=nn.LayerNorm(d); self.head=nn.Linear(d,V)
  self.register_buffer('mask',torch.triu(torch.ones(T,T,dtype=torch.bool),diagonal=1))
 def forward(self,x):
  z=self.emb(x)+self.pos[:x.shape[1]]
  return self.head(self.norm(self.layer(z,src_mask=self.mask[:x.shape[1],:x.shape[1]])))
def records(ids,obs):
 return torch.tensor([[0,*[1+2*i+int(v) for i,v in enumerate(X[j])],9+a,15+int(obs[a,j])] for a in range(6) for j in ids])
def audit(obs,ids,test):
 votes=[]
 for a in range(6):
  err=(Y[:,ids]!=obs[a,ids]).sum(1); ix=np.flatnonzero(err==err.min()); ix=ix[COST[ix]==COST[ix].min()]; votes.append(Y[ix][:,test].mean(0))
 return np.array(votes).ravel()
def metrics(p,y,v):
 certain=(v==0)|(v==1); g=(v>.5).astype(int); accept=certain&(p==g); reject=certain&(p!=g)
 return dict(accepted=int(accept.sum()),wrong_accepted=int((accept&(p!=y)).sum()),wrong_caught=int((reject&(p!=y)).sum()),correct_rejected=int((reject&(p==y)).sum()),uncertain=int((~certain).sum()),grammar_correct=int((g==y).sum()),grammar_certain=int(certain.sum()),grammar_certain_correct=int((certain&(g==y)).sum()),corrected_correct=int((np.where(certain,g,p)==y).sum()))
def run(seed,noise):
 rng=np.random.default_rng(seed);torch.manual_seed(seed)
 ids=np.sort(rng.choice(16,10,replace=False));test=np.setdiff1d(np.arange(16),ids);obs=truth.copy()
 if noise:
  for a in range(6):obs[a,rng.choice(ids)]^=1
 train=records(ids,obs);m=TinyLM();opt=torch.optim.AdamW(m.parameters(),lr=.004)
 for step in range(320):
  logits=m(train[:,:-1]);losses=F.cross_entropy(logits.reshape(-1,V),train[:,1:].reshape(-1),reduction='none').reshape(-1,T)
  loss=(losses[:,:-1].mean()+3*losses[:,-1].mean())/4
  opt.zero_grad();loss.backward();opt.step()
 m.eval()
 with torch.no_grad():
  def pred(ids):
   r=records(ids,truth);l=m(r[:,:-1])[:,-1];return l[:,15:17].argmax(-1).numpy(),l.argmax(-1).numpy()
  p,full=pred(test);pt,_=pred(ids)
 y=truth[:,test].ravel()
 row=dict(seed=seed,noise=noise,train_states=ids.tolist(),test_states=test.tolist(),parameters=sum(p.numel() for p in m.parameters()),train_truth_accuracy=float((pt==truth[:,ids].ravel()).mean()),train_observed_accuracy=float((pt==obs[:,ids].ravel()).mean()),test_accuracy=float((p==y).mean()),unconstrained_accuracy=float((full==y+15).mean()),invalid_token_rate=float(((full<15)|(full>16)).mean()),wrong=int((p!=y).sum()),test_count=len(y),independent=metrics(p,y,audit(truth,ids,test)),shared=metrics(p,y,audit(obs,ids,test)),by_action=dict(zip(TASKS,[float((p.reshape(6,-1)[a]==truth[a,test]).mean()) for a in range(6)])))
 return row,m
def aggregate(rows):
 out={k:float(np.mean([r[k] for r in rows])) for k in ['train_truth_accuracy','train_observed_accuracy','test_accuracy','unconstrained_accuracy','invalid_token_rate']};out['test_count']=sum(r['test_count'] for r in rows);out['wrong']=sum(r['wrong'] for r in rows)
 for k in ['independent','shared']:
  a={j:sum(r[k][j] for r in rows) for j in rows[0][k]};n=out['test_count'];a.update(coverage=a['accepted']/n,accepted_accuracy=(a['accepted']-a['wrong_accepted'])/max(1,a['accepted']),grammar_accuracy=a['grammar_correct']/n,grammar_coverage=a['grammar_certain']/n,grammar_certain_accuracy=a['grammar_certain_correct']/max(1,a['grammar_certain']),corrected_accuracy=a['corrected_correct']/n);out[k]=a
 return out
if __name__=='__main__':
 rows=[]
 for seed in [11,22,33,44,101,102]:
  for noise in [0,1]:
   row,m=run(seed,noise);rows.append(row);print(seed,noise,row['test_accuracy'],flush=True)
   if seed==11 and noise==0:torch.save(m.state_dict(),OUT/'circumpunct_language_89_weights.pt')
 out={'parameters':rows[0]['parameters'],'training_steps':320,'vocabulary_size':V,'records_per_model':60,'grammar_candidates':len(Y),'primary':{str(n):aggregate([r for r in rows if r['seed']<100 and r['noise']==n]) for n in [0,1]},'replication':{str(n):aggregate([r for r in rows if r['seed']>=100 and r['noise']==n]) for n in [0,1]},'trials':rows}
 (OUT/'circumpunct_language_89_results.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items() if k!='trials'},indent=2))
