from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import t,ttest_1samp
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def report(out):
 out=Path(out)
 audit=json.loads((out/'audit_final.json').read_text())
 if not audit['passed']: raise ValueError('Audit must pass before publishing statistics')
 plan=json.loads((out/'frozen_plan.json').read_text()); tables=out/'tables'; figs=out/'figures'; tables.mkdir(exist_ok=True); figs.mkdir(exist_ok=True)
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
 registry=[]
 def save(name,source,function):
  plt.tight_layout(); plt.savefig(figs/(name+'.png'),dpi=180); plt.savefig(figs/(name+'.pdf')); plt.close(); registry.append(dict(figure=name,source=source,function=function,config_hash=__import__('hashlib').sha256((out/'frozen_plan.json').read_bytes()).hexdigest(),sample_size=len(plan['seeds'])))
 for prefix in ['fault_','energy_','recovery_','sensitivity_nodes_','sensitivity_k_','sensitivity_window_','sensitivity_hidden_','sensitivity_capacity_','sensitivity_deadline_','sensitivity_alpha_','sensitivity_dynamic_','sensitivity_lambda_','sensitivity_soc_delay_','sensitivity_fallback_']:
  for metric in ['ens_kwh','ontime']:
   subset=summary[summary.case.str.startswith(prefix)&(summary.metric==metric)]
   plt.figure(figsize=(13,6))
   for method,g in subset.groupby('method'):
    plt.errorbar(g.case,g['mean'],yerr=g.ci95_high-g['mean'],marker='.',label=method,alpha=.8)
   plt.xticks(rotation=30,ha='right'); plt.ylabel('ENS (kWh)' if metric=='ens_kwh' else 'On-time delivery fraction'); plt.title('Seven days, n=20 seeds, mean and 95% t CI'); plt.legend(ncol=7,fontsize=8); save(prefix+metric,'tables/summary_ci95.csv','group_comparison')
 g=summary[(summary.case=='energy_grid')&(summary.metric=='ens_kwh')]; plt.figure(figsize=(12,5)); plt.bar(g.method,g['mean'],yerr=g.ci95_high-g['mean']); plt.xticks(rotation=45); plt.ylabel('ENS (kWh), n=20, 95% CI'); save('ablation','tables/summary_ci95.csv','energy_grid_alias')
 for reference in ['E_tuned','R_GRU','G']:
  g=paired[(paired.case.str.startswith('energy_'))&(paired.metric=='ens_kwh')&(paired.comparison=='G_v2 minus '+reference)]; plt.figure(figsize=(10,5)); plt.errorbar(g.case,g['mean'],yerr=g.ci95_high-g['mean'],fmt='o'); plt.axhline(0,color='gray'); plt.xticks(rotation=25); plt.ylabel('Paired ENS difference (kWh), n=20, 95% CI'); save('paired_'+reference,'tables/paired_differences.csv','paired_plot')
 trace=pd.read_csv(out/'energy_pv_stress/200/timeseries.csv.gz'); fig,axes=plt.subplots(3,1,figsize=(12,8))
 for method in ['E_tuned','G','G_v2','R_GRU','Ideal']:
  g=trace[trace.method==method]; axes[0].plot(g.t/12,g.discharge_kw-g.charge_kw,label=method); axes[1].plot(g.t/12,g.soc); axes[2].plot(g.t/12,np.cumsum(g.loss_kw)/12)
 axes[0].legend(ncol=5)
 for ax,label in zip(axes,['Battery power (kW)','SOC','Cumulative ENS (kWh)']): ax.set_ylabel(label)
 axes[-1].set_xlabel('Hours'); save('energy_coupling','energy_pv_stress/200/timeseries.csv.gz','physical_trace')
 recovery=f[f.case.str.startswith('recovery_')].groupby(['case','method']).agg(n=('seed','count'),observed=('recovery_observed','sum'),censored=('recovery_censored','sum'),restricted_observed_periods=('recovery_periods','mean')); recovery['recovery_rate']=recovery.observed/recovery.n; recovery.to_csv(tables/'recovery_censoring.csv')
 recovery.recovery_rate.unstack().plot.bar(figsize=(12,5)); plt.ylabel('Recovery observed fraction, censored retained'); plt.legend(ncol=7,fontsize=8); save('recovery_censoring','tables/recovery_censoring.csv','recovery_fraction')
 if (out/'prediction/metrics.csv').exists():
  q=pd.read_csv(out/'prediction/metrics.csv'); q.groupby('model')[['mae','rmse','brier']].mean().plot.bar(); save('prediction_accuracy','prediction/metrics.csv','prediction_errors')
  q.groupby('model')[['online_us','batch_us']].mean().plot.bar(logy=True); plt.ylabel('Microseconds per link sample'); save('prediction_timing','prediction/metrics.csv','prediction_timing')
  tr=np.load(out/'prediction/trace.npz'); plt.figure(figsize=(12,4))
  for name in tr.files: plt.plot(tr[name],label=name,alpha=.7)
  plt.legend(ncol=6); plt.xlabel('Period'); plt.ylabel('Probability / independent probe fraction'); save('prediction_trace','prediction/trace.npz','prediction_trace')
 root=Path(__file__).resolve().parents[1]; hist=json.loads((root/'checkpoints/w10_h32/history.json').read_text()); plt.figure()
 for name,a in hist.items():
  a=np.asarray(a); plt.plot(a[:,0],a[:,1],label=name+' train'); plt.plot(a[:,0],a[:,2],label=name+' validation')
 plt.legend(); plt.ylabel('BCE'); plt.xlabel('Epoch (existing trained model)'); save('training_history','checkpoints/w10_h32/history.json','existing_training_history')
 from .environment import topology
 import networkx as nx
 graph,*_=topology(20,200,10); plt.figure(); nx.draw(graph,pos=nx.spring_layout(graph,seed=200),with_labels=True); save('topology','frozen_plan.json','topology')
 env=np.load(out/'fault_0.2/200/environment.npz'); plt.figure(figsize=(12,4)); plt.plot(env['q'][30:330,0],label='latent probability'); plt.plot(env['obs'][30:330,0,0],alpha=.5,label='observed probe fraction'); plt.legend(); plt.xlabel('Formal period'); save('link_states','fault_0.2/200/environment.npz','link_trace')
 for name,labels in [('system',['Past probes','GRU prediction','Routing + energy value','Packet outcome','Local battery','ENS / SOC']),('model',['Past 10 x 6 features','Train-only normalization','GRU 32','Linear + sigmoid']),('value_causality',['Past SOC telemetry','Success/failure counterfactual','Vd + lambda Vc','Urgency and alpha','Route decision'])]:
  fig,ax=plt.subplots(figsize=(13,3)); ax.axis('off')
  for i,label in enumerate(labels):
   x=(i+.5)/len(labels); ax.text(x,.5,label,ha='center',va='center',fontsize=9,bbox=dict(boxstyle='round',facecolor='#ddecfa'),transform=ax.transAxes)
   if i<len(labels)-1: ax.annotate('',xy=((i+1.3)/len(labels),.5),xytext=((i+.75)/len(labels),.5),xycoords='axes fraction',arrowprops=dict(arrowstyle='->'))
  save(name,'configs/final.yaml','architecture')
 pd.DataFrame(registry).to_csv(out/'figure_manifest.csv',index=False)
