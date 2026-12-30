"""Autosave only the work areas that have actually been opened, scoped to a project."""
import json
from wallfice.office import hub

FIELDS = {1:('source','output'),2:('form','form_title','form_author','form_recipient'),3:('atext','atitle','apath')}


def snapshot(h,index):
    return {name:(widget.toPlainText() if hasattr(widget,'toPlainText') else widget.text())
            for name in FIELDS[index] if (widget:=vars(h).get(name)) is not None}


def restore(h,index):
    if index not in FIELDS:return
    values=json.loads(hub.get(h.w.store,h.w.project,'text_area_'+str(index),'{}'))
    for name in FIELDS[index]:
        widget=vars(h).get(name)
        if widget is None:continue
        value=values.get(name,'')
        if hasattr(widget,'setPlainText'):
            widget.setPlainText(value)
            widget.document().setModified(bool(value))
        else:widget.setText(value)
    h.text_state[index]=snapshot(h,index)


def save(h):
    for index,old in list(h.text_state.items()):
        current=snapshot(h,index)
        if current==old:continue
        if h.w.store.db.in_transaction:raise ValueError("Trwa zapis innych danych.")
        hub.put(h.w.store,h.text_project,'text_area_'+str(index),json.dumps(current,ensure_ascii=False))
        h.text_state[index]=current


def flush(h):
    try:
        save(h)
        return True
    except Exception as exc:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.warning(h,'Nie zapisano tekstu',str(exc))
        return False
