"""Validate paper artifacts in Git checkouts and standalone ZIP extractions."""
from pathlib import Path
import json,re,sys
import pandas as pd
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.plot_paper import ROOT,protected,sha

def main():
 out=ROOT/'results_final/paper_figures'; manifest=pd.read_csv(out/'figure_manifest.csv'); rows=[]
 expected={*[f'Fig3-{i:02d}' for i in range(1,6)],*[f'Fig4-{i:02d}' for i in range(1,17)]}
 assert set(manifest[manifest.figure.str.startswith('Fig')].figure)==expected
 assert manifest.figure.is_unique
 for row in manifest.itertuples():
  for name,h in json.loads(row.files_sha256).items(): assert sha(out/name)==h,name
  for name,h in json.loads(row.source_hashes).items(): assert sha(ROOT/name)==h,name
  im=Image.open(out/(row.figure+'.png')); assert all(abs(v-600)<.1 for v in im.info['dpi'])
  b=(out/(row.figure+'.pdf')).read_bytes(); fonts=set(x.decode() for x in re.findall(rb'/BaseFont\s*/([^\s/]+)',b))
  assert fonts and all('STSongti-SC-Regular' in x or 'SimSun' in x for x in fonts)
  assert b'/FontFile2' in b
  data=pd.read_csv(out/(row.figure+'.csv'))
  if row.figure.startswith('Supp'): assert len(set(data.method))==14
  rows.append(dict(figure=row.figure,png_dpi=im.info['dpi'],dimensions=im.size,pdf_fonts=sorted(fonts),embedded=True))
 assert protected(ROOT)==json.loads((out/'input_hashes.json').read_text())
 a=pd.read_csv(out/'Fig4-12.csv'); b=pd.read_csv(out/'Supp-recovery.csv'); keys=['case','method']
 pd.testing.assert_frame_equal(a.sort_values(keys).reset_index(drop=True),b[b.method.isin(a.method)].sort_values(keys).reset_index(drop=True))
 (out/'artifact_validation.json').write_text(json.dumps(dict(passed=True,figures=rows,protected_files=len(json.loads((out/'input_hashes.json').read_text())),shared_recovery_intervals_identical=True),ensure_ascii=False,indent=2))
 print('PASS:',len(rows),'figures; input hashes, embedded fonts, 600 DPI and shared recovery intervals')
if __name__=='__main__': main()
