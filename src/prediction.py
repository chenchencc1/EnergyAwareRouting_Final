import json,time,pickle
from pathlib import Path
import numpy as np
import torch
from torch import nn
from sklearn.ensemble import RandomForestRegressor
from .environment import trajectory

torch.set_num_threads(2)
class Recurrent(nn.Module):
    def __init__(self,kind,hidden):
        super().__init__(); self.rnn=getattr(nn,kind)(6,hidden,batch_first=True); self.head=nn.Linear(hidden,1)
    def forward(self,x): return self.head(self.rnn(x)[0][:,-1]).squeeze(-1)

def windows(obs,w):
    return np.stack([obs[t-w:t].transpose(1,0,2) for t in range(w,len(obs))]).astype('float32')

def dataset(root,cfg,w):
    parts=[[],[],[]]; labels=[[],[],[]]
    count=cfg['trajectories']; a=int(count*.7); b=int(count*.85)
    for seed in range(count):
        tr=trajectory(10000+seed,cfg['trajectory_steps'],cfg['training_edges'])
        i=0 if seed<a else 1 if seed<b else 2
        parts[i].append(windows(tr['obs'],w).reshape(-1,w,6)); labels[i].append(tr['target'][w:].reshape(-1))
    return [(np.concatenate(x),np.concatenate(y).astype('float32')) for x,y in zip(parts,labels)]

def train(root,cfg,w=10,h=32):
    dest=Path(root)/'checkpoints'/f'w{w}_h{h}'; dest.mkdir(parents=True,exist_ok=True)
    if (dest/'complete.json').exists():
        saved=json.loads((dest/'complete.json').read_text())
        if saved['config']!=cfg: raise ValueError('Checkpoint configuration differs; use a fresh project copy or archive old checkpoints.')
        return
    torch.manual_seed(42); np.random.seed(42)
    (x,y),(v,z),(test,truth)=dataset(root,cfg,w)
    mean=x.mean((0,1)); std=x.std((0,1)).clip(.001); np.savez(dest/'normalization.npz',mean=mean,std=std)
    xn=torch.from_numpy((x-mean)/std); vn=torch.from_numpy((v-mean)/std); yn=torch.from_numpy(y)
    metrics=[]; predictions={}; histories={}
    for kind in ['GRU','LSTM']:
        model=Recurrent(kind,h); opt=torch.optim.Adam(model.parameters(),lr=.001); best=float('inf'); stale=0; hist=[]
        for epoch in range(cfg['epochs']):
            model.train(); total=0
            for ids in torch.randperm(len(x)).split(cfg['batch_size']):
                opt.zero_grad(); loss=nn.functional.binary_cross_entropy_with_logits(model(xn[ids]),yn[ids]); loss.backward(); opt.step(); total+=loss.item()*len(ids)
            model.eval()
            with torch.no_grad():
                pred=torch.cat([model(b) for b in vn.split(4096)]); val=nn.functional.binary_cross_entropy_with_logits(pred,torch.from_numpy(z)).item()
            hist.append([epoch+1,total/len(x),val]); print(f'{w=} {h=} {kind} epoch={epoch+1} val={val:.5f}',flush=True)
            if val<best-1e-5: best=val; stale=0; torch.save(model.state_dict(),dest/f'{kind}.pt')
            else: stale+=1
            if stale>=cfg['patience']: break
        histories[kind]=hist
    rf=RandomForestRegressor(n_estimators=100,min_samples_leaf=20,max_depth=16,n_jobs=2,random_state=42)
    rf.fit(x.reshape(len(x),-1),y)
    with open(dest/'RF.pkl','wb') as f: pickle.dump(rf,f)
    for name in ['MA','EWMA','RF','LSTM','GRU']:
        start=time.perf_counter(); p=predict(dest,test,name,w,h); elapsed=time.perf_counter()-start
        # Average Bernoulli score across all 20 target probes (not squared proportion error).
        metrics.append(dict(model=name,mae=float(abs(p-truth).mean()),rmse=float(np.sqrt(((p-truth)**2).mean())),brier=float((p*p-2*p*truth+truth).mean()),inference_us=elapsed/len(p)*1e6,samples=len(p)))
        predictions[name]=p
    import pandas as pd
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False)
    np.savez_compressed(dest/'test_predictions.npz',truth=truth,**predictions)
    (dest/'history.json').write_text(json.dumps(histories)); (dest/'complete.json').write_text(json.dumps(dict(config=cfg,window=w,hidden=h,train=len(x),validation=len(v),test=len(test),split='independent trajectory seeds 70/15/15')))

_CACHE={}
def predict(dest,x,name,w,h):
    if name=='MA': return x[:,:,0].mean(1)
    if name=='EWMA':
        p=x[:,0,0].copy()
        for t in range(1,w): p=.3*x[:,t,0]+.7*p
        return p
    key=(str(dest),name)
    if key not in _CACHE:
        if name=='RF':
            with open(Path(dest)/'RF.pkl','rb') as f: _CACHE[key]=pickle.load(f)
        else:
            m=Recurrent(name,h); m.load_state_dict(torch.load(Path(dest)/f'{name}.pt',weights_only=True)); m.eval(); norm=np.load(Path(dest)/'normalization.npz'); _CACHE[key]=(m,norm['mean'],norm['std'])
    if name=='RF': return _CACHE[key].predict(x.reshape(len(x),-1))
    m,mean,std=_CACHE[key]
    with torch.no_grad(): return torch.cat([torch.sigmoid(m(torch.from_numpy(((b-mean)/std).astype('float32')))) for b in np.array_split(x,max(1,int(np.ceil(len(x)/4096))))]).numpy()
