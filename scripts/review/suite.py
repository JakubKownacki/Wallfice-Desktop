"""One Qt process and temporary profile per module. Keep JUnit on failure."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[2]

def run(test,out,stage):
    with TemporaryDirectory() as home:
        start=time.monotonic()
        env=dict(os.environ,WALLFICE_HOME=home,QT_QPA_PLATFORM='offscreen',
                 PYTHONPATH=os.pathsep.join([str(stage/'src'),str(ROOT)]),
                 OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1')
        with (out/(test.stem+'.log')).open('wb') as log:
            try:
                code=subprocess.run([sys.executable,'-m','pytest','-q',str(test.relative_to(ROOT)),
                    '--tb=short','--junitxml='+str(out/(test.stem+'.xml'))],cwd=ROOT,
                    env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300).returncode
            except subprocess.TimeoutExpired:
                code=124
        print(test.name,code,round(time.monotonic()-start,1),flush=True)
        if code:
            lines=(out/(test.stem+'.log')).read_text(errors='replace').splitlines()
            for line in lines:
                if line.startswith(('FAILED ','ERROR ', 'E   ')):
                    print(line.split(' - ')[0],flush=True)
        return code

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('out',type=Path)
    args.add_argument('--jobs',type=int,default=2)
    args.add_argument('--stage',type=Path,default=ROOT)
    ns=args.parse_args()
    stage=ns.stage.resolve()
    if not (stage/'src/wallfice/__init__.py').is_file():
        raise ValueError('Brak aplikacji w wybranym katalogu')
    print('Źródło testów',stage,flush=True)
    files=sorted((ROOT/'tests').glob('test*.py'))
    out=ns.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    if not files:
        raise SystemExit('Brak testów')
    with ThreadPoolExecutor(ns.jobs) as pool:
        results=list(pool.map(lambda test:run(test,out,stage),files))
    print('modules',len(results),'failed',sum(bool(x) for x in results))
    raise SystemExit(int(any(results)))
