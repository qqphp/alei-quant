# Compatibility shim → audit/audit-collection-operation-coverage.py
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parent / 'audit' / 'audit-collection-operation-coverage.py'), run_name='__main__')
