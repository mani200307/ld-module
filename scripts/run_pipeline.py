"""CLI wrapper for the governed end-to-end DAG."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.orchestration.pipeline import main
if __name__=='__main__':main()
