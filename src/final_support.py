import hashlib,json,os,uuid,shutil,fcntl
from pathlib import Path
import numpy as np
import pandas as pd

def digest(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()

def additional_metrics(frame,c,events,warmup):
 rows=[]; dt=c['physics']['dt']; stop=events[0]['stop']-warmup if events else None; start=events[0]['start']-warmup if events else None
 for method,g in frame.groupby('method'):
  recovery=g[(g.t>=stop)&(g.ontime==1)] if stop is not None else g.iloc[:0]
  event=bool(len(recovery)); duration=float(recovery.iloc[0].t-stop) if event else len(g)-stop if stop is not None else np.nan
  high=g.gap_kw>=.5*c['physics']['pmax']; fault=(g.t>=start)&(g.t<stop) if start is not None else np.zeros(len(g),bool)
  valid=(g.path>=0)&(g.path.shift()>=0)
  row=dict(method=method,recovery_observed=int(event) if stop is not None else np.nan,recovery_censored=int(not event) if stop is not None else np.nan,recovery_periods=duration,recovery_observation_end=len(g)-1,fault_ens_kwh=g.loc[fault,'loss_kw'].sum()*dt,high_gap_requests=int(high.sum()),high_gap_ens_kwh=g.loc[high,'loss_kw'].sum()*dt,high_gap_ontime=g.loc[high,'ontime'].mean(),valid_switch_rate=((g.path!=g.path.shift())&valid).sum()/max(1,valid.sum()))
  for request in ['charge','discharge','zero']:
   q=g[g.request_type==request]; row[request+'_requests']=len(q); row[request+'_ontime']=q.ontime.mean(); row[request+'_ens_kwh']=q.loss_kw.sum()*dt
  for reason in ['no_path','packet_loss','timeout']: row[reason+'_requests']=int((g.delivery_reason==reason).sum())
  rows.append(row)
 return pd.DataFrame(rows)

def fingerprint(c,case,seed):
 root=Path(__file__).resolve().parents[1]
 payload=dict(config=c,case=case,seed=seed,source={str(p.relative_to(root)):digest(p) for p in sorted((root/'src').glob('*.py'))},models={p.name:digest(p) for p in sorted(Path(c['model_dir']).glob('*')) if p.is_file()})
 return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()

def verify_files(dest):
 done=json.loads((dest/'complete.json').read_text())
 required={'environment.npz','manifest.json','metrics.csv','timeseries.csv.gz'}
 if not required<=set(done['files']): raise ValueError('Incomplete success marker')
 for name,h in done['files'].items():
  if not (dest/name).is_file() or digest(dest/name)!=h: raise ValueError('Corrupt/missing file: '+name)
 return done

def run_transaction(out,c,case,seed):
 from .simulation_final import simulate
 out=Path(out); dest=out/case['id']/str(seed); dest.parent.mkdir(parents=True,exist_ok=True)
 with open(dest.parent/(str(seed)+'.lock'),'a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  fp=fingerprint(c,case,seed)
  if dest.exists():
   done=verify_files(dest)
   if done['fingerprint']!=fp: raise ValueError('Run identity changed')
   return
  staging=out/'.staging'/uuid.uuid4().hex
  try:
   simulate(staging,c,case,seed); actual=staging/case['id']/str(seed)
   done=dict(fingerprint=fp,files={p.name:digest(p) for p in actual.iterdir() if p.is_file()})
   (actual/'complete.json').write_text(json.dumps(done,sort_keys=True)); verify_files(actual)
   os.rename(actual,dest)
   shutil.rmtree(staging)
  except BaseException as e:
   staging.mkdir(parents=True,exist_ok=True); (staging/'failure.json').write_text(json.dumps(dict(case=case,seed=seed,error=repr(e))))
   raise
