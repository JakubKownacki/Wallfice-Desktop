"""Measure trials serially. Avoid two simultaneous llama.cpp processes on the same host."""
from pathlib import Path
import subprocess
import sys
import os
import time
import json

engine,model,evidence=[Path(p).resolve() for p in sys.argv[1:]]
failed=False
for name,folder in [('model','estimate'),('writer','chapters')]:
    start=time.monotonic()
    with (evidence/(name+'-usb.log')).open('wb') as log:
        proc=subprocess.Popen([sys.executable,'-u',f'scripts/review/{name}_check.py',engine,model,evidence/folder],
                              stdout=log,stderr=subprocess.STDOUT)
        _,status,usage=os.wait4(proc.pid,0)
        proc.returncode=os.waitstatus_to_exitcode(status)
        failed=failed or proc.returncode != 0
        print(json.dumps(dict(test=name,seconds=round(time.monotonic()-start,2),peakKiB=usage.ru_maxrss,
                              user=round(usage.ru_utime,2),system=round(usage.ru_stime,2),
                              code=proc.returncode)),flush=True)
sys.exit(int(failed))
