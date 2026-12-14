"""Generate or check the public beta's CycloneDX inventory from its exact Git tree.

Only the Python standard library is needed. No code from the release is executed.
License expressions describe the primary projects, not every embedded DLL.
"""
from pathlib import Path
import argparse
import ast
import hashlib
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REVISION = '5e823ff4da7015f4de0b178521d9f836397385fb'
TAG = 'v1.2.1-beta.1'
REPO = 'https://github.com/JakubKownacki/Wallfice-Desktop'
OUT = ROOT / 'releases' / (TAG + '.cdx.json')
# Primary project declarations from the wheel metadata for this exact release.
PY_LICENSES = {
    'pyside6-essentials': 'LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only',
    'shiboken6': 'LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only',
    'av': 'BSD-3-Clause', 'cffi': 'MIT-0', 'charset-normalizer': 'MIT',
    'cryptography': 'Apache-2.0 OR BSD-3-Clause', 'ctranslate2': 'MIT',
    'et-xmlfile': 'MIT', 'lameenc': 'LGPL-3.0-or-later', 'lxml': 'BSD-3-Clause',
    'numpy': 'BSD-3-Clause', 'openpyxl': 'MIT', 'pdfminer-six': 'MIT',
    'pdfplumber': 'MIT', 'pillow': 'MIT-CMU', 'pillow-heif': 'BSD-3-Clause',
    'pycparser': 'BSD-3-Clause', 'pypdf': 'BSD-3-Clause', 'pypdfium2': None,
    'python-docx': 'MIT', 'python-pptx': 'MIT', 'pywhispercpp': 'MIT',
    'pyyaml': 'MIT', 'sentencepiece': 'Apache-2.0', 'spylls': 'MIT',
    'tesserocr': 'MIT', 'typing-extensions': 'PSF-2.0', 'xlsxwriter': 'BSD-2-Clause',
}


def source(path):
    return subprocess.check_output(['git', 'show', REVISION + ':' + path], cwd=ROOT)


def constant(path, name):
    for node in ast.parse(source(path)).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == name:
            return ast.literal_eval(node.value)
    raise ValueError(name)


def hashes(digest):
    if not re.fullmatch('[a-f0-9]{64}', digest):
        raise ValueError('Missing SHA-256')
    return [{'alg': 'SHA-256', 'content': digest}]


def component(ref, kind, name, version, digest, where, license_id, phase, **extra):
    item = {'type': kind, 'bom-ref': ref, 'name': name, 'hashes': hashes(digest),
            'externalReferences': [{'type': 'distribution', 'url': where}],
            'properties': [{'name': 'wallfice:delivery', 'value': phase}], **extra}
    if version:
        item['version'] = version
    if license_id:
        item['licenses'] = [{'expression': license_id}]
    return item


def generate():
    data = json.loads(source('tools/pypi.json'))
    wheel_hashes = json.loads(source('tools/wheels.json'))
    if {key: meta['sha256'] for key, meta in data.items()} != wheel_hashes:
        raise ValueError('PyPI wheel list differs from the release lock')
    entries = []
    for key, meta in sorted(data.items()):
        name = re.sub(r'[-_.]+', '-', meta['project']).lower()
        version = meta['version']
        purl = f'pkg:pypi/{name}@{version}'
        entries.append(component(purl, 'library', name, version, meta['sha256'],
                                 meta['url'], PY_LICENSES[name], 'installer-download', purl=purl))
    for file, kind, name, version, license_id in [
        ('py313.zip', 'platform', 'CPython (Windows embeddable)', '3.13.17', 'PSF-2.0'),
        ('llama.zip', 'application', 'llama.cpp CPU x64', 'b8075', 'MIT'),
        ('ggml.bin', 'machine-learning-model', 'Whisper small q5_1', None, 'MIT'),
        ('en.zip', 'machine-learning-model', 'Argos Translate EN-PL', '1.9', 'CC-BY-4.0'),
        ('pl.zip', 'machine-learning-model', 'Argos Translate PL-EN', '1.9', 'CC-BY-4.0'),
    ]:
        url, digest = constant('tools/prepare.py', 'DOWNLOADS')[file]
        phase = 'bundled-input' if file == 'py313.zip' else 'installer-download'
        entries.append(component(file, kind, name, version, digest, url, license_id, phase))
    for path, kind, label, version, lic in [
        ('src/wallfice/resources/tessdata/pol.traineddata', 'machine-learning-model', 'Tesseract Polish', '87416418657359cb625c412a48b6e1d6d41c29bd', 'Apache-2.0'),
        ('src/wallfice/resources/tessdata/eng.traineddata', 'machine-learning-model', 'Tesseract English', '87416418657359cb625c412a48b6e1d6d41c29bd', 'Apache-2.0'),
        ('src/wallfice/resources/slownik/pl_PL.aff', 'data', 'Polish affix rules', '2017-05-14', None),
        ('src/wallfice/resources/slownik/pl_PL.dic', 'data', 'Polish spellcheck dictionary', '2017-05-14', None),
        ('src/wallfice/vendor/qrencoder.py', 'file', 'QR encoder', None, None),
        ('tools/graphics.zip', 'file', 'Wallfice UI resources including Lucide', None, None),
    ]:
        entries.append(component(path, kind, label, version, hashlib.sha256(source(path)).hexdigest(),
                                 f'{REPO}/blob/{REVISION}/{path}', lic, 'bundled-input'))
    engine = 'src/wallfice/ai/engine.py'
    name, rev, digest = (constant(engine, key) for key in ('MODEL', 'REV', 'SHA'))
    entries.append(component(name, 'machine-learning-model', name, rev, digest,
                             f'https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/{rev}/{name}',
                             'Apache-2.0', 'optional-after-install', scope='optional'))
    if len({c['bom-ref'] for c in entries}) != 40:
        raise ValueError('Unexpected number of inputs for beta 1')
    sums = (ROOT / 'releases' / (TAG + '.sha256')).read_text('ascii').splitlines()
    files = {line.split('  ')[1]: line.split('  ')[0] for line in sums}
    exe = 'Wallfice-1.2.1-Windows-x64.exe'
    app = component('wallfice', 'application', 'Wallfice', TAG[1:], files[exe],
                    f'{REPO}/releases/download/{TAG}/{exe}', 'GPL-3.0-only', 'unsigned-installer')
    app['externalReferences'].append({'type': 'vcs', 'url': f'{REPO}/tree/{REVISION}'})
    return {'bomFormat': 'CycloneDX', 'specVersion': '1.6', 'version': 1,
            'metadata': {'component': app}, 'components': entries,
            'compositions': [{'aggregate': 'incomplete', 'assemblies': ['wallfice']}]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    ns = parser.parse_args()
    output = (json.dumps(generate(), indent=2, ensure_ascii=False) + '\n').encode()
    if ns.write:
        OUT.write_bytes(output)
    if OUT.read_bytes() != output:
        raise SystemExit('Inventory does not match the pinned public beta')
    print('40 unique input records checked against ' + REVISION)
