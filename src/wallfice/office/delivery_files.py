"""Edit one numeric XLSX cell while preserving the other XML parts verbatim."""
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import io
import json
import os
import posixpath
import re
import tempfile
from uuid import uuid4
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from openpyxl import load_workbook
from openpyxl.utils.cell import coordinate_from_string
from . import delivery

MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def inspect_cell(path, sheet, address):
    path = Path(path).resolve()
    if path.suffix.lower() != '.xlsx':
        raise ValueError('Wybierz skoroszyt XLSX.')
    addr = address.strip().upper()
    coordinate_from_string(addr)
    raw = path.read_bytes()
    book = load_workbook(io.BytesIO(raw), read_only=True, data_only=False)
    try:
        ws = book[sheet]
        cell = ws[addr]
        if cell.data_type == 'f':
            raise ValueError('Wskazana komórka zawiera formułę. Wybierz jej komórkę wejściową.')
        if type(cell.value) not in (int, float):
            raise ValueError('Wskaż komórkę z liczbą.')
        values = next(ws.iter_rows(min_row=cell.row, max_row=cell.row, max_col=min(80, ws.max_column or cell.column), values_only=True))
        labels = [[i, str(v)] for i, v in enumerate(values, 1) if i != cell.column and isinstance(v, str) and (not v.startswith('='))]
        return dict(path=str(path), sheet=sheet, address=addr, value=str(cell.value), labels=labels, hash=sha256(raw).hexdigest())
    finally:
        book.close()


def updated_bytes(raw, sheet, addr, value):
    output = io.BytesIO()
    with ZipFile(io.BytesIO(raw)) as zin, ZipFile(output, 'w') as zout:
        workbook = ET.fromstring(zin.read('xl/workbook.xml'))
        sheetid = next((el.get('{' + REL + '}id') for el in workbook.findall('.//{' + MAIN + '}sheet') if el.get('name') == sheet))
        rels = ET.fromstring(zin.read('xl/_rels/workbook.xml.rels'))
        rel = next((el.get('Target') for el in rels if el.get('Id') == sheetid))
        target = rel.lstrip('/') if rel.startswith('/') else posixpath.normpath(posixpath.join('xl', rel))
        for info in zin.infolist():
            content = zin.read(info)
            if info.filename == target:
                cell = re.compile(b'<(?:[\\w]+:)?c\\b(?=[^>]*\\br="' + addr.encode() + b'")[^>]*>.*?</(?:[\\w]+:)?c>', re.S)
                def patch(m):
                    v, n = re.subn(b'(<(?:\\w+:)?v>)[^<]*(</(?:\\w+:)?v>)', lambda x: x[1] + format(value, 'f').encode() + x[2], m[0])
                    if n != 1:
                        raise ValueError('Nietypowa komórka. Wybierz inne pole.')
                    return v
                content, n = cell.subn(patch, content)
                if n != 1:
                    raise ValueError('Adres komórki jest niejednoznaczny.')
            zout.writestr(info, content)
    return output.getvalue()


def apply_cell(binding, value, expected, checkpoint=None):
    path = Path(binding['path'])
    if path.with_name('~$' + path.name).exists():
        raise ValueError('Zamknij plik w Excelu i ponów zapis.')
    current = inspect_cell(path, binding['sheet'], binding['address'])
    if (Decimal(current['value'])!=Decimal(binding['value']) or current['labels']!=binding['labels']
            or (not binding['labels'] and current['hash']!=binding['hash'])):
        raise ValueError('Wartość lub położenie pozycji się zmieniło. Wskaż komórkę ponownie.')
    if current['hash'] != expected:
        raise ValueError('Plik zmienił się od podglądu. Odśwież i zatwierdź ponownie.')
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError('Plik zmienił się podczas odczytu.')
    new = updated_bytes(raw, binding['sheet'], binding['address'], delivery.number(value))
    backup = path.with_name(path.stem + '.przed-Wallfice-' + uuid4().hex[:12] + '.xlsx')
    with backup.open('xb') as f:
        f.write(raw)
    if checkpoint:
        checkpoint(sha256(new).hexdigest(), str(backup))
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(new)
    try:
        if path.with_name('~$' + path.name).exists() or sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Plik jest otwarty lub został zmieniony. Ponów podgląd.')
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return (str(backup), inspect_cell(path, binding['sheet'], binding['address']))


def add_target(store, p, c, lid, kind, name, value, config):
    delivery.line(store, p, c, lid)
    with store.db:
        return store.db.execute('INSERT INTO dl_target(line,kind,name,value,config) VALUES(?,?,?,?,?)',
           (lid,kind,name,value,json.dumps(config,ensure_ascii=False))).lastrowid


def effect_rows(store, p, c, lid, eid):
    delivery.line(store, p, c, lid)
    ev = next((e for e in delivery.entries(store, lid) if e['id'] == eid))
    field = {'Ustalenie': 'Cena', 'Termin': 'Termin', 'Ilość': 'Ilość'}.get(ev['kind'])
    res = []
    for t in store.db.execute('SELECT * FROM dl_target WHERE line=?', (lid,)):
        cfg = json.loads(t['config'])
        if cfg['field'] != field:
            continue
        after = ev['data'].get({'Cena': 'price', 'Termin': 'day', 'Ilość': 'qty'}[field], '')
        if after == '':
            continue
        before = t['value']
        if t['kind'] == 'Szkic poczty':
            from . import maildesk
            edit = maildesk.manual_edit(store, p, cfg['sid'], cfg['account'])
            if edit:
                before = edit[1]
        if t['kind'] == 'Szkic poczty' or t['kind'] == 'Zadanie':
            old = cfg['match']
            if before.count(old) != 1:
                res.append((t, cfg, before, None))
                continue
            after = before.replace(old, after, 1)
        res.append((t, cfg, before, after))
    return res


def write_status(db, eid, tid, before, after, status):
    db.execute(
        'INSERT INTO dl_effect(event,target,before,after,status) VALUES(?,?,?,?,?) '
        'ON CONFLICT(event,target) DO UPDATE SET before=excluded.before,after=excluded.after,status=excluded.status',
        (eid,tid,before,after,status),
    )


def journal(store, tid, eid, direction, before, after):
    def checkpoint(digest, backup):
        with store.db:
            store.db.execute('INSERT INTO dl_pending VALUES(?,?,?,?,?,?,?)',
                             (tid,eid,direction,before,after,digest,backup))
    return checkpoint


def recover(store, lid):
    rows = store.db.execute('SELECT j.*,t.config FROM dl_pending j JOIN dl_target t ON t.id=j.target WHERE t.line=?', (lid,)).fetchall()
    for r in rows:
        cfg = json.loads(r['config'])
        b = cfg['binding']
        try:
            current = inspect_cell(b['path'], b['sheet'], b['address'])
        except (ValueError,OSError,KeyError):
            continue
        with store.db:
            if current['hash'] == r['expected']:
                cfg.update(binding=current, backup=r['backup'])
                store.db.execute('UPDATE dl_target SET config=?,value=? WHERE id=?', (json.dumps(cfg), r['after'], r['target']))
                if r['direction'] == 'undo':
                    store.db.execute("UPDATE dl_effect SET status='Cofnięto' WHERE event=? AND target=?", (r['event'], r['target']))
                else:
                    write_status(store.db, r['event'], r['target'], r['before'], r['after'], 'Zapisano')
            elif current['hash']!=b['hash']:
                write_status(store.db, r['event'], r['target'], r['before'], r['after'], 'Wymaga decyzji · sprawdź plik i kopię ' + r['backup'])
            store.db.execute('DELETE FROM dl_pending WHERE target=?', (r['target'],))


def apply_effects(store, p, c, lid, eid, selected, previews):
    from . import maildesk
    results = []
    recover(store, lid)
    for t, cfg, before, after in effect_rows(store, p, c, lid, eid):
        tid = t['id']
        previous = store.db.execute('SELECT status FROM dl_effect WHERE event=? AND target=?', (eid, tid)).fetchone()
        if previous and previous[0] == 'Zapisano':
            continue
        status = 'Pominięto'
        try:
            if tid in selected:
                if after is None:
                    raise ValueError('Wskaż ponownie fragment w aktualnej treści.')
                if previews[tid][0] != before:
                    raise ValueError('Treść zmieniła się od podglądu.')
                if t['kind'] == 'Excel':
                    backup, binding = apply_cell(cfg['binding'], after, previews[tid][1], journal(store, tid, eid, 'apply', before, after))
                    cfg.update(binding=binding, backup=backup)
                if t['kind'] in ('Zadanie', 'Szkic poczty'):
                    event = next((e for e in delivery.entries(store, lid) if e['id'] == eid))
                    cfg['prior_match'] = cfg['match']
                    cfg['match'] = event['data'][{'Cena': 'price', 'Termin': 'day', 'Ilość': 'qty'}[cfg['field']]]
                status = 'Zapisano'
        except (OSError,ValueError,KeyError) as err:
            status = 'Wymaga decyzji · ' + str(err)
        with store.db:
            if status == 'Zapisano':
                if t['kind'] == 'Szkic poczty':
                    maildesk.write_thread_edit(store, p, cfg['sid'], cfg['account'], after)
                store.db.execute('UPDATE dl_target SET value=?,config=? WHERE id=?', (after, json.dumps(cfg), tid))
            write_status(store.db, eid, tid, before, after or '', status)
            store.db.execute('DELETE FROM dl_pending WHERE target=?', (tid,))
        results.append(t['name'] + ' · ' + status)
    return results


def undo(store, p, c, lid, effect_id):
    from . import maildesk
    delivery.line(store, p, c, lid)
    recover(store, lid)
    r = store.db.execute('SELECT e.*,t.kind,t.config,t.value FROM dl_effect e JOIN dl_target t ON t.id=e.target WHERE e.id=? AND t.line=? AND e.status=?', (effect_id, lid, 'Zapisano')).fetchone()
    if not r or r['value'] != r['after']:
        raise ValueError('Wartość zmieniła się od zapisu.')
    if store.db.execute("SELECT 1 FROM dl_effect WHERE target=? AND id>? AND status='Zapisano'", (r['target'], effect_id)).fetchone():
        raise ValueError('Najpierw cofnij nowszą zmianę tego pola.')
    cfg = json.loads(r['config'])
    if r['kind'] == 'Excel':
        b = cfg['binding']
        _, cfg['binding'] = apply_cell(b, r['before'], b['hash'], journal(store, r['target'], r['event'], 'undo', r['after'], r['before']))
    elif r['kind']=='Szkic poczty':
        latest = maildesk.manual_edit(store, p, cfg['sid'], cfg['account'])
        if not latest or latest[1] != r['after']:
            raise ValueError('Szkic zmienił się od zapisu.')
    if 'prior_match' in cfg:
        cfg['match'] = cfg.pop('prior_match')
    with store.db:
        if r['kind'] == 'Szkic poczty':
            maildesk.write_thread_edit(store, p, cfg['sid'], cfg['account'], r['before'])
        store.db.execute('UPDATE dl_target SET value=?,config=? WHERE id=?', (r['before'], json.dumps(cfg), r['target']))
        store.db.execute('UPDATE dl_effect SET status=? WHERE id=?', ('Cofnięto', effect_id))
        store.db.execute('DELETE FROM dl_pending WHERE target=?', (r['target'],))
