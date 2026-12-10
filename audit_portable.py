"""Read-only portable audit: restore recorded model path only in cache identity."""
from pathlib import Path
import argparse,json,hashlib,sys
from unittest.mock import patch
import audit_final
from src.final_support import digest
ROOT=Path(__file__).resolve().parent

def run(source,report):
 source=Path(source).resolve(); report=Path(report).resolve()
 if report.is_relative_to(ROOT/'results_final'): raise ValueError('审计报告不能覆盖正式交付')
 def portable_fingerprint(c,case,seed):
  meta=json.loads((source/case['id']/str(seed)/'manifest.json').read_text())
  adjusted=dict(c); adjusted['model_dir']=meta['config']['model_dir']
  payload=dict(config=adjusted,case=case,seed=seed,source={str(p.relative_to(ROOT)):digest(p) for p in sorted((ROOT/'src').glob('*.py'))},models={p.name:digest(p) for p in sorted(Path(c['model_dir']).glob('*')) if p.is_file()})
  return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
 with patch.object(audit_final,'fingerprint',portable_fingerprint): result=audit_final.audit(source,report)
 return result

if __name__=='__main__':
 p=argparse.ArgumentParser(); p.add_argument('--source',type=Path,default=ROOT/'results_final/formal'); p.add_argument('--report',type=Path,default=ROOT/'reproduced/checks/audit.json'); a=p.parse_args()
 result=run(a.source,a.report); print(result); sys.exit(0 if result['passed'] else 1)
