from pathlib import Path
import json,sys
import numpy as np
import pandas as pd
from src.final_support import verify_files,fingerprint,additional_metrics,digest
from src.environment_final import battery

def audit_run(dest,expected,cfg,seed):
 done=verify_files(dest)
 if done['fingerprint']!=fingerprint(cfg,expected,seed): raise ValueError('Code/model/config identity mismatch')
 meta=json.loads((dest/'manifest.json').read_text()); c=meta['config']; p=c['physics']; cap=c['capacity']; dt=p['dt']; steps=round(c['days']*24/dt)
 assert meta['seed']==seed and c['id']==expected['id']
 f=pd.read_csv(dest/'timeseries.csv.gz'); m=pd.read_csv(dest/'metrics.csv'); env=np.load(dest/'environment.npz')
 assert set(f.method)==set(c['methods'])==set(m.method) and len(m)==len(c['methods'])
 paths=meta['paths']; edges=env['edges']; inc=env['incidence']; warmup=meta['warmup']
 for i,path in enumerate(paths):
  assert len(set(path))==len(path) and path[0]==0 and path[-1]==c['nodes']//2
  wanted={tuple(sorted(pair)) for pair in zip(path,path[1:])}; actual={tuple(e) for e in edges[inc[i]>0]}; assert wanted==actual
 for event in meta['events']:
  a,b=event['start'],event['stop']; assert a>=warmup and b<len(env['q']); assert np.all(env['q'][a:b,event['edges']]==0)
 for method,g in f.groupby('method'):
  assert np.array_equal(g.t,np.arange(steps)) and len(g)==steps
  assert np.allclose(g.load_kw,env['load']) and np.allclose(g.pv_kw,env['pv']) and np.allclose(g.grid_limit_kw,env['grid'])
  before=np.r_[p['initial_soc'],g.soc.to_numpy()[:-1]]
  assert np.allclose(g.soc_before,before) and np.allclose(g.soc_after,g.soc)
  assert np.allclose(g.soc*cap,before*cap+g.charge_kw*p['eta_charge']*dt-g.discharge_kw*dt/p['eta_discharge'])
  assert g.soc.between(p['soc_min']-1e-8,p['soc_max']+1e-8).all() and (g.charge_kw*g.discharge_kw==0).all()
  assert np.allclose(g.gap_kw,g.load_kw-g.pv_kw-g.grid_limit_kw)
  assert np.allclose(g.request_kw,np.clip(g.gap_kw,-p['pmax'],p['pmax']))
  assert np.allclose(g.loss_kw,np.maximum(0,g.gap_kw-g.discharge_kw))
  lag=c['routing']['soc_delay_periods']; estimates=np.r_[np.full(min(lag,steps),p['initial_soc']),before[:-lag]]*cap
  assert np.allclose(g.energy_est_kwh,estimates)
  selected=g.path.to_numpy(dtype=int); valid=selected>=0; selected_edges=inc[np.maximum(selected,0)].astype(bool)&valid[:,None]
  q=env['q'][warmup:]; uniform=env['uniform'][warmup:]
  delivered=np.all((uniform<q)|~selected_edges,axis=1)&valid
  delay=np.sum(env['delay'][warmup:]*env['jitter'][warmup:]*selected_edges,axis=1)
  if method=='Ideal': delivered[:]=True; delay[:]=0
  ontime=delivered&(delay<=c['deadline'])
  assert np.array_equal(g.delivered,delivered) and np.array_equal(g.ontime,ontime)
  assert np.allclose(g.latency_ms,np.where(delivered,delay,np.nan),equal_nan=True)
  assert np.all(np.sum(env['estimated_delay']*selected_edges,axis=1)[valid]<=c['deadline'])
  reason=np.where(ontime,'on_time',np.where(~valid,'no_path',np.where(~delivered,'packet_loss','timeout')))
  assert np.array_equal(g.delivery_reason,reason)
  request=g.request_kw.to_numpy(); latest=np.maximum.accumulate(np.where(ontime,np.arange(steps),-1))
  held=np.where(latest>=0,request[np.maximum(latest,0)],0)
  applied=np.where(ontime,request,held if c['fallback']=='hold' else 0)
  assert np.allclose(g.applied_kw,applied)
  gap=g.gap_kw.to_numpy(); e=before*cap
  dis=np.minimum.reduce([np.maximum(applied,0),np.maximum(gap,0),np.full(steps,p['pmax']),np.maximum(0,(e-p['soc_min']*cap)*p['eta_discharge']/dt)])
  ch=np.minimum.reduce([np.maximum(-applied,0),np.maximum(-gap,0),np.full(steps,p['pmax']),np.maximum(0,(p['soc_max']*cap-e)/(p['eta_charge']*dt))])
  assert np.allclose(g.discharge_kw,dis) and np.allclose(g.charge_kw,ch)
  row=m[m.method==method].iloc[0]
  for key,val in dict(pdr=g.delivered.mean(),ontime=g.ontime.mean(),ens_kwh=g.loss_kw.sum()*dt,satisfaction=1-g.loss_kw.sum()/g.load_kw.sum(),initial_soc=p['initial_soc'],final_soc=g.soc.iloc[-1],charge_kwh=g.charge_kw.sum()*dt,discharge_kwh=g.discharge_kw.sum()*dt,effective_commands=((g.charge_kw+g.discharge_kw)>0).sum(),loss_periods=(g.loss_kw>0).sum()).items(): assert np.isclose(row[key],val),key
 add=additional_metrics(f,c,meta['events'],warmup).set_index('method'); measured=m.set_index('method')
 for col in add: assert np.allclose(add[col],measured.loc[add.index,col],equal_nan=True),col
 return True

def audit(out,report_path=None):
 from formal import config_for,ROOT
 out=Path(out); frozen=json.loads((out/'frozen_plan.json').read_text()); cases=frozen['cases']; seeds=frozen['seeds']; status=dict(expected=len(cases)*len(seeds),completed=0,audited=0,missing=[],invalid=[])
 if len(seeds)!=len(set(seeds)) or len({c['id'] for c in cases})!=len(cases): raise ValueError('Duplicate plan identities')
 for filename,h in {**frozen['sources'],**frozen['models']}.items():
  if digest(ROOT/filename)!=h: raise ValueError('Frozen source/model hash mismatch: '+filename)
 for case in cases:
  for seed in seeds:
   d=out/case['id']/str(seed)
   if not d.exists(): status['missing'].append(str(d)); continue
   status['completed']+=1
   try:
    audit_run(d,case,config_for(frozen['config'],case),seed); status['audited']+=1
   except Exception as e: status['invalid'].append(dict(path=str(d),error=repr(e)))
  print('AUDIT',case['id'],status['audited'],flush=True)
 status['passed']=status['audited']==status['expected'] and not status['missing'] and not status['invalid']
 target=Path(report_path) if report_path is not None else out/'audit_final.json'
 target.parent.mkdir(parents=True,exist_ok=True); target.write_text(json.dumps(status,indent=2)); return status
if __name__=='__main__':
 import argparse
 from audit_portable import run
 root=Path(__file__).resolve().parent
 p=argparse.ArgumentParser(); p.add_argument('--source',type=Path,default=root/'results_final/formal'); p.add_argument('--report',type=Path,default=root/'reproduced/checks/audit.json'); a=p.parse_args()
 r=run(a.source,a.report); print(r); sys.exit(0 if r['passed'] else 1)
