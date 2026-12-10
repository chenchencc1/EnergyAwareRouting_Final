"""Independent-output quick/full reproduction; full requires explicit --mode full."""
from pathlib import Path
import argparse,json,shutil,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.submission_support import ROOT,OFFICIAL,PAPER,independent,scientific_hashes
from scripts.prepare_plot_data import prepare
from scripts.check_paper import check,regenerate_manifest,STATIC

def render(source,paper,font=None,verify_reference=False):
 paper=independent(paper); prepare(source,paper/'data',verify_reference)
 command=[sys.executable,str(ROOT/'scripts/plot_paper.py'),'--data',str(paper/'data'),'--out',str(paper/'figures')]
 if font: command+=['--font',str(font)]
 subprocess.run(command,check=True)
 for name in STATIC:
  for extension in ['png','pdf']: shutil.copy2(PAPER/'figures'/f'{name}.{extension}',paper/'figures'/f'{name}.{extension}')
 regenerate_manifest(paper); check(paper,paper/'verification.json')
 return paper

def reproduce(mode,source,out,font=None,workers=3):
 out=independent(out); out.mkdir(parents=True,exist_ok=True); before=scientific_hashes()
 (out/'reproduction_checks.json').unlink(missing_ok=True)
 source=Path(source).resolve()
 if mode=='full':
  source=out/'formal'
  for operation in ['run','prediction','audit','stats']:
   subprocess.run([sys.executable,str(ROOT/'formal.py'),'--mode',operation,'--out',str(source),'--workers',str(workers)],check=True)
 paper=render(source,out/'paper_figures',font,verify_reference=mode=='quick')
 after=scientific_hashes(); assert before==after,'正式科研输入发生变化'
 (out/'reproduction_checks.json').write_text(json.dumps(dict(passed=True,mode=mode,source=str(source),experimental_figures=29,static_copied=4,scientific_hashes_unchanged=True,protected_files=len(before)),ensure_ascii=False,indent=2))
 return paper

if __name__=='__main__':
 p=argparse.ArgumentParser(); p.add_argument('--mode',choices=['quick','full'],default='quick'); p.add_argument('--source',type=Path,default=OFFICIAL); p.add_argument('--out',type=Path); p.add_argument('--font'); p.add_argument('--workers',type=int,default=3); a=p.parse_args()
 reproduce(a.mode,a.source,a.out or ROOT/'reproduced'/a.mode,a.font,a.workers)
