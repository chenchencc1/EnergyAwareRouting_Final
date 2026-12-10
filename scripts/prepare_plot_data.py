"""Extract all paper CSV inputs from formal records; never read values from templates."""
from pathlib import Path
import argparse,hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from scipy.stats import t
from scripts.submission_support import ROOT,OFFICIAL,PAPER,independent,sha,compare_frames

SC=['energy_'+x for x in ['normal','pv','load','grid','pv_reference','pv_stress']]

def rmst(g,tau):
 survival=1.; previous=0.; area=0.
 for tm in sorted(g.loc[(g.recovery_observed==1)&(g.recovery_periods<=tau),'recovery_periods'].unique()):
  area+=survival*(tm-previous); at_risk=(g.recovery_periods>=tm).sum(); deaths=((g.recovery_periods==tm)&(g.recovery_observed==1)).sum(); survival*=1-deaths/at_risk; previous=tm
 return area+survival*(tau-previous)

def prepare(source,out,verify_reference=False):
 source=Path(source).resolve(); out=independent(out); out.mkdir(parents=True,exist_ok=True)
 (out.parent/'data_extraction.json').unlink(missing_ok=True)
 summary=pd.read_csv(source/'tables/summary_ci95.csv'); runs=pd.read_csv(source/'tables/all_runs.csv'); pred=pd.read_csv(source/'prediction/metrics.csv'); sources={}; frames={}
 assert set(runs.seed)==set(range(200,220)) and set(pred.seed)==set(range(200,220))
 def add(name,df,*files): frames[name]=df; sources[name]=[str(p) for p in files]
 def subset(cases,metric): return summary[(summary.case.isin(cases))&(summary.metric==metric)].copy()
 def panels(spec): return pd.concat([subset(cs,m).assign(panel=i) for i,(cs,m) in enumerate(spec)],ignore_index=True)
 table=source/'tables/summary_ci95.csv'
 for key,vals in [('k',[5,10,20]),('window',[5,10,20,30]),('hidden',[16,32,64]),('capacity',[50,100,200])]: add('Supp-'+key,subset(['sensitivity_'+key+'_'+str(v) for v in vals],'ens_kwh'),table)
 for name,cs,metric in [('Supp-fallback',['sensitivity_fallback_zero','sensitivity_fallback_hold'],'ens_kwh'),('Supp-fault-ENS',['fault_'+str(v) for v in [0,.1,.2,.3,.4]],'ens_kwh'),('Supp-fault-ontime',['fault_'+str(v) for v in [0,.1,.2,.3,.4]],'ontime'),('Supp-energy',SC,'ens_kwh'),('Supp-ablation',['energy_grid'],'ens_kwh')]: add(name,subset(cs,metric),table)
 for name,cs in [('Supp-environment',['fault_0.2','iid']),('Supp-nodes',['sensitivity_nodes_'+str(v) for v in [10,20,50,100]])]:
  # Supplied exports use ENS then delivery in environment, delivery then ENS in nodes.
  metrics=['ens_kwh','ontime'] if name=='Supp-environment' else ['ontime','ens_kwh']
  add(name,panels([(cs,m) for m in metrics]),table)
 add('Fig4-11',panels([(SC,m) for m in ['ens_kwh','ontime','delay_ms','switch_rate']]).loc[lambda f:f.method.isin(['E_tuned','G_v2'])],table)
 paired=pd.read_csv(source/'tables/paired_differences.csv')
 add('Fig4-10',paired[(paired.case.isin(SC))&(paired.metric=='ens_kwh')&(paired.comparison.isin(['G_v2 minus E_tuned','G_v2 minus R_GRU']))],source/'tables/paired_differences.csv',source/'tables/primary_holm.csv')
 hist=json.loads((ROOT/'checkpoints/w10_h32/history.json').read_text())
 add('Fig4-01',pd.DataFrame([dict(model=m,epoch=e,train=tr,validation=va) for m,h in hist.items() for e,tr,va in h]),ROOT/'checkpoints/w10_h32/history.json')
 for name,metrics in [('Fig4-02',['mae','rmse','brier']),('Fig4-03',['online_us','batch_us'])]:
  rows=[]
  for metric in metrics:
   for m in ['MA','EWMA','RF','LSTM','GRU']:
    x=pred.loc[pred.model==m,metric]; half=t.ppf(.975,len(x)-1)*x.std()/np.sqrt(len(x)); rows.append(dict(model=m,metric=metric,n=len(x),mean=x.mean(),ci95_low=x.mean()-half,ci95_high=x.mean()+half))
  add(name,pd.DataFrame(rows),source/'prediction/metrics.csv')
 with np.load(source/'prediction/trace.npz') as trace: add('Fig4-04',pd.DataFrame({k:trace[k] for k in trace.files}),source/'prediction/trace.npz')
 meta=json.loads((source/'fault_0.2/200/manifest.json').read_text()); edge=meta['events'][0]['edges'][0]; warm=meta['warmup']
 with np.load(source/'fault_0.2/200/environment.npz') as env: add('Fig3-03',pd.DataFrame(dict(t=np.arange(len(env['q'])-warm),q=env['q'][warm:,edge],probe=env['obs'][warm:,edge,0])),source/'fault_0.2/200/environment.npz',source/'fault_0.2/200/manifest.json')
 trace=pd.read_csv(source/'energy_pv_stress/200/timeseries.csv.gz')
 add('Fig4-08',trace[trace.method.isin(['D','E','E_tuned','G_v2'])],source/'energy_pv_stress/200/timeseries.csv.gz')
 # Ideal is extracted directly from the formal period-level records, not replayed.
 cols=['t','method','soc','charge_kw','discharge_kw','loss_kw','load_kw','pv_kw','grid_limit_kw']
 add('ideal_replay',trace.loc[trace.method=='Ideal',cols],source/'energy_pv_stress/200/timeseries.csv.gz')
 raw=runs[runs.case.str.startswith('recovery_')]; recovery_summary=pd.read_csv(source/'tables/recovery_censoring.csv')
 tau=float(raw.recovery_periods.max()) if not raw.recovery_censored.any() else float(raw.loc[raw.recovery_censored==1,'recovery_periods'].min()); rows=[]
 for (case,m),g in raw.groupby(['case','method']):
  record=recovery_summary[(recovery_summary.case==case)&(recovery_summary.method==m)].iloc[0]; assert record.n==len(g) and record.censored==g.recovery_censored.sum()
  rng=np.random.default_rng(int(hashlib.sha256(f'{case}|{m}|20261209'.encode()).hexdigest()[:16],16))
  boots=[rmst(g.iloc[rng.integers(0,len(g),len(g))],tau) for _ in range(500)]
  lo,hi=np.quantile(boots,[.025,.975]); rows.append(dict(case=case,method=m,duration=int(case.split('_')[-1]),n=len(g),censored=int(g.recovery_censored.sum()),tau=tau,mean=rmst(g,tau),ci95_low=lo,ci95_high=hi))
 add('Supp-recovery',pd.DataFrame(rows).sort_values(['method','duration']),source/'tables/all_runs.csv',source/'tables/recovery_censoring.csv')
 checks=[]
 for name,df in frames.items():
  dest=out/f'{name}.csv'; df.to_csv(dest,index=False)
  if verify_reference: compare_frames(pd.read_csv(dest),pd.read_csv(PAPER/'data'/f'{name}.csv'))
  checks.append(dict(file=dest.name,rows=len(df),reference_equal=verify_reference,source_files=sources[name],source_hashes={p:sha(p) for p in sources[name]},csv_sha256=sha(dest)))
 (out.parent/'data_extraction.json').write_text(json.dumps(dict(passed=True,tolerance=dict(rtol=1e-10,atol=1e-10),ideal='All 2016 periods compared with original Ideal records' if verify_reference else 'Direct original Ideal records',files=checks),ensure_ascii=False,indent=2))
 print('EXTRACTED',len(frames),'CSV; reference verification:',verify_reference,flush=True)
 return checks

if __name__=='__main__':
 p=argparse.ArgumentParser(); p.add_argument('--source',type=Path,default=OFFICIAL); p.add_argument('--out',type=Path,default=ROOT/'reproduced/quick/paper_figures/data'); p.add_argument('--verify-reference',action='store_true'); a=p.parse_args(); prepare(a.source,a.out,a.verify_reference)
