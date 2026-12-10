#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""仅绘制实验结果，从随包提供的正式实验绘图数据读取，不重新训练或随机仿真。"""
from pathlib import Path
import argparse, os, tempfile, warnings
os.environ.setdefault('MPLCONFIGDIR',str(Path(tempfile.gettempdir())/'energy-paper-mpl'))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.ticker import FuncFormatter
from matplotlib.lines import Line2D
from matplotlib.text import Text
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'results_final/paper_figures/data'; OUT=ROOT/'reproduced/quick/paper_figures/figures'; W=16.1/2.54
FONT=None
METHODS=['A','B','C','D','E','E_tuned','R_GRU','G_v2','Ideal','F','G','F_v2','G_gap','G_noSOC']; MAIN=METHODS[:9]; PRED=['MA','EWMA','RF','LSTM','GRU']
COLORS=['#667085','#C49115','#0072B2','#009E73','#56B4E9','#A34C91','#795548','#D55E00','#202020','#B48768','#7055A5','#287F86','#B16D9D','#879B38']
STYLE={m:dict(color=COLORS[i],marker=['o','s','^','D','v','P','X','o','*','<','>','h','d','p'][i],ls=['--','-.','-','--',':','-.','--','-',':','-.',':','--','-.',':'][i],lw=1.5 if m!='G_v2' else 1.9,ms=3.7 if m!='G_v2' else 4.6) for i,m in enumerate(METHODS)}
PC=dict(zip(PRED,['#667085','#0072B2','#009E73','#7055A5','#D55E00']))
SC=['energy_normal','energy_pv','energy_load','energy_grid','energy_pv_reference','energy_pv_stress']; SCL=['常规','光伏骤降','负荷突增','电网限供','光伏参考','光伏压力']
FAULT=['fault_'+str(x) for x in [0,.1,.2,.3,.4]]; NODES=['sensitivity_nodes_'+str(x) for x in [10,20,50,100]]; ENV=['fault_0.2','iid']; FALL=['sensitivity_fallback_zero','sensitivity_fallback_hold']
YL={'ens_kwh':'缺供电量ENS（kWh）','ontime':'按时交付率（%）','delay_ms':'成功包平均时延（ms）','switch_rate':'路径切换率（%）'}
def setup(font=None):
 global FONT
 cs=[font,os.environ.get('PAPER_FONT'),'/System/Library/Fonts/Supplemental/Songti.ttc','C:/Windows/Fonts/simsun.ttc','/usr/share/fonts/truetype/arphic-gbsn00lp/gbsn00lp.ttf']
 selected=next((Path(x).expanduser() for x in cs if x and Path(x).expanduser().is_file()),None)
 if selected is None or (font and not Path(font).expanduser().is_file()):raise FileNotFoundError('请使用--font指定本机宋体')
 if selected.suffix.lower()=='.ttc':
  from fontTools.ttLib import TTCollection
  coll=TTCollection(str(selected)); fs=[f for f in coll.fonts if f['name'].getDebugName(1) in ('Songti SC','SimSun','Noto Serif CJK SC') and f['name'].getDebugName(2) in ('Regular','常规')]
  if not fs:raise ValueError('字体集合中未找到简体常规宋体')
  selected=Path(tempfile.gettempdir())/'paper_songti_local.ttf';fs[0].save(str(selected))
 fm.fontManager.addfont(str(selected));FONT=fm.FontProperties(fname=str(selected));family=FONT.get_name();print('字体:',family,flush=True)
 if not any(k.lower() in family.lower() for k in ['song','sung','simsun','serif cjk']):raise ValueError('非宋体类字体')
 plt.rcParams.update({'font.family':family,'font.size':9,'axes.labelsize':10.5,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':8.5,'text.color':'black','axes.labelcolor':'black','xtick.color':'black','ytick.color':'black','axes.edgecolor':'black','axes.unicode_minus':False,'pdf.fonttype':42,'ps.fonttype':42,'figure.facecolor':'white','axes.facecolor':'white','savefig.facecolor':'white'})
 return family

def read(id):return pd.read_csv(DATA/(id+'.csv'))
def fig(r=1,c=1,h=3.5):return plt.subplots(r,c,figsize=(W,h),squeeze=False,layout='constrained')
def save(f,id):
 OUT.mkdir(exist_ok=True,parents=True)
 for t in f.findobj(Text):t.set_fontproperties(fm.FontProperties(fname=FONT.get_file(),size=t.get_fontsize()));t.set_color('black')
 with warnings.catch_warnings(record=True) as ws:
  warnings.simplefilter('always');f.canvas.draw();f.savefig(OUT/(id+'.png'),dpi=600);f.savefig(OUT/(id+'.pdf'))
 bad=[str(x.message) for x in ws if 'Glyph' in str(x.message) or 'layout' in str(x.message)]
 if bad:raise RuntimeError(f'{id}: {bad[:4]}')
 plt.close(f);print(id,flush=True)
def axes(ax,x='',y='',letter=None):
 ax.set(xlabel=x,ylabel=y);ax.grid(axis='y',color='#DDE2E8',lw=.45);ax.set_axisbelow(True);ax.spines[['top','right']].set_visible(False)
 if letter:ax.set_title(letter,loc='left',fontsize=10.5,pad=5)
def legend(f,methods):
 f.legend(handles=[Line2D([],[],**STYLE[m],label=m) for m in methods],loc='lower center',bbox_to_anchor=(.5,.01),ncol=5,frameon=False,columnspacing=1.1,handlelength=2.2)
 b=(.75 if len(methods)>10 else .5)/f.get_figheight();f.get_layout_engine().set(rect=(0,b,1,1-b))
def err(g,s=1):
 v=g['mean'].to_numpy()*s;return v,[np.maximum(v-g.ci95_low.to_numpy()*s,0),np.maximum(g.ci95_high.to_numpy()*s-v,0)]
def series(ax,df,cases,methods,metric,x=None,labels=None,cat=False):
 x=np.array(x if x is not None else range(len(cases)),dtype=float);s=100 if metric in ['ontime','switch_rate'] else 1
 for j,m in enumerate(methods):
  g=df[(df.method==m)&(df.metric==metric)].set_index('case').loc[cases];assert len(g)==len(cases) and (g.n==20).all();v,e=err(g,s);st=STYLE[m].copy();xp=x.copy()
  if cat:xp+=(j-(len(methods)-1)/2)*.78/len(methods);st['ls']='none'
  ax.errorbar(xp,v,yerr=e,capsize=2,elinewidth=.85,alpha=.93,**st)
 ax.set_xticks(x,labels if labels is not None else [f'{v:g}' for v in x]);
 if metric=='ontime':ax.set_ylim(0,105)
def comparison(id,src,cases,metric,methods,x=None,labels=None,xlabel='',cat=False):
 f,a=fig(h=3.85);ax=a[0,0];series(ax,read(src),cases,methods,metric,x,labels,cat);axes(ax,xlabel,YL[metric]);legend(f,methods);save(f,id)
def multi(id,panels,methods,ncol=2,h=5.5):
 f,a=fig((len(panels)+ncol-1)//ncol,ncol,h)
 for i,(src,cs,m,x,lab,xlab,cat) in enumerate(panels):
  ax=a.flat[i];series(ax,read(src),cs,methods,m,x,lab,cat);axes(ax,xlab,YL[m],f'({chr(97+i)})')
  if cs==SC:ax.tick_params(axis='x',labelrotation=35)
 legend(f,methods);save(f,id)
def link_trace():
 g=read('Fig3-03');f,a=fig(2,1,4.8)
 for i,(lo,hi) in enumerate([(0,2015),(642,732)]):
  ax=a[i,0];q=g[g.t.between(lo,hi)];ax.axvspan(672,1008,color='#F6D9C9',alpha=.6,label='强制故障期');ax.plot(q.t,q.q,color='#0072B2',lw=1.25,label='潜在成功概率');ax.plot(q.t,q.probe,color='#D55E00',lw=.9,alpha=.85,ls='--',label='探测成功比例');ax.set(xlim=(lo,hi),ylim=(-.04,1.05));axes(ax,'正式调度周期','概率／比例',['(a) 七日轨迹','(b) 故障开始附近'][i])
 a[0,0].legend(loc='upper center',bbox_to_anchor=(.5,1.23),ncol=3,frameon=False);save(f,'Fig3-03')
def prediction():
 g=read('Fig4-01');f,a=fig(h=3.45);ax=a[0,0]
 for m in ['GRU','LSTM']:
  d=g[g.model==m].sort_values('epoch');ax.plot(d.epoch,d.train,color=PC[m],lw=1.6,label=m+'训练');ax.plot(d.epoch,d.validation,color=PC[m],ls='--',lw=1.6,label=m+'验证')
 axes(ax,'训练轮次','二元交叉熵损失');ax.legend(ncol=2,frameon=False);save(f,'Fig4-01')
 for id,metrics,labels,log in [('Fig4-02',['mae','rmse','brier'],['MAE','RMSE','Brier Score'],False),('Fig4-03',['online_us','batch_us'],['在线单样本','批量摊销'],True)]:
  df=read(id);f,a=fig(h=3.6);ax=a[0,0];w=.76/len(metrics)
  for j,(m,label) in enumerate(zip(metrics,labels)):
   g=df[df.metric==m].set_index('model').loc[PRED];v,e=err(g);ax.bar(np.arange(5)+(j-(len(metrics)-1)/2)*w,v,w,label=label,yerr=e,capsize=2,color=['#0072B2','#D55E00','#009E73'][j],edgecolor='black',linewidth=.35,hatch=['','//','..'][j],error_kw={'elinewidth':.8})
  ax.set_xticks(range(5),PRED);axes(ax,'预测模型','每链路样本耗时（μs）' if log else '预测误差')
  if log:ax.set_yscale('log');ax.yaxis.set_major_formatter(FuncFormatter(lambda v,p:f'{v:g}'))
  ax.legend(frameon=False,ncol=len(metrics),loc='upper center',bbox_to_anchor=(.5,1.12));save(f,id)
 g=read('Fig4-04');f,a=fig(h=3.9);ax=a[0,0];ax.plot(g.index,g.truth,color='#222222',ls=':',lw=1.4,label='独立目标探测比例')
 for i,m in enumerate(PRED):ax.plot(g.index,g[m],color=PC[m],ls=[':','--','-.','--','-'][i],lw=1.15 if m!='GRU' else 1.8,label=m,alpha=.9)
 axes(ax,'预测时序索引','预测概率／探测比例');ax.set_ylim(-.04,1.05);ax.legend(ncol=3,frameon=False,loc='upper center',bbox_to_anchor=(.5,-.20));save(f,'Fig4-04')
def energy_trace():
 g=read('Fig4-08');ref=read('ideal_replay')
 g=pd.concat([g,ref],ignore_index=True);methods=['D','E','E_tuned','G_v2','Ideal'];f,a=fig(3,1,6.7)
 for m in methods:
  q=g[g.method==m].sort_values('t');assert len(q)==2016;st=STYLE[m].copy();st.pop('marker');st.pop('ms');st['lw']=1.0 if m!='G_v2' else 1.5
  for ax,v in zip(a.flat,[q.discharge_kw-q.charge_kw,q.soc,q.loss_kw.cumsum()/12]):ax.plot(q.t/12,v,**st,alpha=.85)
 for i,(ax,label) in enumerate(zip(a.flat,['储能功率（kW）','SOC','累计ENS（kWh）'])):axes(ax,'时间（h）' if i==2 else '',label,f'({chr(97+i)})');ax.set_xlim(0,168);ax.set_xticks(np.arange(0,169,24))
 a[1,0].set_ylim(.05,.95);legend(f,methods);save(f,'Fig4-08')
def ablation(id,methods):
 g=read('Supp-ablation').set_index('method').loc[methods];f,a=fig(h=3.7);ax=a[0,0];v,e=err(g);ax.bar(range(len(g)),v,color=[STYLE[m]['color'] for m in methods],edgecolor='black',linewidth=.45,yerr=e,capsize=2,error_kw={'elinewidth':.9});ax.set_xticks(range(len(g)),methods,rotation=35,ha='right');axes(ax,'路由方法','缺供电量ENS（kWh）');save(f,id)
def paired():
 g=read('Fig4-10');f,a=fig(1,2,3.8)
 for i,ref in enumerate(['E_tuned','R_GRU']):
  ax=a[0,i];q=g[g.comparison=='G_v2 minus '+ref].set_index('case').loc[SC];v,e=err(q);ax.errorbar(v,np.arange(6),xerr=e,fmt='o',color='#D55E00',capsize=3,ms=4);ax.axvline(0,color='#222222',ls='--',lw=.8);ax.set_yticks(range(6),SCL if i==0 else ['']*6);ax.invert_yaxis();axes(ax,'配对ENS差（kWh）','',f'({chr(97+i)}) G_v2 - {ref}')
 save(f,'Fig4-10')
def recovery(id,methods):
 g=read('Supp-recovery');f,a=fig(h=3.9);ax=a[0,0]
 for m in methods:
  d=g[g.method==m].sort_values('duration');v,e=err(d);ax.errorbar(d.duration,v,yerr=e,capsize=2,elinewidth=.8,**STYLE[m])
 ax.set_xticks([1,2,4,8]);axes(ax,'故障持续时间（周期）','恢复等待时间（周期）');legend(f,methods);save(f,id)
def fallback(id,methods):
 g=read('Supp-fallback');f,a=fig(h=3.7);ax=a[0,0];w=.36
 for i,c in enumerate(FALL):
  q=g[g.case==c].set_index('method').loc[methods];v,e=err(q);ax.bar(np.arange(len(methods))+(i-.5)*w,v,w,yerr=e,capsize=2,color=['#0072B2','#E69F00'][i],edgecolor='black',linewidth=.4,hatch=['','//'][i],label=['停止充放电','保持上一指令'][i],error_kw={'elinewidth':.8})
 ax.set_xticks(range(len(methods)),methods,rotation=35,ha='right');axes(ax,'路由方法','缺供电量ENS（kWh）');ax.legend(frameon=False,ncol=2);save(f,id)
def generate():
 link_trace();prediction()
 for id,src,m in [('Fig4-05','Supp-fault-ontime','ontime'),('Fig4-06','Supp-fault-ENS','ens_kwh'),('Supp-fault-ontime','Supp-fault-ontime','ontime'),('Supp-fault-ENS','Supp-fault-ENS','ens_kwh')]:comparison(id,src,FAULT,m,MAIN if id.startswith('Fig') else METHODS,[0,10,20,30,40],['0','10','20','30','40'],'额外通信故障比例（%）')
 for id,methods in [('Fig4-07',MAIN),('Supp-energy',METHODS)]:comparison(id,'Supp-energy',SC,'ens_kwh',methods,labels=SCL,xlabel='能源扰动场景',cat=True)
 energy_trace();ablation('Fig4-09',['C','D','E','F_v2','G_gap','G_noSOC','G_v2','E_tuned']);ablation('Supp-ablation',METHODS);paired()
 multi('Fig4-11',[('Fig4-11',SC,m,None,SCL,'能源场景',True) for m in ['ens_kwh','ontime','delay_ms','switch_rate']],['E_tuned','G_v2'],h=6.4)
 recovery('Fig4-12',MAIN);recovery('Supp-recovery',METHODS)
 for id,methods in [('Fig4-13',MAIN),('Supp-nodes',METHODS)]:multi(id,[('Supp-nodes',NODES,m,[10,20,50,100],['10','20','50','100'],'节点数量',False) for m in ['ontime','ens_kwh']],methods,ncol=1,h=6.3)
 params=[('k',[5,10,20],'候选路径数量'),('window',[5,10,20,30],'历史窗口（周期）'),('hidden',[16,32,64],'隐藏维度'),('capacity',[50,100,200],'储能容量（kWh）')]
 ps=[('Supp-'+k,['sensitivity_'+k+'_'+str(v) for v in vs],'ens_kwh',vs,[str(v) for v in vs],label,False) for k,vs,label in params]
 multi('Fig4-14',ps,['C','D','E','E_tuned','R_GRU','G_v2'],h=5.6)
 for k,p in zip(params,ps):comparison('Supp-'+k[0],p[0],p[1],p[2],METHODS,p[3],p[4],p[5])
 fallback('Fig4-15',MAIN);fallback('Supp-fallback',METHODS)
 for id,methods in [('Fig4-16',MAIN),('Supp-environment',METHODS)]:multi(id,[('Supp-environment',ENV,m,None,['马尔可夫','IID'],'链路环境',True) for m in ['ens_kwh','ontime']],methods,ncol=1,h=6)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--font');p.add_argument('--out',type=Path,default=OUT);p.add_argument('--data',type=Path,default=DATA);a=p.parse_args();DATA=a.data.resolve();OUT=a.out.resolve();
 if OUT.is_relative_to((ROOT/'results_final').resolve()):raise ValueError('重绘必须写入独立输出目录，不能覆盖正式交付')
 setup(a.font);generate()
