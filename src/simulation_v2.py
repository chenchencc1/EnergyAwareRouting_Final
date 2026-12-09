import json,time
from pathlib import Path
import numpy as np
import pandas as pd
from .environment import topology,trajectory,energy,battery
from .prediction import windows,predict
from .routing import select,telemetry
import hashlib,os
METHODS=['A','B','C','D','E','F','G','Ideal','R_GRU','E_tuned','F_v2','G_v2','G_gap','G_noSOC']
def run(root,cfg,case,seed):
    dest=Path(root)/case['id']/str(seed); dest.mkdir(parents=True,exist_ok=True)
    fingerprint=hashlib.sha256(json.dumps(dict(cfg=cfg,case=case,seed=seed,code={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py')},models={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(cfg['model_dir']).glob('*') if p.is_file()}),sort_keys=True).encode()).hexdigest()
    if (dest/'complete.json').exists():
        saved=json.loads((dest/'complete.json').read_text())
        if saved['fingerprint']!=fingerprint: raise ValueError('Cache fingerprint mismatch')
        for name,digest in saved['files'].items():
            if not (dest/name).is_file() or hashlib.sha256((dest/name).read_bytes()).hexdigest()!=digest: raise ValueError('Cache file missing or corrupt')
        return
    c={**cfg,**case}; n=c['nodes']; w=c['window']; h=c['hidden']; steps=c['days']*288
    g,edges,paths,inc=topology(n,seed,c['k']); tr=trajectory(20000+seed,steps+30,len(edges),c.get('fault',0),c.get('duration',0),c.get('iid',False))
    # A fixed 30-step warm-up ensures identical external trajectories across window ablations.
    obs=tr['obs']; x=windows(obs,w)[30-w:].reshape(-1,w,6)
    modeldir=Path(cfg['model_dir'])
    preds={name:predict(modeldir,x,name,w,h).reshape(steps,len(edges)) for name in ['EWMA','RF','GRU']}
    d=np.empty((steps,len(edges))); ew=obs[0,:,1].copy()
    for t in range(1,len(obs)):
        if t>=30: d[t-30]=ew
        ew=.3*obs[t,:,1]+.7*ew
    load,pv,grid=energy(30000+seed,steps,c.get('scenario','normal'))
    if c.get('scenario') in ['pv_reference','pv_stress']:
        mask=(np.arange(steps)/12%24>=11)&(np.arange(steps)/12%24<14)
        grid[mask]=35
        if c['scenario']=='pv_stress': pv[mask]*=.1
    np.savez_compressed(dest/'environment.npz',**{k:v for k,v in tr.items() if k!='events'},load=load,pv=pv,grid=grid,incidence=inc,edges=edges)
    (dest/'manifest.json').write_text(json.dumps(dict(config=c,seed=seed,paths=paths,events=tr['events'],warmup=30)))
    records=[]; metrics=[]
    for method in c.get('methods',METHODS):
        e=.5*c['capacity']; held=0; prev=None; switches=0; arrivals=[]; compute=[]; hops=[]; rows=[]; history=[]; candidates=[]
        for t in range(steps):
            gap=load[t]-pv[t]-grid[t]; req=float(np.clip(gap,-30,30)); urgency=np.clip(gap/30,0,1)
            before=e; estimate=telemetry(history,t,c['routing']['soc_delay_periods'],.5*c['capacity']); history.append(before)
            observable_held=held if c['fallback']=='hold' else 0 # ideal ACK assumption
            predictor='RF' if method=='D' else 'EWMA' if method in ['C','F','F_v2'] else 'GRU'
            start=time.perf_counter()
            path,details,scores=select(inc,d[t],preds[predictor][t],c['deadline'],method,gap,estimate,observable_held,c['capacity'],c['routing'])
            delivered=False; ontime=False; latency=np.nan
            if method=='Ideal': path=-1; delivered=ontime=True; latency=0
            if c.get('candidate_logging',False): candidates.append(dict(t=t,method=method,**scores))
            compute.append(time.perf_counter()-start)
            if path>=0:
                ids=np.flatnonzero(inc[path]); z=t+30
                delivered=bool(np.all(tr['uniform'][z,ids]<tr['q'][z,ids])); latency=float(np.sum(tr['delay'][z,ids]*tr['jitter'][z,ids])) if delivered else np.nan
                ontime=delivered and latency<=c['deadline']; hops.append(len(ids))
            if prev is not None: switches+=path!=prev
            prev=path
            if delivered: arrivals.append(latency)
            if ontime: held=req
            applied=req if ontime else held if c['fallback']=='hold' else 0
            e,ch,dis,loss=battery(e,applied,gap,c['capacity'])
            rows.append(dict(soc_before=before/c['capacity'],soc_after=e/c['capacity'],energy_est_kwh=estimate,soc_age_periods=min(t,c['routing']['soc_delay_periods']),gap_kw=gap,request_type='discharge' if req>0 else 'charge' if req<0 else 'zero',selected_path=path,delivery_reason='on_time' if ontime else 'no_path' if path<0 else 'packet_loss' if not delivered else 'timeout',**details,t=t,method=method,path=path,delivered=int(delivered),ontime=int(ontime),latency_ms=latency,soc=e/c['capacity'],charge_kw=ch,discharge_kw=dis,loss_kw=loss,request_kw=req,applied_kw=applied,load_kw=load[t],pv_kw=pv[t],grid_limit_kw=grid[t],routing_us=compute[-1]*1e6))
        if candidates: (dest/f'candidates_{method}.json').write_text(json.dumps(candidates))
        frame=pd.DataFrame(rows); records.extend(rows); ens=frame.loss_kw.sum()/12
        fault_start=tr['events'][0]['start']-30 if tr['events'] else -1; fault_stop=tr['events'][0]['stop']-30 if tr['events'] else -1
        during=frame[(frame.t>=fault_start)&(frame.t<fault_stop)]
        recovery=frame[(frame.t>=fault_stop)&(frame.ontime==1)] if fault_stop>=0 else frame.iloc[:0]
        metrics.append(dict(case=case['id'],seed=seed,method=method,pdr=frame.delivered.mean(),ontime=frame.ontime.mean(),delay_ms=np.mean(arrivals) if arrivals else np.nan,ens_kwh=ens,satisfaction=1-ens/(load.sum()/12),switch_rate=switches/(steps-1),hops=np.mean(hops) if hops else np.nan,routing_us=np.mean(compute)*1e6,probe_packets=steps*len(edges)*20,initial_soc=.5,final_soc=e/c['capacity'],charge_kwh=frame.charge_kw.sum()/12,discharge_kwh=frame.discharge_kw.sum()/12,loss_periods=int((frame.loss_kw>0).sum()),effective_commands=int(((frame.charge_kw+frame.discharge_kw)>0).sum()),fault_ontime=during.ontime.mean(),recovery_periods=int(recovery.iloc[0].t-fault_stop) if len(recovery) else np.nan))
    pd.DataFrame(records).to_csv(dest/'timeseries.csv.gz',index=False)
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False)
    files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in dest.iterdir() if p.is_file() and p.name not in ['complete.json','complete.tmp']}
    (dest/'complete.tmp').write_text(json.dumps(dict(fingerprint=fingerprint,files=files)))
    os.replace(dest/'complete.tmp',dest/'complete.json')

def cases():
    out=[]
    def add(id,**kw): out.append(dict(id=id,**kw))
    for f in [0,.1,.2,.3,.4]: add(f'fault_{f}',fault=f)
    for s in ['pv','load','grid']: add('energy_'+s,scenario=s,fault=.2)
    add('ablation',fault=.2,scenario='grid')
    for d in [1,2,4,8]: add(f'recovery_{d}',duration=d,fault=.3)
    for name,vals in dict(nodes=[10,20,50,100],k=[5,10,20],window=[5,10,20,30],hidden=[16,32,64],capacity=[50,100,200],deadline=[50,100,200,500],alpha=[.2,.4,.6,.8],fallback=['zero','hold']).items():
        for val in vals: add(f'sensitivity_{name}_{val}',**{name:val},fault=.2)
    add('iid',iid=True,fault=.2)
    return out
