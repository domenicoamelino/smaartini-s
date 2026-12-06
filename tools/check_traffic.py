"""Synthetic queue and resource monitoring checks."""
import os
from pathlib import Path
import subprocess
import sys
root=Path(__file__).resolve().parents[1]
env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(root),str(root/'review_tests'),str(root/'ingestion')]))
if __name__ == '__main__':
    result = subprocess.run(
        [sys.executable, '-m', 'unittest', '-v', 'test_traffic_control', 'test_resource_monitor', 'test_heavy_dispatch', 'test_recap_queue', 'test_operating_policy', 'test_worker_lifecycle', 'test_system_control', 'test_ram_admission'],
        cwd=root,
        env=env,
    )
    raise SystemExit(result.returncode)
