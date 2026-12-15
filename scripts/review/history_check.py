"""Read-only history checks. Report counts only. No secret values in logs."""
from pathlib import Path
import re
import subprocess
import json

def git(*args):
    return subprocess.check_output(['git',*args])

def scan():
    blobs={}
    for line in git('rev-list','--objects','HEAD').decode().splitlines():
        key,_,name=line.partition(' ')
        if name:
            blobs[key]=name
    candidates=re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |ENCRYPTED )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{35,}|github_pat_[A-Za-z0-9_]{75,}|AKIA[A-Z0-9]{16}|sk-(?:proj-)?[A-Za-z0-9_-]{35,}|AIza[A-Za-z0-9_-]{34,}|xox[baprs]-[A-Za-z0-9-]{25,}')
    sensitive={'.env','google-desktop.json','credentials.json','token.json','id_rsa','id_ed25519'}
    result=dict(commits=int(git('rev-list','--count','HEAD')),blobs=0,sensitive_names=0,
                pattern_hits=0,mp3=0,exe=0)
    with subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as stream:
        for key,name in blobs.items():
            stream.stdin.write(key.encode()+b'\n')
            stream.stdin.flush()
            _,type_,size=stream.stdout.readline().split()
            raw=stream.stdout.read(int(size))
            if stream.stdout.read(1)!=b'\n':
                raise ValueError('bad object stream')
            if type_!=b'blob':
                continue
            result['blobs']+=1
            path=Path(name.lower())
            result['pattern_hits']+=len(candidates.findall(raw))
            result['sensitive_names']+=int(path.name in sensitive or path.suffix in {'.wfs','.sqlite','.pfx','.p12','.key','.pem'})
            if path.suffix in {'.mp3','.exe'}:
                result[path.suffix[1:]]+=1
        stream.stdin.close()
        if stream.wait():
            raise SystemExit('git cat-file failed')
    print(json.dumps(result,indent=2))
    if result['pattern_hits'] or result['sensitive_names']:
        raise SystemExit(1)

if __name__=='__main__':
    scan()
