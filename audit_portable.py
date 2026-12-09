from pathlib import Path
import json,hashlib,sys
import audit_final
from src.final_support import digest
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results_final/formal'
def portable_fingerprint(c,case,seed):
    meta=json.loads((OUT/case['id']/str(seed)/'manifest.json').read_text())
    adjusted=dict(c); adjusted['model_dir']=meta['config']['model_dir']
    payload=dict(config=adjusted,case=case,seed=seed,source={str(p.relative_to(ROOT)):digest(p) for p in sorted((ROOT/'src').glob('*.py'))},models={p.name:digest(p) for p in sorted(Path(c['model_dir']).glob('*')) if p.is_file()})
    return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
audit_final.fingerprint=portable_fingerprint
if __name__=='__main__':
    result=audit_final.audit(OUT)
    print(result)
    sys.exit(0 if result['passed'] else 1)
