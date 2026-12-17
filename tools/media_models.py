"""Audit all four USB speech archives against the compiled lock, without extracting code."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from wallfice.office.media_lock import PACKS


def verify(folder):
    expected=json.loads((ROOT/'tools/media-lock.json').read_text('utf8'))
    all_keys=set()
    files=0
    for name,(size,digest,pairs) in PACKS.items():
        path=folder/name
        if not path.is_file() or path.is_symlink() or path.stat().st_size!=size:
            raise ValueError(name)
        with path.open('rb') as src:
            if hashlib.file_digest(src,'sha256').hexdigest()!=digest:
                raise ValueError(name)
        with zipfile.ZipFile(path) as archive:
            members=set(archive.namelist())
            if len(members)!=len(archive.namelist()) or archive.testzip():
                raise ValueError('Bad speech ZIP')
            for file in members:
                key=PurePosixPath(file)
                if key.is_absolute() or '..' in key.parts or ':' in file or chr(92) in file:
                    raise ValueError('Unexpected path')
            keys={file.partition('/')[0] for file in members}
            if keys!=set(pairs.split()) or keys & all_keys:
                raise ValueError('Unexpected language pair')
            for k in keys:
                if k=='lektor':
                    if 'lektor/espeak-ng.dll' not in members or not any('espeak-ng-data/' in m for m in members):
                        raise ValueError('Missing voice data')
                elif not {k+'/model/model.bin',k+'/metadata.json'}<=members:
                    raise ValueError('Missing weights')
            all_keys.update(keys)
            files+=len(members)
            print(name,len(members),'entries OK')
    if all_keys!=set(expected):
        raise ValueError('Incomplete media archive set')
    print(files,'entries checked',sorted(all_keys))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    verify(cli.parse_args().folder)
