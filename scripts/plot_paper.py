"""Read-only paper plotting; no simulation, training or statistics table writes."""
from pathlib import Path
import argparse, hashlib, json, os, sys, tempfile, warnings
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('MPLCONFIGDIR',str(Path(tempfile.gettempdir())/'energy-paper-mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ft2font import FT2Font
from matplotlib.text import Text
from matplotlib.patches import FancyBboxPatch
import numpy as np
import pandas as pd
from scipy.stats import t

METHODS=['A','B','C','D','E','F','G','Ideal','R_GRU','E_tuned','F_v2','G_v2','G_gap','G_noSOC']
MAIN=['C','D','E','R_GRU','E_tuned','G_v2']
LABELS=dict(A='最少跳数',B='最小时延',C='EWMA固定权重',D='RF固定权重',E='GRU固定权重',F='EWMA原能源感知',G='GRU原能源感知',Ideal='理想通信',R_GRU='GRU可靠性优先',E_tuned='GRU调优固定权重',F_v2='EWMA能源感知V2',G_v2='GRU能源感知V2',G_gap='缺口驱动权重',G_noSOC='无SOC反馈')
COLORS=['#0072B2','#E69F00','#009E73','#CC79A7','#56B4E9','#8C564B','#9467BD','#7F7F7F','#332288','#117733','#AA4499','#D55E00','#44AA99','#999933']
STYLE={m:dict(color=COLORS[i],marker=['o','s','^','D','v','P','X'][i%7],linestyle=['-','--','-.',':'][i//4]) for i,m in enumerate(METHODS)}
SCENES={'normal':'常规运行','pv':'光伏骤降','load':'负荷增加','grid':'电网限额收紧','pv_reference':'光伏参考','pv_stress':'光伏压力'}
Y={'ens_kwh':'ENS（kWh）','ontime':'按时交付率','pdr':'交付率','delay_ms':'成功包平均时延（ms）','switch_rate':'路径切换率'}

def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
 return h.hexdigest()

def protected(root):
 paths=list((root/'results_final/formal').rglob('*'))+list((root/'checkpoints').rglob('*'))+list((root/'configs').rglob('*'))+list((root/'src').glob('*.py'))
 return {str(p.relative_to(root)):sha(p) for p in sorted(paths) if p.is_file() and '__pycache__' not in str(p)}

def font_setup(path):
 path=Path(path).expanduser(); selected=path
 if path.suffix.lower()=='.ttc':
  from fontTools.ttLib import TTCollection
  collection=TTCollection(path)
  candidates=[f for f in collection.fonts if f['name'].getDebugName(1)=='Songti SC' and f['name'].getDebugName(2)=='Regular']
  if not candidates: raise ValueError('TTC中未找到Songti SC Regular；请提供简体中文常规字体')
  selected=Path(tempfile.gettempdir())/('energy-songti-sc-'+sha(path)[:12]+'.ttf'); candidates[0].save(selected)
 font_manager.fontManager.addfont(str(selected)); face=FT2Font(str(selected))
 if face.family_name not in ['Songti SC','SimSun']: raise ValueError('字体必须为获准的Songti SC或SimSun')
 plt.rcParams.update({'font.family':[face.family_name],'font.size':9,'axes.labelsize':10.5,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':9,'text.color':'#000000','axes.labelcolor':'#000000','xtick.color':'#000000','ytick.color':'#000000','axes.edgecolor':'#000000','figure.facecolor':'white','axes.facecolor':'white','savefig.facecolor':'white','pdf.fonttype':42,'ps.fonttype':42,'axes.unicode_minus':False,'lines.linewidth':1.6,'savefig.dpi':600})
 return dict(path=str(path),sha256=sha(path),family=face.family_name,style=face.style_name),set(face.get_charmap()),selected

class Paper:
 def __init__(self,source,dest,font):
  self.source=source; self.dest=dest; dest.mkdir(parents=True,exist_ok=True)
  self.font,self.glyphs,self.fontpath=font_setup(font); self.registry=[]; self.qa=[]
  self.runs=pd.read_csv(source/'tables/all_runs.csv'); self.summary=pd.read_csv(source/'tables/summary_ci95.csv'); self.pairs=pd.read_csv(source/'tables/paired_differences.csv')
  self.pred=pd.read_csv(source/'prediction/metrics.csv')
  if set(self.runs.seed)!=set(range(200,220)) or set(self.pred.seed)!=set(range(200,220)): raise ValueError('正式种子必须恰为200—219')
  if set(self.runs.method)!=set(METHODS): raise ValueError('必须保留14方法')
  if not json.loads((source/'audit_final.json').read_text())['passed']: raise ValueError('正式数据审计未通过')
 def fig(self,r=1,c=1,height=None):
  return plt.subplots(r,c,figsize=(6.5,height or (2.7*r+.7)),squeeze=False,layout='constrained')
 def legend(self,fig,methods):
  from matplotlib.lines import Line2D
  handles=[Line2D([],[],**STYLE[m],label=LABELS[m],markersize=4) for m in methods]
  # Reserve a separate layout cell below the plotting axes.
  if len(methods)>8:
   width,height=fig.get_size_inches(); fig.set_size_inches(width,height+1)
   bottom=1.45/(height+1)
  elif len(methods)>6:
   width,height=fig.get_size_inches(); fig.set_size_inches(width,height+.5)
   bottom=1.1/(height+.5)
  else: bottom=.14
  fig.get_layout_engine().set(rect=(0,bottom,1,1-bottom))
  fig.legend(handles=handles,loc='lower center',ncol=3,frameon=False,fontsize=9)
 def save(self,id,title,fig,data,sources,selection,stat,function):
  # Force one exact font file on every Text object; no silent fallback.
  for text in fig.findobj(Text):
   text.set_fontproperties(font_manager.FontProperties(fname=str(self.fontpath),size=text.get_fontsize())); text.set_color('#000000')
   missing={ch for ch in text.get_text() if not ch.isspace() and ord(ch) not in self.glyphs}
   if missing: raise ValueError(f'{id}缺失字形: {missing}')
  with warnings.catch_warnings(record=True) as messages:
   warnings.simplefilter('always'); fig.canvas.draw()
   for ext in ['png','pdf']: fig.savefig(self.dest/f'{id}.{ext}',dpi=600,bbox_inches='tight',pad_inches=.08)
  problems=[str(w.message) for w in messages if 'Glyph' in str(w.message) or 'layout' in str(w.message)]
  if problems: raise ValueError(f'{id}: {problems}')
  renderer=fig.canvas.get_renderer(); outside=[]; unused=set()
  for ax in fig.axes:
   for axis,limits in [(ax.xaxis,ax.get_xlim()),(ax.yaxis,ax.get_ylim())]:
    for tick in axis.get_major_ticks()+axis.get_minor_ticks():
     if not min(limits)<=tick.get_loc()<=max(limits): unused.update([tick.label1,tick.label2])
  for text in fig.findobj(Text):
   if text in unused or not text.get_visible() or not text.get_text(): continue
   box=text.get_window_extent(renderer)
   if box.x0 < -1 or box.y0 < -1 or box.x1>fig.bbox.width+1 or box.y1>fig.bbox.height+1: outside.append(text.get_text())
  # tight bounding box includes the outer text extents as well as axes.
  data.to_csv(self.dest/f'{id}.csv',index=False)
  self.registry.append(dict(figure=id,title_zh=title,paper_position=('第三章' if id.startswith('Fig3') else '第四章') if not id.startswith('Supp') else '补充材料',source_files=json.dumps([str(x.relative_to(ROOT)) for x in sources],ensure_ascii=False),source_hashes=json.dumps({str(x.relative_to(ROOT)):sha(x) for x in sources}),selection=selection,statistics=stat,plot_function=function,files_sha256=json.dumps({f'{id}.{e}':sha(self.dest/f'{id}.{e}') for e in ['png','pdf','csv']})))
  self.qa.append(dict(figure=id,glyphs='passed',clipping='tight bounding box with padding',outer_labels_included=outside,warnings=problems)); plt.close(fig); print(id,flush=True)
 def comparison(self,id,title,cases,metric,methods=MAIN,numeric=None):
  f,axs=self.fig(); ax=axs[0,0]; chunks=[]
  for method in methods:
   g=self.summary[(self.summary.case.isin(cases))&(self.summary.method==method)&(self.summary.metric==metric)].set_index('case').loc[cases].reset_index(); chunks.append(g)
   if not (g.n==20).all(): raise ValueError('统计图必须使用20种子')
   x=np.array(numeric if numeric is not None else range(len(cases)))
   # Categorical comparisons use offsets to prevent overlapping confidence intervals.
   if numeric is None: x=x+(methods.index(method)-(len(methods)-1)/2)*.75/len(methods)
   style=STYLE[method].copy()
   if numeric is None: style['linestyle']='none'
   ax.errorbar(x,g['mean'],yerr=[g['mean']-g.ci95_low,g.ci95_high-g['mean']],capsize=2,markersize=4,**style)
  ax.set_ylabel(Y[metric]); ax.set_xlabel('通信故障比例' if cases[0].startswith('fault_') else '能源场景' if cases[0].startswith('energy_') else '参数取值' if numeric is not None else '失联策略')
  if numeric is None: ax.set_xticks(range(len(cases)),[case_label(c) for c in cases],rotation=20,ha='right')
  else: ax.set_xticks(numeric)
  ax.grid(axis='y',alpha=.2); self.legend(f,methods)
  self.save(id,title,f,pd.concat(chunks),[self.source/'tables/summary_ci95.csv',self.source/'tables/all_runs.csv'],'种子200—219；条件='+','.join(cases)+'；方法='+','.join(methods),'20种子均值及双侧95% t置信区间','comparison')
 def multi(self,id,title,panels,methods=MAIN):
  rows=2 if len(panels)==4 else 1; cols=2; f,axs=self.fig(rows,cols,height=5.8 if rows==2 else 3.8); chunks=[]
  for i,(cases,metric,xlabel) in enumerate(panels):
   ax=axs.flat[i]; categorical=any(c.startswith('energy_') or c.endswith(('zero','hold','iid')) or c=='iid' for c in cases)
   xs=list(range(len(cases))) if categorical else [float(c.split('_')[-1]) for c in cases]
   for m in methods:
    g=self.summary[(self.summary.case.isin(cases))&(self.summary.method==m)&(self.summary.metric==metric)].set_index('case').loc[cases].reset_index(); chunks.append(g.assign(panel=i))
    xx=np.array(xs,dtype=float)
    st=STYLE[m].copy()
    if categorical: xx+=(methods.index(m)-(len(methods)-1)/2)*.75/len(methods); st['linestyle']='none'
    ax.errorbar(xx,g['mean'],yerr=[g['mean']-g.ci95_low,g.ci95_high-g['mean']],capsize=2,markersize=3,**st)
   ax.set_xticks(xs,[case_label(c) for c in cases] if categorical else [str(v).removesuffix('.0') for v in xs],rotation=30 if categorical else 0); ax.set_xlabel(xlabel); ax.set_ylabel(Y[metric]); ax.text(.02,.97,f'（{"abcd"[i]}）',transform=ax.transAxes,va='top',fontsize=10.5)
  self.legend(f,methods); self.save(id,title,f,pd.concat(chunks),[self.source/'tables/summary_ci95.csv'],'种子200—219；'+str(panels)+'；方法='+','.join(methods),'均值及95% t置信区间','multi')

def case_label(c):
 if c.startswith('energy_'): return SCENES[c[7:]]
 return {'sensitivity_fallback_zero':'失联停止','sensitivity_fallback_hold':'保持上一有效指令','fault_0.2':'马尔可夫','iid':'IID'}.get(c,c)

def diagram(p,id,title,labels,edges,positions,sources):
 f,axs=p.fig(height=3.5); ax=axs[0,0]; ax.axis('off'); ax.set_xlim(0,1); ax.set_ylim(0,1)
 texts=[]
 for i,label in enumerate(labels):
  x,y=positions[i]; texts.append(ax.text(x,y,label,ha='center',va='center',fontsize=10,zorder=3,bbox=dict(boxstyle='round,pad=.5',facecolor='#E6F2F8',edgecolor='#0072B2')))
 for a,b in edges:
  x,y=positions[a]; xx,yy=positions[b]; ax.annotate('',xy=(xx,yy),xytext=(x,y),zorder=2,arrowprops=dict(arrowstyle='->',color='#D55E00',patchA=texts[a].get_bbox_patch(),patchB=texts[b].get_bbox_patch(),shrinkA=4,shrinkB=4,connectionstyle='arc3,rad=.05'))
 p.save(id,title,f,pd.DataFrame({'node':range(len(labels)),'label':labels,'x':[x for x,y in positions],'y':[y for x,y in positions],'outgoing':[str([b for a,b in edges if a==i]) for i in range(len(labels))]}),sources,'结构示意；维度来自现有模型与冻结配置','结构图，无实验统计','diagram')

def generate(p):
 src=p.source
 diagram(p,'Fig3-01','通信—能源联合仿真系统架构图',['通信网络层\n链路状态与独立探测','GRU预测与路由决策层\n可靠性预测、能源价值与路径选择','微电网能源运行层\n负荷、光伏、电网与电池','能源反馈闭环\n滞后SOC、供电缺口与有效指令'],[(0,1),(1,2),(2,3),(3,1)],[(.25,.78),(.75,.78),(.75,.25),(.25,.25)],[ROOT/'configs/final.yaml',ROOT/'src/simulation_final.py'])
 from src.environment import topology
 import networkx as nx
 graph,edges,paths,inc=topology(20,200,10); f,axs=p.fig(height=4.4); ax=axs[0,0]; pos=nx.spring_layout(graph,seed=200)
 nx.draw_networkx_edges(graph,pos,ax=ax,edge_color='#B5C7D3',width=1)
 nx.draw_networkx_nodes(graph,pos,ax=ax,node_color=['#D55E00' if n==0 else '#009E73' if n==10 else '#D9ECF5' for n in graph],node_size=260)
 nx.draw_networkx_labels(graph,pos,ax=ax,font_family=p.font['family'],font_size=9,font_color='#000000')
 for i,path in enumerate(paths[:2]): nx.draw_networkx_edges(graph,pos,edgelist=list(zip(path,path[1:])),ax=ax,edge_color=['#D55E00','#0072B2'][i],width=2,style=['solid','dashed'][i])
 ax.axis('off'); ax.text(.02,.01,'源节点：0；目的节点：10；展示前2条候选路径\n20节点，拓扑种子200',transform=ax.transAxes,fontsize=9)
 p.save('Fig3-02','20节点通信网络拓扑图',f,pd.DataFrame([dict(u=u,v=v,representative_paths=str([i for i,path in enumerate(paths[:2]) if (u,v) in [tuple(sorted(e)) for e in zip(path,path[1:])]])) for u,v in edges]),[ROOT/'src/environment.py'],'20节点；种子200；K=10，前2条候选路径','原始topology函数生成','topology')
 env=np.load(src/'fault_0.2/200/environment.npz'); meta=json.loads((src/'fault_0.2/200/manifest.json').read_text()); warm=meta['warmup']; event=meta['events'][0]; edge=event['edges'][0]; tt=np.arange(len(env['q'])-warm)
 f,axs=p.fig(); ax=axs[0,0]; ax.plot(tt,env['q'][warm:,edge],color='#0072B2',label='潜在成功概率'); ax.plot(tt,env['obs'][warm:,edge,0],color='#D55E00',alpha=.65,label='探测成功比例'); ax.axvspan(event['start']-warm,event['stop']-warm,color='#E69F00',alpha=.15,label='故障注入区间'); ax.set(xlabel='正式调度周期（故障比例0.2，种子200）',ylabel='链路成功概率／比例'); ax.legend(loc='upper center',bbox_to_anchor=(.5,-.22),ncol=3); f.get_layout_engine().set(rect=(0,.13,1,.87))
 p.save('Fig3-03','动态链路质量变化图',f,pd.DataFrame(dict(t=tt,q=env['q'][warm:,edge],probe=env['obs'][warm:,edge,0])),[src/'fault_0.2/200/environment.npz',src/'fault_0.2/200/manifest.json'],f'故障比例0.2；种子200；受故障影响链路索引{edge}；完整七日','单种子原始轨迹','link_trace')
 diagram(p,'Fig3-04','GRU预测模型结构图',['历史10×6维输入','训练集标准化','GRU隐藏维度32','全连接层','Sigmoid概率输出'],[(0,1),(1,2),(2,3),(3,4)],[(.14,.75),(.5,.75),(.86,.75),(.68,.25),(.27,.25)],[ROOT/'src/prediction.py',ROOT/'configs/final.yaml'])
 diagram(p,'Fig3-05','能源感知自适应路由机制图',['滞后SOC与供电缺口','指令成功／失败反事实','放电价值与充电价值\n放电价值＋λ×充电价值；λ = 0','能源紧迫度与动态权重','时延、可靠性与路径选择'],[(0,1),(1,2),(2,3),(3,4),(0,4)],[(.15,.77),(.5,.77),(.84,.77),(.72,.25),(.23,.25)],[ROOT/'src/routing_final.py',ROOT/'configs/final.yaml'])
 hist=json.loads((ROOT/'checkpoints/w10_h32/history.json').read_text()); f,axs=p.fig(); ax=axs[0,0]; data=[]
 for name,color in [('GRU','#D55E00'),('LSTM','#0072B2')]:
  h=np.asarray(hist[name]); ax.plot(h[:,0],h[:,1],color=color,label=name+'训练'); ax.plot(h[:,0],h[:,2],color=color,ls='--',label=name+'验证'); data.extend(dict(model=name,epoch=e,train=tr,validation=va) for e,tr,va in h)
 ax.set(xlabel='训练轮次',ylabel='二元交叉熵损失'); ax.legend(); p.save('Fig4-01','GRU与LSTM训练及验证损失',f,pd.DataFrame(data),[ROOT/'checkpoints/w10_h32/history.json'],'原已训练模型完整训练历史','既有损失，无重新训练','training')
 for id,metrics,title,log in [('Fig4-02',['mae','rmse','brier'],'五种预测模型的预测精度',False),('Fig4-03',['online_us','batch_us'],'五种预测模型的推理耗时',True)]:
  f,axs=p.fig(height=3.7); ax=axs[0,0]; models=['MA','EWMA','RF','LSTM','GRU']; rows=[]
  for j,metric in enumerate(metrics):
   vals=[]; errs=[]
   for model in models:
    x=p.pred.loc[p.pred.model==model,metric]; half=t.ppf(.975,len(x)-1)*x.std()/np.sqrt(len(x)); vals.append(x.mean()); errs.append(half); rows.append(dict(model=model,metric=metric,n=len(x),mean=x.mean(),ci95_low=x.mean()-half,ci95_high=x.mean()+half))
   ax.bar(np.arange(5)+(j-(len(metrics)-1)/2)*.23,vals,.23,yerr=errs,capsize=2,color=['#009E73','#E69F00','#CC79A7','#0072B2','#D55E00'],hatch=['','//','xx'][j],edgecolor='#000000',linewidth=.4,label={'online_us':'在线单样本','batch_us':'批量摊销','mae':'MAE','rmse':'RMSE','brier':'Brier Score'}[metric])
  from matplotlib.patches import Patch
  metric_labels={'online_us':'在线单样本','batch_us':'批量摊销','mae':'MAE','rmse':'RMSE','brier':'Brier Score'}
  legend_handles=[Patch(facecolor='white',edgecolor='#000000',hatch=['','//','xx'][j],label=metric_labels[m]) for j,m in enumerate(metrics)]
  ax.set_xticks(range(5),models); ax.set_ylabel('每链路样本耗时（μs）' if log else '预测误差／Brier Score'); ax.legend(handles=legend_handles,loc='upper center',bbox_to_anchor=(.5,-.16),ncol=3); f.get_layout_engine().set(rect=(0,.14,1,.86))
  if log:
   from matplotlib.ticker import FuncFormatter
   ax.set_yscale('log'); ax.yaxis.set_major_formatter(FuncFormatter(lambda value,position:f'{value:g}'))
  p.save(id,title,f,pd.DataFrame(rows),[src/'prediction/metrics.csv'],'20条独立轨迹；原始种子200—219，轨迹种子40200—40219','均值及95% t区间；计时为既有机器测量','prediction_bars')
 tr=np.load(src/'prediction/trace.npz'); f,axs=p.fig(height=3.8); ax=axs[0,0]
 for j,name in enumerate(['MA','EWMA','RF','LSTM','GRU','truth']): ax.plot(tr[name],color=['#009E73','#E69F00','#CC79A7','#0072B2','#D55E00','#332288'][j],ls=['-','--','-.',':','-','--'][j],label='独立目标探测比例' if name=='truth' else name,linewidth=1.5,alpha=.8)
 ax.set(xlabel='时序索引（轨迹40200，链路0，起始周期10）',ylabel='预测概率／探测比例'); ax.legend(loc='upper center',bbox_to_anchor=(.5,-.2),ncol=3); f.get_layout_engine().set(rect=(0,.18,1,.82))
 p.save('Fig4-04','预测时序与独立目标探测比例',f,pd.DataFrame({k:tr[k] for k in tr.files}),[src/'prediction/trace.npz',src/'prediction/definition.json'],'单种子200；独立轨迹40200；固定链路0；前150时刻','单种子原始时序','prediction_trace')
 faults=['fault_'+str(x) for x in [0,.1,.2,.3,.4]]
 for id,metric in [('Fig4-05','ontime'),('Fig4-06','ens_kwh')]: p.comparison(id,'通信故障比例与'+Y[metric],faults,metric,numeric=[0,.1,.2,.3,.4])
 energy=['energy_'+s for s in SCENES]; p.comparison('Fig4-07','能源扰动场景ENS',energy,'ens_kwh')
 trace=pd.read_csv(src/'energy_pv_stress/200/timeseries.csv.gz'); methods=['D','E','E_tuned','G_v2']; f,axs=p.fig(3,1,height=7.2)
 for m in methods:
  g=trace[trace.method==m]; st=STYLE[m].copy(); st.pop('marker')
  for ax,y in zip(axs.flat,[g.discharge_kw-g.charge_kw,g.soc,g.loss_kw.cumsum()/12]): ax.plot(g.t/12,y,**st)
 for i,(ax,label) in enumerate(zip(axs.flat,['电池功率（kW；正为放电）','SOC','累计ENS（kWh）'])): ax.set_ylabel(label); ax.text(.01,.96,f'（{"abc"[i]}）',transform=ax.transAxes,va='top',fontsize=10.5)
 axs[-1,0].set_xlabel('时间（h）；光伏压力场景，种子200'); p.legend(f,methods)
 p.save('Fig4-08','光伏压力场景能源运行时序',f,trace[trace.method.isin(methods)],[src/'energy_pv_stress/200/timeseries.csv.gz'],'光伏压力场景；种子200；完整七日；非20种子均值','原始功率、SOC；累计ENS为loss_kw累加乘1/12小时','energy_trace')
 p.comparison('Fig4-09','能源感知消融实验',['energy_grid'],'ens_kwh',methods=['C','D','E','F_v2','G_gap','G_noSOC','G_v2','E_tuned'])
 f,axs=p.fig(1,2,height=4); chunks=[]
 for i,ref in enumerate(['E_tuned','R_GRU']):
  g=p.pairs[(p.pairs.case.isin(energy))&(p.pairs.metric=='ens_kwh')&(p.pairs.comparison=='G_v2 minus '+ref)].set_index('case').loc[energy].reset_index(); chunks.append(g); ax=axs[0,i]; ax.errorbar(range(6),g['mean'],yerr=[g['mean']-g.ci95_low,g.ci95_high-g['mean']],fmt='o',color='#D55E00',capsize=3); ax.axhline(0,color='#000000',ls='--',lw=1); ax.set_xticks(range(6),[case_label(c) for c in energy],rotation=45,ha='right'); ax.set_ylabel('配对ENS差（kWh）'); ax.text(.02,.98,f'（{"ab"[i]}）V2减{"调优固定权重" if ref=="E_tuned" else "可靠性优先"}',transform=ax.transAxes,va='top',fontsize=10.5)
 p.save('Fig4-10','ENS配对差异及95%置信区间',f,pd.concat(chunks),[src/'tables/paired_differences.csv',src/'tables/primary_holm.csv'],'6能源场景；G_v2减E_tuned或R_GRU；种子按编号配对','20配对差均值及95% t区间；负值为ENS降低；12主检验Holm结果见原表','paired')
 p.multi('Fig4-11','能源与通信性能权衡',[(energy,m,'能源场景') for m in ['ens_kwh','ontime','delay_ms','switch_rate']],methods=['E_tuned','G_v2'])
 recovery(p)
 nodes=['sensitivity_nodes_'+str(x) for x in [10,20,50,100]]
 p.multi('Fig4-13','节点规模与交付性能及ENS',[(nodes,'pdr','节点数'),(nodes,'ens_kwh','节点数')])
 p.multi('Fig4-14','参数ENS敏感性',[( ['sensitivity_'+k+'_'+str(v) for v in vals],'ens_kwh',label) for k,vals,label in [('k',[5,10,20],'候选路径数量'),('window',[5,10,20,30],'历史窗口长度'),('hidden',[16,32,64],'隐藏维度'),('capacity',[50,100,200],'储能容量（kWh）')]])
 p.comparison('Fig4-15','失联策略ENS对比',['sensitivity_fallback_zero','sensitivity_fallback_hold'],'ens_kwh')
 p.multi('Fig4-16','马尔可夫与IID环境性能对比',[(['fault_0.2','iid'],'ens_kwh','链路环境'),(['fault_0.2','iid'],'pdr','链路环境')])
 # Full-method supplements mirror every routing group without removing unfavorable results.
 for id,cases,metric,num in [('Supp-fault-ontime',faults,'ontime',[0,.1,.2,.3,.4]),('Supp-fault-ENS',faults,'ens_kwh',[0,.1,.2,.3,.4]),('Supp-energy',energy,'ens_kwh',None),('Supp-ablation',['energy_grid'],'ens_kwh',None),('Supp-fallback',['sensitivity_fallback_zero','sensitivity_fallback_hold'],'ens_kwh',None)]: p.comparison(id,'14种方法完整对照',cases,metric,METHODS,num)
 p.multi('Supp-nodes','14方法节点规模对照',[(nodes,'pdr','节点数'),(nodes,'ens_kwh','节点数')],METHODS)
 p.multi('Supp-environment','14方法链路环境对照',[(['fault_0.2','iid'],'ens_kwh','链路环境'),(['fault_0.2','iid'],'pdr','链路环境')],METHODS)
 for key,vals,label in [('k',[5,10,20],'候选路径数量'),('window',[5,10,20,30],'历史窗口'),('hidden',[16,32,64],'隐藏维度'),('capacity',[50,100,200],'储能容量（kWh）')]: p.comparison('Supp-'+key,'14方法完整敏感性',['sensitivity_'+key+'_'+str(v) for v in vals],'ens_kwh',METHODS,vals)
 recovery(p,True)

def rmst(g,tau):
 survival=1.; previous=0.; area=0.
 for tm in sorted(g.loc[(g.recovery_observed==1)&(g.recovery_periods<=tau),'recovery_periods'].unique()):
  area+=survival*(tm-previous); at_risk=(g.recovery_periods>=tm).sum(); deaths=((g.recovery_periods==tm)&(g.recovery_observed==1)).sum(); survival*=1-deaths/at_risk; previous=tm
 return area+survival*(tau-previous)

def recovery(p,supp=False):
 raw=p.runs[p.runs.case.str.startswith('recovery_')]; methods=METHODS if supp else MAIN; tau=float(raw.recovery_periods.max()) if not raw.recovery_censored.any() else float(raw.loc[raw.recovery_censored==1,'recovery_periods'].min())
 # Same restriction horizon for every duration and method; censoring retained.
 summary=pd.read_csv(p.source/'tables/recovery_censoring.csv'); rows=[]; rng=np.random.default_rng(20261209)
 for (case,m),g in raw.groupby(['case','method']):
  if m not in methods: continue
  record=summary[(summary.case==case)&(summary.method==m)].iloc[0]
  assert record.n==len(g) and record.censored==g.recovery_censored.sum()
  rng=np.random.default_rng(int(hashlib.sha256(f'{case}|{m}|20261209'.encode()).hexdigest()[:16],16))
  boots=[rmst(g.iloc[rng.integers(0,len(g),len(g))],tau) for _ in range(500)]
  lo,hi=np.quantile(boots,[.025,.975]); rows.append(dict(case=case,method=m,duration=int(case.split('_')[-1]),n=len(g),censored=int(g.recovery_censored.sum()),tau=tau,mean=rmst(g,tau),ci95_low=lo,ci95_high=hi))
 df=pd.DataFrame(rows).sort_values(['method','duration']); f,axs=p.fig(height=4); ax=axs[0,0]
 for m in methods:
  g=df[df.method==m]; ax.errorbar(g.duration,g['mean'],yerr=[g['mean']-g.ci95_low,g.ci95_high-g['mean']],capsize=2,markersize=4,**STYLE[m])
 ax.set_xticks([1,2,4,8]); ax.set(xlabel='故障持续周期',ylabel=f'限制平均恢复等待周期（τ={tau:g}）'); p.legend(f,methods)
 p.save('Supp-recovery' if supp else 'Fig4-12','故障恢复等待周期',f,df,[p.source/'tables/recovery_censoring.csv',p.source/'tables/all_runs.csv'],'种子200—219；保留删失；统一限制随访周期τ；方法='+','.join(methods),'Kaplan–Meier生存曲线积分RMST；500次种子级自助法百分位95%区间；不把删失时间当恢复时间','recovery_rmst')

def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--source',type=Path,default=ROOT/'results_final/formal'); ap.add_argument('--out',type=Path,default=ROOT/'results_final/paper_figures'); ap.add_argument('--font',default=os.environ.get('PAPER_FONT','/System/Library/Fonts/Supplemental/Songti.ttc')); a=ap.parse_args()
 before=protected(ROOT); p=Paper(a.source.resolve(),a.out.resolve(),a.font)
 try: generate(p)
 finally:
  after=protected(ROOT)
  if before!=after: raise RuntimeError('受保护数据、源码、模型或配置发生变化')
 pd.DataFrame(p.registry).to_csv(p.dest/'figure_manifest.csv',index=False)
 (p.dest/'input_hashes.json').write_text(json.dumps(before,indent=2))
 (p.dest/'acceptance.json').write_text(json.dumps(dict(passed=True,formal_figures=sum(r['figure'].startswith('Fig') for r in p.registry),supplements=sum(r['figure'].startswith('Supp') for r in p.registry),font=p.font,protected_hashes_unchanged=True,qa=p.qa),ensure_ascii=False,indent=2))
 (p.dest/'README.md').write_text('''# 论文图片运行与复现指南\n\n运行：`python scripts/plot_paper.py`。可通过`--font`或`PAPER_FONT`指定本机合法字体路径。用户确认采用Apple Songti SC简体常规字形；字体文件不随项目分发。缺失字体或字形会报错，禁止静默回退。\n\nFig3-01至Fig3-05、Fig4-01至Fig4-16为21张正式图片；Supp为完整14方法补充图。每图有600 DPI PNG、嵌入字体PDF及绘图数据CSV。版心宽度16.51 cm。表中置信区间为20种子双侧95% t区间；恢复图采用保留删失的限制平均恢复等待周期及固定随机种子的自助法区间。单种子图在清单中明确标明，训练损失使用原模型历史。\n\nfigure_manifest.csv记录原始文件、选择条件、统计方式、绘图函数、来源及输出哈希；acceptance.json为字体、裁切和输入哈希核对记录。所有统计结果只读，绘图数据CSV为派生副本。配对区间不作多重校正，主检验结论使用原primary_holm.csv，不因图形区间改变显著性结论。12项主比较均未显著，不能据此宣称全面最优。\n''')
 print('COMPLETE',len(p.registry),p.font)
if __name__=='__main__': main()
