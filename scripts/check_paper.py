"""Validate authoritative or regenerated paper figures without changing them."""
from pathlib import Path
import argparse,json,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from PIL import Image
from scripts.submission_support import ROOT,PAPER,sha,independent,scientific_hashes
STATIC={'Fig3-01','Fig3-02','Fig3-04','Fig3-05'}

def check(paper,report):
 paper=Path(paper).resolve(); report=independent(report); manifest=pd.read_csv(paper/'figure_manifest.csv'); rows=[]
 report.unlink(missing_ok=True)
 expected={*[f'Fig3-{i:02d}' for i in range(1,6)],*[f'Fig4-{i:02d}' for i in range(1,17)]}
 assert set(manifest[manifest.figure.str.startswith('Fig')].figure)==expected
 assert manifest.figure.is_unique and len(manifest)==33
 assert {p.stem for p in (paper/'figures').glob('*.png')}==set(manifest.figure)
 assert {p.stem for p in (paper/'figures').glob('*.pdf')}==set(manifest.figure)
 for row in manifest.itertuples():
  png=paper/'figures'/f'{row.figure}.png'; pdf=paper/'figures'/f'{row.figure}.pdf'
  assert sha(png)==row.png_sha256 and sha(pdf)==row.pdf_sha256
  im=Image.open(png); assert all(abs(v-600)<.1 for v in im.info['dpi'])
  b=pdf.read_bytes(); fonts=set(x.decode() for x in re.findall(rb'/BaseFont\s*/([^\s/]+)',b))
  assert fonts and all(any(name in f for name in ['BousungEG-Light-GB','STSongti-SC-Regular','SimSun']) for f in fonts),fonts
  assert b'/FontFile2' in b
  if row.figure in STATIC:
   assert sha(png)==sha(PAPER/'figures'/png.name) and sha(pdf)==sha(PAPER/'figures'/pdf.name)
  else:
   for f in str(row.input_csv).split(';'):
    assert (paper/f.strip()).is_file(),f
  rows.append(dict(figure=row.figure,png_dpi=im.info['dpi'],dimensions=im.size,pdf_fonts=sorted(fonts),png_sha256=sha(png),pdf_sha256=sha(pdf)))
 for row in pd.read_csv(paper/'data_sources.csv').itertuples(): assert sha(paper/row.file)==row.sha256
 provenance=ROOT/'delivery_checks/attachment_provenance.json'
 if paper==PAPER:
  expected_files=json.loads(provenance.read_text())['files']
  for name,h in expected_files.items():
   if name.startswith(('figures/','data/')): assert sha(paper/name)==h,name
  baseline=ROOT/'delivery_checks/scientific_hashes_before.json'
  assert scientific_hashes()==json.loads(baseline.read_text()),'正式科研文件哈希发生变化'
 report.parent.mkdir(parents=True,exist_ok=True); report.write_text(json.dumps(dict(passed=True,body_figures=21,supplements=12,experimental_figures=29,static_figures=4,figures=rows),ensure_ascii=False,indent=2))
 print('PAPER PASS: 21 body, 12 supplement, 600 DPI, embedded fonts, hashes')
 return rows

def regenerate_manifest(paper):
 paper=Path(paper); manifest=pd.read_csv(PAPER/'figure_manifest.csv')
 for i,row in manifest.iterrows():
  png=paper/'figures'/f'{row.figure}.png'; pdf=paper/'figures'/f'{row.figure}.pdf'; im=Image.open(png)
  manifest.loc[i,'png_sha256']=sha(png); manifest.loc[i,'pdf_sha256']=sha(pdf); manifest.loc[i,'png_pixels']=f'{im.width}×{im.height}'
 manifest.to_csv(paper/'figure_manifest.csv',index=False)
 records=[]
 extraction=json.loads((paper/'data_extraction.json').read_text())
 for entry in extraction['files']: records.append(dict(file='data/'+entry['file'],source_files=json.dumps(entry['source_files']),processing='scripts/prepare_plot_data.py从正式数据自动提取',sha256=sha(paper/'data'/entry['file'])))
 pd.DataFrame(records).to_csv(paper/'data_sources.csv',index=False)

if __name__=='__main__':
 p=argparse.ArgumentParser(); p.add_argument('--paper',type=Path,default=PAPER); p.add_argument('--report',type=Path,default=ROOT/'reproduced/checks/paper.json'); a=p.parse_args(); check(a.paper,a.report)
