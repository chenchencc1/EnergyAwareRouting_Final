"""Frozen final evaluation. Never trains models or selects parameters."""
from pathlib import Path
import argparse,copy,json,subprocess,platform,sys
from concurrent.futures import ProcessPoolExecutor,as_completed
import yaml
from src.final_support import run_transaction,digest
from src.simulation_v2 import METHODS
ROOT=Path(__file__).resolve().parent

def cases():
 out=[]
 def add(id,**kw): out.append(dict(id=id,**kw))
 for f in [0,.1,.2,.3,.4]: add('fault_'+str(f),fault=f)
 for s in ['normal','pv','load','grid','pv_reference','pv_stress']: add('energy_'+s,scenario=s,fault=.2)
 # Ablation is an explicitly declared alias of energy_grid; never count twice.
 for duration in [1,2,4,8]: add('recovery_'+str(duration),duration=duration,fault=.3)
 for field,values in dict(nodes=[10,20,50,100],k=[5,10,20],window=[5,10,20,30],hidden=[16,32,64],capacity=[50,100,200],deadline=[50,100,200,500],alpha=[.2,.4,.6,.8],fallback=['zero','hold']).items():
  for val in values: add(f'sensitivity_{field}_{val}',fault=.2,**{field:val})
 for lo,hi in [(.1,.6),(.2,.8),(.4,.8)]: add(f'sensitivity_dynamic_{lo}_{hi}',fault=.2,routing_override=dict(alpha_min=lo,alpha_max=hi))
 for val in [0,.5,1]: add(f'sensitivity_lambda_{val}',fault=.2,routing_override=dict(charge_value_lambda=val))
 for val in [1,3,6]: add(f'sensitivity_soc_delay_{val}',fault=.2,routing_override=dict(soc_delay_periods=val))
 add('iid',fault=.2,iid=True)
 return out

def config_for(base,case):
 c=copy.deepcopy(base); c.update({k:v for k,v in case.items() if k not in ['id','routing_override']})
 c['routing'].update(case.get('routing_override',{})); c['model_dir']=str(ROOT/'checkpoints'/f"w{c['window']}_h{c['hidden']}")
 return c

def validate(c):
 from src.routing_final import validate as vr
 vr(c['routing']); p=c['physics']; import numpy as np
 if not 0<=p['soc_min']<p['soc_max']<=1 or not p['soc_min']<=p['initial_soc']<=p['soc_max']: raise ValueError('SOC bounds')
 if not 0<p['eta_charge']<=1 or not 0<p['eta_discharge']<=1: raise ValueError('Efficiency')
 if min(p['pmax'],p['dt'],c['capacity'],c['deadline'])<=0: raise ValueError('Positive parameters required')
 if not np.isclose(round(24/p['dt'])*p['dt'],24): raise ValueError('Period must divide day')
 m=np.array(c['communication']['transition'])
 if m.shape!=(3,3) or (m<0).any() or not np.allclose(m.sum(1),1): raise ValueError('Invalid Markov transition')
 if c['communication']['probes']<=0 or c['communication']['warmup']<c['window']: raise ValueError('Observation settings')
 if c['fallback'] not in ['zero','hold'] or set(c['methods'])!=set(METHODS): raise ValueError('Methods/fallback')

def task(args):
 out,c,case,seed=args; validate(c); run_transaction(out,c,case,seed); return case['id'],seed

def freeze(out,base,plan,seeds):
 out=Path(out); out.mkdir(parents=True,exist_ok=True)
 freeze=dict(config=base,cases=plan,seeds=seeds,methods=METHODS,days=base['days'],aliases={'ablation':'energy_grid'},primary_comparisons=['G_v2 minus E_tuned','G_v2 minus R_GRU'],primary_family='two ENS comparisons in each of six energy scenarios; Holm over all 12',sources={str(p.relative_to(ROOT)):digest(p) for p in sorted((ROOT/'src').glob('*.py'))},models={str(p.relative_to(ROOT)):digest(p) for p in sorted((ROOT/'checkpoints').rglob('*')) if p.is_file()})
 p=out/'frozen_plan.json'
 if p.exists() and json.loads(p.read_text())!=freeze: raise ValueError('Frozen plan/source/model changed')
 if not p.exists():
  commit=None
  if (ROOT/'.git').exists():
   try: commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
   except (OSError,subprocess.CalledProcessError): pass
  p.write_text(json.dumps(freeze,indent=2)); (out/'runtime.json').write_text(json.dumps(dict(python=sys.version,platform=platform.platform(),cpu=platform.processor(),commit=commit),indent=2))
 return freeze

if __name__=='__main__':
 p=argparse.ArgumentParser(); p.add_argument('--mode',choices=['run','audit','stats','prepare','plot','check','reproduce','prediction'],required=True); p.add_argument('--config',default='configs/final.yaml'); p.add_argument('--out',default='reproduced/full/formal'); p.add_argument('--paper-out',default='reproduced/quick/paper_figures'); p.add_argument('--workers',type=int,default=3); p.add_argument('--font'); a=p.parse_args()
 from scripts.submission_support import independent
 out=(ROOT/a.out).resolve(); paper=(ROOT/a.paper_out).resolve(); base=yaml.safe_load((ROOT/a.config).read_text())
 if a.mode=='run':
  independent(out); plan=cases(); freeze(out,base,plan,list(range(200,220)))
  jobs=[(str(out),config_for(base,c),c,s) for c in plan for s in range(200,220)]
  with ProcessPoolExecutor(max_workers=a.workers) as pool:
   for i,f in enumerate(as_completed([pool.submit(task,x) for x in jobs])): print(i+1,len(jobs),f.result(),flush=True)
 elif a.mode=='audit':
  from audit_portable import run
  target=ROOT/'reproduced/checks/audit.json' if out.is_relative_to(ROOT/'results_final') else out/'audit_final.json'
  result=run(out,target); print(result); sys.exit(0 if result['passed'] else 1)
 elif a.mode=='stats':
  from scripts.statistics_final import report
  report(out,independent(out))
 elif a.mode=='prepare':
  from scripts.prepare_plot_data import prepare
  prepare(out,paper/'data')
 elif a.mode=='plot':
  from scripts.reproduce_project import render
  render(out,paper,a.font,verify_reference=out==ROOT/'results_final/formal')
 elif a.mode=='check':
  from scripts.check_paper import check
  check(paper,ROOT/'reproduced/checks/paper.json')
 elif a.mode=='prediction':
  independent(out)
  from scripts.prediction_final import run
  run(out)
 elif a.mode=='reproduce':
  from scripts.reproduce_final import run
  run(out)
