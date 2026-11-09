# Compatibility shim → audit/audit-action-source-integrity.py
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parent / 'audit' / 'audit-action-source-integrity.py'), run_name='__main__')
