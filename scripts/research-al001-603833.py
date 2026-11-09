# Compatibility shim → research/research-al001-603833.py
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parent / 'research' / 'research-al001-603833.py'), run_name='__main__')
