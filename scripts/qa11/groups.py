"""Run every unittest module in an isolated Qt process with a disposable profile."""
import os,subprocess,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import re
def run(f):
    name=f.stem
    with TemporaryDirectory() as profile:
        env=dict(os.environ,WALLFICE_HOME=profile,QT_QPA_PLATFORM='offscreen')
        env['PYTHONPATH']=os.pathsep.join([str(Path('src').resolve()),str(Path('tests').resolve()),env.get('PYTHONPATH','')])
        with open('../testlog/'+name+'.log','w') as stream:
            try:proc=subprocess.run([sys.executable,'-c','import sys,unittest;sys.setswitchinterval(.00025);unittest.main(module=None)',name,'-v'],env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=240)
            except subprocess.TimeoutExpired:
                print(name,'TIMEOUT',flush=True)
                return 1
        print(name,proc.returncode,flush=True)
        return proc.returncode
if __name__=='__main__':
    Path('../testlog').mkdir(exist_ok=True)
    names=sorted(Path('tests').glob('test*.py'))
    if not names:raise SystemExit('Uruchom w katalogu źródłowym Wallfice.')
    with ThreadPoolExecutor(2) as pool:codes=list(pool.map(run,names))
    if any(codes):raise SystemExit(1)
    n=sum(int(re.search(r'Ran (\d+) tests?',Path('../testlog',f.stem+'.log').read_text(errors='replace'))[1]) for f in names)
    print(f'OK • {n} testów, modułów {len(names)}')
