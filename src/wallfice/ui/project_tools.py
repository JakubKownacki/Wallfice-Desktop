"""Bridge the complete Home catalog to existing project tools.

No new permission, network access, execution mechanism or data store is added.
"""
from .dom_widgets import notice
from .tool_catalog import PROJECT_TOOLS

def run(start,key,text=''):
    if key not in PROJECT_TOOLS:raise ValueError('Nieznane narzędzie projektu.')
    h=start.h;w=h.w;o=w.office
    if key=='project_question':
        if start.paths:
            raise ValueError('Dodane pliki pozostają na pulpicie. Dodaj je jawnie do projektu przed zadaniem pytania o ich treść lub wybierz narzędzie dla tych plików.')
        from PySide6.QtWidgets import QInputDialog
        if not text.strip():
            text,ok=QInputDialog.getMultiLineText(h,'Zapytaj AI o projekt','Polecenie lub pytanie')
            if not ok or not text.strip():return
        o.prompt.setText(text.strip())
        return o.execute()
    if key=='project_plan':
        from .operator import planner
        return planner(o,text)
    if key=='project_rules':
        from .operator import rules
        return rules(o,text)
    if key=='project_memory':return o.open_memory(text)
    if key=='project_mail':return o.open_desk()
    if key=='project_connections':return o.connections()
    if key=='project_folder':return o.simple.folder()
    if key=='project_connect_mail':return o.simple.connect_mail()
    if key=='project_library':
        from .daily import library
        return library(o.simple)
    if key=='project_manage':return w.projects_dialog()
    if key=='project_calendar':return w.calendar_dialog()
    if key=='project_resume':
        from .resume import desk
        return desk(w)
    if key=='project_cases':return o.open_cases()
    if key=='project_delivery':return o.open_delivery()
    if key=='project_changes':return o.open_changes()
    if key=='project_automation':return o.open_automation()
    if key=='project_roster':return o.open_automation(2)
    if key=='project_studio':
        from .studio import tools
        return tools(o)
    if key=='project_clients':
        from .relationships import clients
        return clients(o)
    if key=='project_offers':
        from .relationships import reprice
        return reprice(o)
    if key=='project_finance':
        from .daily import yearly
        return yearly(o)
    if key=='project_orders':
        from .cart import orders
        return orders(w)
    if key=='project_quote':return o.simple.offer_wizard()
    if key=='project_estimate':
        h.change(False,False)
        return o.simple.launch('estimate')
    if key=='project_compare':
        from .comparison import compare
        h.change(False,False)
        return compare(w,text or 'Porównaj te oferty')
    if key=='project_result':return w.comparison_report()
    if key in ('project_reports','project_team'):
        from . import workflows
        if key=='project_reports':return workflows.Reports(o).exec()
        return workflows.checked_call(o,lambda:workflows.Board(o).exec())
    if key=='project_waiting':
        from wallfice.office import work
        return o.result(work.waiting_result(w.store,w.project))
    if key=='project_backup':return o.backup()
    if key=='project_restore':return o.restore_backup()
    if key=='project_profile':return o.profile()
    if key=='project_privacy':
        from .daily import privacy
        result=privacy(o)
        h.select(h.tabs.currentIndex())
        return result
    if key=='project_update':return o.update_release()
    if key=='project_help':return o.simple.launch('help')
    if key=='project_sort':return o.simple.launch('sort')
    if key=='project_setup':
        h.change(False,False)
        w.views.setCurrentWidget(o)
        return o.first_run.reopen()
    if key=='project_text_size':
        from PySide6.QtWidgets import QInputDialog
        selected,ok=QInputDialog.getItem(h,'Rozmiar tekstu','Wybierz zmianę',['Powiększ tekst','Pomniejsz tekst'],0,False)
        if ok:return w.scale_text(10 if selected=='Powiększ tekst' else -10)
        return
    raise ValueError('Narzędzie projektu nie ma obsługi: '+key)
