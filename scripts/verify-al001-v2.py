# Compatibility shim → verify/verify-al001-v2.py
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parent / 'verify' / 'verify-al001-v2.py'), run_name='__main__')
