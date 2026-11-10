"""Run Notes contracts, image repairs, durable queue and approval regressions offline."""
import os
from pathlib import Path
import subprocess
import sys

root=Path(__file__).resolve().parents[1]
env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(root),str(root/'review_tests'),str(root/'ingestion')]))
if __name__=='__main__':
    raise SystemExit(subprocess.run([sys.executable,'-m','unittest','discover',
        '-s',str(root/'review_tests'),'-p','test_notes*.py','-v'],cwd=root,env=env).returncode)
