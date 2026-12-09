import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import t as student
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def report(root):
    root=Path(root); out=root/'results'; figs=out/'figures'; figs.mkdir(exist_ok=True); tables=out/'tables'; tables.mkdir(exist_ok=True)
    files=list((out/'raw_results').glob('*/*/metrics.csv'))
    if not files: raise ValueError('No completed experiment results')
    df=pd.concat([pd.read_csv(p) for p in files],ignore_index=True); df.to_csv(tables/'all_runs.csv',index=False)
    values=['pdr','ontime','ens_kwh','satisfaction','delay_ms','switch_rate','routing_us','final_soc','recovery_periods']
    rows=[]
    for (case,method),group in df.groupby(['case','method']):
        for metric in values:
            x=group[metric].dropna(); n=len(x); sd=x.std(); half=student.ppf(.975,n-1)*sd/np.sqrt(n) if n>1 else np.nan
            rows.append(dict(case=case,method=method,metric=metric,n=n,mean=x.mean(),std=sd,ci95_low=x.mean()-half,ci95_high=x.mean()+half))
    pd.DataFrame(rows).to_csv(tables/'summary_ci95.csv',index=False)
    paired=[]
    for case,grp in df.groupby('case'):
        for metric in ['ontime','ens_kwh']:
            pivot=grp.pivot(index='seed',columns='method',values=metric)
            for a,b in [('C','E'),('D','E'),('C','F'),('E','G'),('F','G')]:
                delta=(pivot[b]-pivot[a]).dropna(); n=len(delta); half=student.ppf(.975,n-1)*delta.std()/np.sqrt(n)
                paired.append(dict(case=case,metric=metric,comparison=b+' minus '+a,n=n,mean=delta.mean(),ci95_low=delta.mean()-half,ci95_high=delta.mean()+half))
    pd.DataFrame(paired).to_csv(tables/'paired_differences.csv',index=False)
    def save(name): plt.tight_layout(); plt.savefig(figs/(name+'.png'),dpi=160); plt.close()
    for prefix in ['fault','energy','ablation','recovery','sensitivity_nodes','sensitivity_k','sensitivity_window','sensitivity_hidden','sensitivity_capacity','sensitivity_deadline','sensitivity_alpha','sensitivity_fallback']:
        sub=df[df.case.str.startswith(prefix+'_') | (df.case==prefix)]
        if sub.empty: continue
        for metric in ['ontime','ens_kwh']:
            plt.figure(figsize=(10,5))
            for method,grp in sub.groupby('method'):
                agg=grp.groupby('case')[metric].agg(['mean','std','count']); err=student.ppf(.975,agg['count']-1)*agg['std']/np.sqrt(agg['count'])
                plt.errorbar(agg.index,agg['mean'],yerr=err,marker='.',label=method)
            plt.xticks(rotation=25,ha='right'); plt.ylabel(metric); plt.legend(ncol=4); save(prefix+'_'+metric)
    ck=root/'checkpoints/w10_h32'
    if (ck/'history.json').exists():
        histories=json.loads((ck/'history.json').read_text()); plt.figure()
        for name,hist in histories.items():
            a=np.asarray(hist); plt.plot(a[:,0],a[:,1],label=name+' train'); plt.plot(a[:,0],a[:,2],label=name+' validation')
        plt.xlabel('Epoch'); plt.ylabel('Binary cross entropy'); plt.legend(); save('training_loss')
        data=np.load(ck/'test_predictions.npz'); plt.figure(figsize=(12,4))
        # Flattened samples contain training_edges edges per time step; display edge zero.
        config=json.loads((ck/'complete.json').read_text()); stride=config['config']['training_edges']
        for name in data.files: plt.plot(data[name][::stride][:150],label=name,alpha=.8)
        plt.legend(ncol=6); plt.xlabel('Test trajectory period'); plt.ylabel('Success probability'); save('prediction_trace')
        metrics=pd.read_csv(ck/'metrics.csv'); metrics.set_index('model')[['mae','rmse','brier']].plot.bar(); save('prediction_errors')
    first=files[0].parent; trace=pd.read_csv(first/'timeseries.csv.gz'); plt.figure(figsize=(12,4))
    for name,group in trace.groupby('method'): plt.plot(group.t/12,group.soc,label=name)
    plt.legend(ncol=8); plt.xlabel('Time (h)'); plt.ylabel('SOC'); save('soc')
    env=np.load(first/'environment.npz'); plt.figure(figsize=(12,4)); plt.plot(env['q'][:300,0],label='latent probability'); plt.plot(env['obs'][:300,0,0],alpha=.5,label='probe rate'); plt.legend(); plt.xlabel('Period'); save('link_states')
    expected=len(json.loads((out/'experiment_plan.json').read_text()))*10
    (out/'run_status.json').write_text(json.dumps(dict(completed_scenarios_seeds=len(files),expected_default=expected,complete=len(files)==expected),indent=2))
    # System and model diagrams generated from explicit implementation structure.
    from matplotlib.patches import FancyBboxPatch
    for name,labels in [('system_architecture',['Historical probes','Predict success probability','Energy urgency + candidate paths','Packet transmission','Local battery protection','ENS / SOC / delivery metrics']),('model_architecture',['10 x 6 historical features','Train-only normalization','GRU hidden state (32)','Linear + sigmoid','Next-period probability'])]:
        fig,ax=plt.subplots(figsize=(13,3)); ax.set_xlim(0,len(labels)); ax.set_ylim(0,1); ax.axis('off')
        for j,label in enumerate(labels):
            ax.add_patch(FancyBboxPatch((j+.05,.25),.85,.5,boxstyle='round,pad=0.02',facecolor='#e0efff'))
            ax.text(j+.475,.5,label.replace(' ','\n',1),ha='center',va='center',fontsize=8,wrap=True)
            if j+1<len(labels): ax.annotate('',xy=(j+1.04,.5),xytext=(j+.92,.5),arrowprops=dict(arrowstyle='->'))
        save(name)
    from .environment import topology
    import networkx as nx
    g,edges,paths,inc=topology(20,0,10); plt.figure(figsize=(7,6)); nx.draw(g,pos=nx.spring_layout(g,seed=0),with_labels=True,node_color=['#ffb366' if n in [0,10] else '#a8d6ff' for n in g]); save('network_topology')
    plt.figure(figsize=(12,4))
    for method in ['G','Ideal']:
        f=trace[trace.method==method]; plt.plot(f.t/12,f.discharge_kw-f.charge_kw,label=method)
    plt.xlabel('Time (h)'); plt.ylabel('Battery power (kW; positive discharge)'); plt.legend(); save('battery_power')
    sensitivity=df[(df.method=='G')&df.case.str.startswith('sensitivity_')].groupby('case').ens_kwh.mean()
    if len(sensitivity):
        names=['nodes','k','window','hidden','capacity','deadline','alpha','fallback']; matrix=np.full((len(names),4),np.nan); labels={}
        for i,param in enumerate(names):
            selected=sensitivity[sensitivity.index.str.startswith('sensitivity_'+param+'_')]
            for j,(case,value) in enumerate(selected.items()):
                matrix[i,j]=value; labels[i,j]=case.split('_')[-1]
        plt.figure(figsize=(9,5)); plt.imshow(matrix,aspect='auto',cmap='viridis'); plt.yticks(range(len(names)),names); plt.xticks(range(4),['Setting 1','Setting 2','Setting 3','Setting 4']); plt.colorbar(label='Mean ENS (kWh), method G')
        for (i,j),label in labels.items(): plt.text(j,i,f'{label}\n{matrix[i,j]:.1f}',ha='center',va='center',color='white',fontsize=8)
        save('sensitivity_heatmap')
