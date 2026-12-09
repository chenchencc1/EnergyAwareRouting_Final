from pathlib import Path
import copy,json
import numpy as np
import pytest,yaml
from src.environment import battery as old_battery
from src.environment_final import battery,trajectory
from src.routing import select as old_select
from src.routing_final import select
from src.final_support import run_transaction,verify_files,additional_metrics
ROOT=Path(__file__).resolve().parents[1]
def config():
 c=yaml.safe_load((ROOT/'configs/final.yaml').read_text()); c['days']=1; c['nodes']=10; c['k']=5; c['model_dir']=str(ROOT/'checkpoints/w10_h32'); return c

def test_physics_default_and_changed():
 c=config()['physics']
 for e in [10,50,90]:
  for request in [-30,0,30]:
   assert battery(e,request,request,100,config=c)==old_battery(e,request,request,100)
 new,ch,dis,loss=battery(50,30,30,100,config={**c,'pmax':10,'dt':.25,'eta_discharge':.8})
 assert dis==10 and new==46.875 and loss==20

def test_fault_axis_and_censor():
 tr=trajectory(42,318,10,.2,8)
 assert tr['events'][0]['start']-30==96 and tr['events'][0]['stop']-30==104
 ids=tr['events'][0]['edges']; assert np.all(tr['q'][126:134,ids]==0)
 import pandas as pd
 f=pd.DataFrame(dict(method=['E']*4,t=range(4),ontime=[0]*4,path=[-1]*4,gap_kw=[30]*4,loss_kw=[30]*4,request_type=['discharge']*4,delivery_reason=['no_path']*4))
 r=additional_metrics(f,config(),[dict(start=30,stop=32)],30).iloc[0]
 assert r.recovery_censored==1 and r.recovery_periods==2

def test_frozen_routing_equivalence():
 c=config()['routing']; inc=np.array([[1,0,1],[0,1,0]])
 for method in config()['methods']:
  for gap in [-40,0,40]:
   assert select(inc,np.array([3,9,8]),np.array([.8,.95,.9]),200,method,gap,50,0,100,c)[0]==old_select(inc,np.array([3,9,8]),np.array([.8,.95,.9]),200,method,gap,50,0,100,c)[0]

def test_end_to_end_and_transaction(tmp_path,monkeypatch):
 import src.simulation_final as sim
 import pandas as pd
 monkeypatch.setattr(sim,'predict',lambda d,x,n,w,h:np.ones(len(x)))
 original=sim.trajectory
 def environment(*args,**kw):
  tr=original(*args,**kw); tr['q'][:]=1; tr['delay'][:]=2; return tr
 monkeypatch.setattr(sim,'trajectory',environment)
 c=config(); case={'id':'success'}; run_transaction(tmp_path,c,case,90)
 path=tmp_path/'success/90'; f=pd.read_csv(path/'metrics.csv')
 assert (f.ontime==1).all() and np.ptp(f.ens_kwh)==0
 from audit_final import audit_run
 assert audit_run(path,case,c,90)
 run_transaction(tmp_path,c,case,90) # clean resume
 with pytest.raises(ValueError): run_transaction(tmp_path,{**c,'capacity':200},case,90)
 (path/'metrics.csv').write_text('bad')
 with pytest.raises(ValueError): verify_files(path)
 def failure(*args,**kw):
  tr=environment(*args,**kw); tr['q'][:]=0; return tr
 monkeypatch.setattr(sim,'trajectory',failure)
 run_transaction(tmp_path,c,{'id':'failure'},90)
 f=pd.read_csv(tmp_path/'failure/90/metrics.csv'); f=f[f.method!='Ideal']; assert (f.pdr==0).all() and (f.final_soc==.5).all()
 monkeypatch.setattr(sim,'trajectory',environment)
 run_transaction(tmp_path,{**c,'deadline':.01},{'id':'no_path'},90)
 f=pd.read_csv(tmp_path/'no_path/90/metrics.csv'); assert (f[f.method!='Ideal'].no_path_requests==288).all()
 # Underestimated historic delay permits selection, but actual delay makes every selected packet late.
 def timeout(*args,**kw):
  tr=environment(*args,**kw); tr['delay'][:]=1000; return tr
 monkeypatch.setattr(sim,'trajectory',timeout)
 run_transaction(tmp_path,{**c,'fallback':'hold'},{'id':'timeout'},90)
 f=pd.read_csv(tmp_path/'timeout/90/metrics.csv'); f=f[f.method!='Ideal']; assert (f.ontime==0).all() and (f.final_soc==.5).all() and (f.timeout_requests>0).all()
 def interrupted(*args,**kw): raise RuntimeError('injected interruption')
 monkeypatch.setattr(sim,'simulate',interrupted)
 with pytest.raises(RuntimeError): run_transaction(tmp_path,c,{'id':'interrupt'},90)
 assert not (tmp_path/'interrupt/90').exists() and list((tmp_path/'.staging').rglob('failure.json'))
