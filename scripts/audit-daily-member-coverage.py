# Compatibility shim → audit/audit-daily-member-coverage.py
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parent / 'audit' / 'audit-daily-member-coverage.py'), run_name='__main__')
