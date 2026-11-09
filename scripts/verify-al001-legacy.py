# Compatibility shim → verify/verify-al001-legacy.py
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parent / 'verify' / 'verify-al001-legacy.py'), run_name='__main__')
