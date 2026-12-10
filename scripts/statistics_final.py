from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import t,ttest_1samp

def report(out,destination=None):
 from scripts.submission_support import ROOT,independent
 destination=independent(destination or ROOT/'reproduced/statistics')
 out=Path(out)
 audit=json.loads((out/'audit_final.json').read_text())
 if not audit['passed']: raise ValueError('Audit must pass before publishing statistics')
 plan=json.loads((out/'frozen_plan.json').read_text()); tables=Path(destination or out)/'tables'; tables.mkdir(parents=True,exist_ok=True)
 f=pd.concat([pd.read_csv(out/c['id']/str(seed)/'metrics.csv') for c in plan['cases'] for seed in plan['seeds']],ignore_index=True); f.to_csv(tables/'all_runs.csv',index=False)
 metrics=[x for x in f.columns if x not in ['case','seed','method']]; summary=[]; paired=[]
 for (case,method),g in f.groupby(['case','method']):
  for metric in metrics:
   x=g[metric].dropna(); n=len(x); half=t.ppf(.975,n-1)*x.std()/np.sqrt(n) if n>1 else np.nan
   summary.append(dict(case=case,method=method,metric=metric,n=n,mean=x.mean(),std=x.std(),ci95_low=x.mean()-half,ci95_high=x.mean()+half))
 for case,g in f.groupby('case'):
  for metric in ['ens_kwh','ontime','final_soc','delay_ms']:
   p=g.pivot(index='seed',columns='method',values=metric)
   for a,b in [('G_v2','E_tuned'),('G_v2','R_GRU'),('G_v2','F_v2'),('G_v2','G_gap'),('G_v2','G_noSOC'),('G_v2','G'),('E','C'),('E','D')]:
    d=(p[a]-p[b]).dropna(); n=len(d); half=t.ppf(.975,n-1)*d.std()/np.sqrt(n)
    pv=float(ttest_1samp(d,0).pvalue) if d.std()>0 else 1. if np.all(d==0) else 0.
    paired.append(dict(case=case,metric=metric,comparison=a+' minus '+b,n=n,mean=d.mean(),std=d.std(),ci95_low=d.mean()-half,ci95_high=d.mean()+half,p_raw=pv))
 summary=pd.DataFrame(summary); paired=pd.DataFrame(paired); summary.to_csv(tables/'summary_ci95.csv',index=False); paired.to_csv(tables/'paired_differences.csv',index=False)
 primary=paired[(paired.case.str.startswith('energy_'))&(paired.metric=='ens_kwh')&(paired.comparison.isin(plan['primary_comparisons']))].copy()
 order=primary.p_raw.sort_values().index; adjusted=np.maximum.accumulate([(len(order)-i)*primary.loc[index,'p_raw'] for i,index in enumerate(order)])
 primary.loc[order,'p_holm']=np.minimum(adjusted,1); primary['reject_005']=primary.p_holm<.05; primary.to_csv(tables/'primary_holm.csv',index=False)
 recovery=f[f.case.str.startswith('recovery_')].groupby(['case','method']).agg(n=('seed','count'),observed=('recovery_observed','sum'),censored=('recovery_censored','sum'),restricted_observed_periods=('recovery_periods','mean')); recovery['recovery_rate']=recovery.observed/recovery.n; recovery.to_csv(tables/'recovery_censoring.csv')

if __name__=='__main__':
 import argparse,sys
 sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
 from scripts.submission_support import ROOT,OFFICIAL,independent
 p=argparse.ArgumentParser(description='从已通过审计的逐运行指标独立计算全部5张统计表')
 p.add_argument('--source',type=Path,default=OFFICIAL); p.add_argument('--out',type=Path,default=ROOT/'reproduced/statistics'); a=p.parse_args()
 report(a.source,independent(a.out)); print('STATISTICS',a.out/'tables')
