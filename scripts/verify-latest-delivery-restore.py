# Compatibility shim → verify/verify-latest-delivery-restore.py
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parent / 'verify' / 'verify-latest-delivery-restore.py'), run_name='__main__')
