from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1]
OFFICIAL=ROOT/'results_final/formal'
PAPER=ROOT/'results_final/paper_figures'

def sha(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()

def scientific_hashes():
 paths=[*OFFICIAL.rglob('*'),*(ROOT/'checkpoints').rglob('*'),*(ROOT/'configs').rglob('*'),*(ROOT/'src').glob('*.py')]
 return {str(p.relative_to(ROOT)):sha(p) for p in sorted(paths) if p.is_file() and '__pycache__' not in str(p) and p.name!='figure_manifest.csv' and 'figures' not in p.parts}

def independent(path):
 path=Path(path).resolve()
 if path==ROOT or path.is_relative_to((ROOT/'results_final').resolve()) or path.is_relative_to((ROOT/'checkpoints').resolve()) or path.is_relative_to((ROOT/'src').resolve()) or path.is_relative_to((ROOT/'configs').resolve()):
  raise ValueError('输出必须位于独立目录，不能覆盖正式交付')
 return path

def compare_frames(actual,expected):
 import pandas as pd
 keys=[k for k in ['case','method','metric','model','comparison','panel','duration','epoch','t'] if k in actual.columns]
 assert list(actual.columns)==list(expected.columns),(list(actual.columns),list(expected.columns))
 if keys:
  actual=actual.sort_values(keys,kind='stable'); expected=expected.sort_values(keys,kind='stable')
 pd.testing.assert_frame_equal(actual.reset_index(drop=True),expected.reset_index(drop=True),check_dtype=False,check_exact=False,rtol=1e-10,atol=1e-10)
