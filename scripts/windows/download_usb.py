"""Download the pinned Wallfice USB kit into a user-selected folder."""
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from components import check, download

BASE = 'https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/'


def asset_url(name):
    # The speech and Qwen files stay pinned to their original release.
    tag = 'v3.0.0-rc.6' if name == 'Wallfice-Instaluj.exe' else 'v3.0.0-rc.1'
    return BASE + tag + '/' + name


def plain(path):
    if path.is_symlink() or (path.exists() and getattr(path.lstat(), 'st_file_attributes', 0)
                             & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f'Wybierz folder bez łączy. Sprawdź {path.name}.')


def transfer(folder, items, fetch=download):
    for entry in [folder, *folder.parents]:
        plain(entry)
    folder.mkdir(parents=True, exist_ok=True)
    missing = []
    for item in items:
        name = item['name']
        if not name or Path(name).name != name or ':' in name or name in ('.','..'):
            raise ValueError('Nieprawidłowa nazwa pliku.')
        path = folder / name
        plain(path)
        if path.exists():
            if not path.is_file():
                raise ValueError(name)
            print('Sprawdzam', name, flush=True)
            check(path, item['size'], item['sha256'])
        else:
            missing.append(item)
    if missing and shutil.disk_usage(folder).free < sum(x['size'] for x in missing) + (32 << 20):
        raise ValueError('Za mało miejsca. Przygotuj 5 GB na cały zestaw.')
    for i, item in enumerate(missing, 1):
        name = item['name']
        print(f'[{i}/{len(missing)}] {name}', flush=True)
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            path = Path(temp)/'download.part'
            fetch(dict(item, url=asset_url(name)), path)
            check(path, item['size'], item['sha256'])
            target = folder / name
            plain(target)
            if target.exists():
                raise FileExistsError(name)
            path.rename(target)  # On Windows, rename never replaces an existing file.
    print('Gotowe. Uruchom Wallfice-Instaluj.exe z kompletu na komputerze docelowym.', flush=True)


if __name__ == '__main__':
    try:
        items = json.loads((ROOT/'usb-3.0.0.json').read_text('utf8'))
        transfer(Path(sys.argv[1]).absolute(), items)
    except Exception as exc:
        print(str(exc) if isinstance(exc, ValueError) else 'Błąd pobierania lub zapisu.',flush=True)
        sys.exit(1)
