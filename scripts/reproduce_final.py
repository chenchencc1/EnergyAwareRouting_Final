from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import numpy as np
import pandas as pd
from src.final_support import run_transaction

def run(out,destination=None):
 from formal import config_for
 out=Path(out); plan=json.loads((out/'frozen_plan.json').read_text()); case=next(c for c in plan['cases'] if c['id']=='energy_grid'); seed=200
 fresh=Path(destination) if destination is not None else Path(__file__).resolve().parents[1]/'reproduced/representative'; fresh.mkdir(parents=True,exist_ok=True); run_transaction(fresh,config_for(plan['config'],case),case,seed)
 a=out/case['id']/str(seed); b=fresh/case['id']/str(seed)
 for filename,ignored in [('metrics.csv',['routing_us']),('timeseries.csv.gz',['routing_us'])]:
  x=pd.read_csv(a/filename).drop(columns=ignored); y=pd.read_csv(b/filename).drop(columns=ignored)
  pd.testing.assert_frame_equal(x,y,check_exact=False,rtol=1e-10,atol=1e-10)
 x=np.load(a/'environment.npz'); y=np.load(b/'environment.npz')
 assert x.files==y.files
 differences={}
 for key in x.files:
  differences[key]=float(np.max(np.abs(x[key]-y[key])))
  if key.startswith('prediction_'): assert np.allclose(x[key],y[key],rtol=1e-12,atol=1e-12)
  else: assert np.array_equal(x[key],y[key])
 (fresh/'reproduction.json').write_text(json.dumps(dict(passed=True,case=case['id'],seed=seed,methods=14,days=7,excluded=['wall clock routing_us'],max_array_differences=differences,prediction_tolerance=1e-12),indent=2))

if __name__=='__main__':
 import argparse,sys
 sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
 from scripts.submission_support import ROOT,OFFICIAL,independent
 p=argparse.ArgumentParser(); p.add_argument('--source',type=Path,default=OFFICIAL); p.add_argument('--out',type=Path,default=ROOT/'reproduced/representative'); a=p.parse_args(); run(a.source,independent(a.out)); print('REPRESENTATIVE PASS')
