# Compatibility shim → audit/audit-source-row-integrity.py
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parent / 'audit' / 'audit-source-row-integrity.py'), run_name='__main__')
