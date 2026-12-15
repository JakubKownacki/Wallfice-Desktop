"""Offline gate for source, unpacked NSIS payload and installed source tree."""
import ast
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name('resources.json')


def icon_literals(source):
    # Literal arguments and dictionaries in the native UI. Dynamic providers
    # are enumerated by the Qt test against the actual installed package.
    for path in source.rglob('*.py'):
        tree = ast.parse(path.read_text('utf-8-sig'), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = getattr(node.func, 'attr', getattr(node.func, 'id', ''))
            pos = {'glyph':0, 'btn':2, 'label_icon':2, 'command':1}.get(func)
            if path.name == 'sheet_ribbon.py':
                pos = {'choice':2, 'button':3}.get(func, pos)
            if pos is None:
                continue
            item = next((kw.value for kw in node.keywords if kw.arg in ('art','icon','default','name')),
                        node.args[pos] if pos < len(node.args) else None)
            if isinstance(item,ast.Constant) and isinstance(item.value,str) and item.value:
                yield item.value, f'{path.name}#{node.lineno}'


def check(root):
    source = root/'src/wallfice'
    expected = json.loads(MANIFEST.read_text('utf8'))
    problems = []
    for rel, digest in expected.items():
        p = root/rel
        if not p.is_file() or p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:
            problems.append(rel)
    known = {Path(p).stem for p in expected if '/word-icons/' in p}
    actual = {p.stem for p in (source/'resources/word-icons').glob('*.png')}
    problems.extend(sorted(known ^ actual))
    for name, origin in icon_literals(source):
        if name not in known:
            problems.append(f'{origin} {name}')
    if problems:
        raise ValueError('Niezgodne zasoby · '+', '.join(problems))
    print(f'OK · {len(expected)} sum SHA-256, {len(known)} ikon, odwołania w źródłach')


if __name__ == '__main__':
    check(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT)
