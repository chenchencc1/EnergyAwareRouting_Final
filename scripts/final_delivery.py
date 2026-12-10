"""Check delivered artifacts; acceptance documents are maintained explicitly."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.check_paper import check
from scripts.submission_support import ROOT,PAPER
if __name__=='__main__': check(PAPER,ROOT/'reproduced/checks/paper.json')
