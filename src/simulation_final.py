import json,time
from pathlib import Path
import numpy as np
import pandas as pd
from .environment_final import topology,trajectory,energy,battery
from .prediction import windows,predict
from .routing_final import select,telemetry
import hashlib,os
METHODS=['A','B','C','D','E','F','G','Ideal','R_GRU','E_tuned','F_v2','G_v2','G_gap','G_noSOC']
def simulate(root,cfg,case,seed):
    dest=Path(root)/case['id']/str(seed); dest.mkdir(parents=True,exist_ok=True)
    c={**cfg,**case}; n=c['nodes']; w=c['window']; h=c['hidden']; physics=c['physics']; dt=physics['dt']; pmax=physics['pmax']; steps=round(c['days']*24/dt); c['routing']={**c['routing'],'physics':physics,'legacy_alpha':c['alpha']}; warmup=c['communication']['warmup']
    g,edges,paths,inc=topology(n,seed,c['k']); tr=trajectory(20000+seed,steps+warmup,len(edges),c.get('fault',0),c.get('duration',0),c.get('iid',False),config=c['communication'])
    # A fixed 30-step warm-up ensures identical external trajectories across window ablations.
    obs=tr['obs']; x=windows(obs,w)[warmup-w:].reshape(-1,w,6)
    modeldir=Path(c['model_dir'])
    preds={name:predict(modeldir,x,name,w,h).reshape(steps,len(edges)) for name in ['EWMA','RF','GRU']}
    d=np.empty((steps,len(edges))); ew=obs[0,:,1].copy()
    for t in range(1,len(obs)):
        if t>=warmup: d[t-warmup]=ew
        ew=.3*obs[t,:,1]+.7*ew
    load,pv,grid=energy(30000+seed,steps,c.get('scenario','normal'),config=physics)
    if c.get('scenario') in ['pv_reference','pv_stress']:
        mask=(np.arange(steps)*dt%24>=11)&(np.arange(steps)*dt%24<14)
        grid[mask]=35
        if c['scenario']=='pv_stress': pv[mask]*=.1
    np.savez_compressed(dest/'environment.npz',**{k:v for k,v in tr.items() if k!='events'},load=load,pv=pv,grid=grid,incidence=inc,edges=edges,estimated_delay=d,**{'prediction_'+k:v for k,v in preds.items()})
    (dest/'manifest.json').write_text(json.dumps(dict(config=c,seed=seed,paths=paths,events=tr['events'],warmup=warmup)))
    records=[]; metrics=[]
    for method in c.get('methods',METHODS):
        e=physics['initial_soc']*c['capacity']; held=0; prev=None; switches=0; arrivals=[]; compute=[]; hops=[]; rows=[]; history=[]; candidates=[]
        for t in range(steps):
            gap=load[t]-pv[t]-grid[t]; req=float(np.clip(gap,-pmax,pmax)); urgency=np.clip(gap/pmax,0,1)
            before=e; estimate=telemetry(history,t,c['routing']['soc_delay_periods'],physics['initial_soc']*c['capacity']); history.append(before)
            observable_held=held if c['fallback']=='hold' else 0 # ideal ACK assumption
            predictor='RF' if method=='D' else 'EWMA' if method in ['C','F','F_v2'] else 'GRU'
            start=time.perf_counter()
            path,details,scores=select(inc,d[t],preds[predictor][t],c['deadline'],method,gap,estimate,observable_held,c['capacity'],c['routing'])
            delivered=False; ontime=False; latency=np.nan
            if method=='Ideal': path=-1; delivered=ontime=True; latency=0
            if c.get('candidate_logging',False): candidates.append(dict(t=t,method=method,**scores))
            compute.append(time.perf_counter()-start)
            if path>=0:
                ids=np.flatnonzero(inc[path]); z=t+warmup
                delivered=bool(np.all(tr['uniform'][z,ids]<tr['q'][z,ids])); latency=float(np.sum(tr['delay'][z,ids]*tr['jitter'][z,ids])) if delivered else np.nan
                ontime=delivered and latency<=c['deadline']; hops.append(len(ids))
            if prev is not None: switches+=path!=prev
            prev=path
            if delivered: arrivals.append(latency)
            if ontime: held=req
            applied=req if ontime else held if c['fallback']=='hold' else 0
            e,ch,dis,loss=battery(e,applied,gap,c['capacity'],config=physics)
            rows.append(dict(soc_before=before/c['capacity'],soc_after=e/c['capacity'],energy_est_kwh=estimate,soc_age_periods=min(t,c['routing']['soc_delay_periods']),gap_kw=gap,request_type='discharge' if req>0 else 'charge' if req<0 else 'zero',selected_path=path,delivery_reason='on_time' if ontime else 'no_path' if path<0 else 'packet_loss' if not delivered else 'timeout',**details,t=t,method=method,path=path,delivered=int(delivered),ontime=int(ontime),latency_ms=latency,soc=e/c['capacity'],charge_kw=ch,discharge_kw=dis,loss_kw=loss,request_kw=req,applied_kw=applied,load_kw=load[t],pv_kw=pv[t],grid_limit_kw=grid[t],routing_us=compute[-1]*1e6))
        if candidates: (dest/f'candidates_{method}.json').write_text(json.dumps(candidates))
        frame=pd.DataFrame(rows); records.extend(rows); ens=frame.loss_kw.sum()*dt
        fault_start=tr['events'][0]['start']-warmup if tr['events'] else -1; fault_stop=tr['events'][0]['stop']-warmup if tr['events'] else -1
        during=frame[(frame.t>=fault_start)&(frame.t<fault_stop)]
        recovery=frame[(frame.t>=fault_stop)&(frame.ontime==1)] if fault_stop>=0 else frame.iloc[:0]
        metrics.append(dict(case=case['id'],seed=seed,method=method,pdr=frame.delivered.mean(),ontime=frame.ontime.mean(),delay_ms=np.mean(arrivals) if arrivals else np.nan,ens_kwh=ens,satisfaction=1-ens/(load.sum()*dt),switch_rate=switches/(steps-1),hops=np.mean(hops) if hops else np.nan,routing_us=np.mean(compute)*1e6,probe_packets=steps*len(edges)*c['communication']['probes'],initial_soc=physics['initial_soc'],final_soc=e/c['capacity'],charge_kwh=frame.charge_kw.sum()*dt,discharge_kwh=frame.discharge_kw.sum()*dt,loss_periods=int((frame.loss_kw>0).sum()),effective_commands=int(((frame.charge_kw+frame.discharge_kw)>0).sum()),fault_ontime=during.ontime.mean(),recovery_periods=int(recovery.iloc[0].t-fault_stop) if len(recovery) else np.nan))
    pd.DataFrame(records).to_csv(dest/'timeseries.csv.gz',index=False)
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False)
    from .final_support import additional_metrics
    result=additional_metrics(pd.DataFrame(records),c,tr['events'],warmup)
    base=pd.DataFrame(metrics).drop(columns=['recovery_periods'])
    base.merge(result,on='method',validate='one_to_one').to_csv(dest/'metrics.csv',index=False)
