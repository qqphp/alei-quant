# Compatibility shim → verify/verify-final-source-restore.py
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parent / 'verify' / 'verify-final-source-restore.py'), run_name='__main__')
