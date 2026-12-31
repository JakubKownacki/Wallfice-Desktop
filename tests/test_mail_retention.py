"""Destructive cases run only on a temporary fake profile."""
from pathlib import Path
from email.message import EmailMessage
from unittest.mock import patch
from tempfile import TemporaryDirectory
import unittest
from PySide6.QtWidgets import QApplication
from wallfice.storage.workspace import Workspace
from wallfice.office import catalog, inbox, mail_retention as keep

app=QApplication.instance() or QApplication([])

class Copies(unittest.TestCase):
    def setUp(self):
        env=TemporaryDirectory()
        self.addCleanup(env.cleanup)
        self.root=Path(env.name)
        self.store=Workspace(self.root/'home')
        self.addCleanup(lambda:self.store.db.close())
        self.p=self.store.new_project('Pracownia')
        self.q=self.store.new_project('Pracownia 2')
        self.db=self.store.db
        self.i=catalog.subscribe(self.db,self.p,'google','a@example.test',b'demo')
        self.sid,self.file=self.mail(self.p,self.i,'Orzechowa')
    def mail(self,p,i,name,managed=True):
        m=EmailMessage()
        m['Subject']=name
        m['From']='firma@example.test'
        m.set_content('Fioletowy tramwaj '+name)
        source=self.root/(name+'.eml')
        source.write_bytes(m.as_bytes())
        _,sid=self.store.import_path(p,source,managed=managed)
        catalog.attach(self.db,i,str(sid),'test',sid)
        return sid,self.store.files/(self.store.source(sid)['hash']+'.eml')
    def inspect(self):
        return keep.inspect(self.store,self.p,self.i)
    def test_detach_then_purge(self):
        self.assertEqual(self.inspect().bytes,self.file.stat().st_size)
        self.assertTrue(self.db.execute("select 1 from memory_text where memory_text match 'Orzechowa'").fetchall())
        with self.db:
            self.db.execute("insert into desk_notes values(?,1,1,1,'[]')",(self.sid,))
            self.db.execute("insert into desk_replies values(?,?,?,'s','Moje słowa','[]','','',1,1)",(self.p,self.sid,self.i))
        inbox.save_reply_state(self.store,self.p,self.sid,'',dict(body='Poprawione',selected=[]))
        keep.apply(self.store,self.inspect(),erase=False)
        self.assertTrue(self.file.exists())
        self.assertFalse(self.db.execute('select * from office_inputs').fetchall())
        self.assertTrue(self.inspect().detached)
        self.assertEqual(keep.apply(self.store,self.inspect(),erase=True),0)
        self.assertFalse(self.file.exists())
        self.assertTrue((self.root/'Orzechowa.eml').exists())
        self.assertFalse(self.db.execute('select * from desk_notes').fetchall())
        self.assertFalse(self.db.execute("select 1 from memory_text where memory_text match 'Orzechowa'").fetchall())
        self.assertFalse(self.db.execute('select * from office_pages').fetchall())
        self.assertIsNone(self.store.source(self.sid))
        self.db.close()
        self.store=Workspace(self.root/'home')
        self.db=self.store.db
        self.assertEqual(set(keep.drafts(self.store,self.p)),{'Moje słowa','Poprawione'})
        self.assertFalse(keep.drafts(self.store,self.q))
        j=catalog.subscribe(self.db,self.p,'gmail','b@example.test')
        other,_=self.mail(self.p,j,'Jabłko')
        self.assertGreater(other,self.sid)
        self.assertEqual(self.db.execute('pragma integrity_check').fetchone()[0],'ok')
    def test_shared_blob(self):
        j=catalog.subscribe(self.db,self.q,'gmail','b@example.test')
        other,_=self.mail(self.q,j,'Orzechowa')
        self.assertEqual(self.inspect().bytes,0)
        keep.apply(self.store,self.inspect(),erase=True)
        self.assertIsNone(self.store.source(self.sid))
        self.assertTrue(self.store.source(other))
        self.assertTrue(self.file.exists())
        self.assertTrue(inbox.messages(self.store,self.q))
    def test_protect_manual_and_other_accounts(self):
        j=catalog.subscribe(self.db,self.p,'gmail','b@example.test')
        self.mail(self.p,j,'Orzechowa')
        other,manual=self.mail(self.p,self.i,'Własna',False)
        self.assertEqual(self.inspect().protected,2)
        keep.apply(self.store,self.inspect(),erase=True)
        self.assertTrue(self.file.exists() and manual.exists())
        self.assertTrue(self.store.source(other))
        self.assertEqual(len(inbox.messages(self.store,self.p)),2)
    def test_stale_preview_and_project(self):
        with self.assertRaises(ValueError):keep.inspect(self.store,self.q,self.i)
        preview=self.inspect()
        self.mail(self.p,self.i,'Nowa')
        with self.assertRaises(ValueError):keep.apply(self.store,preview,erase=True)
        self.assertEqual(len(self.store.sources(self.p)),2)
    def test_locked_file_retry(self):
        with patch.object(Path,'unlink',side_effect=PermissionError()):
            self.assertEqual(keep.apply(self.store,self.inspect(),erase=True),1)
        self.assertTrue(self.file.exists())
        self.assertEqual(keep.cleanup(self.store,self.p),0)
        self.assertFalse(self.file.exists())
    def test_rollback(self):
        with self.db:
            self.db.execute("create trigger fail_delete before delete on sources begin select raise(abort,'test'); end")
        import sqlite3
        with self.assertRaises(sqlite3.DatabaseError):keep.apply(self.store,self.inspect(),erase=True)
        self.assertTrue(self.file.exists())
        self.assertFalse(self.inspect().detached)
        self.assertTrue(inbox.messages(self.store,self.p))
    def test_offline(self):
        from wallfice.ui.office import SyncJob
        with patch('wallfice.office.guard.offline',True),patch('wallfice.office.google_mail.synchronize') as api,patch('wallfice.office.sync.gmail') as imap:
            job=SyncJob(self.store.home,{},None)
            job.run()
            self.assertFalse(job.error,job.error)
            api.assert_not_called()
            imap.assert_not_called()
    def test_changed_blob(self):
        self.file.write_bytes(b'changed')
        self.assertEqual(keep.apply(self.store,self.inspect(),erase=True),1)
        self.assertEqual(self.file.read_bytes(),b'changed')
    def test_buttons_cancel_then_detach(self):
        from wallfice.ui.office import Connections
        from types import SimpleNamespace
        from PySide6.QtWidgets import QWidget,QMessageBox
        from PySide6.QtCore import QTimer
        win=QWidget()
        win.store=self.store
        win.project=self.p
        office=SimpleNamespace(w=win,job=None,sessions={self.i:'test'})
        view=Connections(office)
        view.show()
        app.processEvents()
        self.assertTrue(view.remove_btn.isEnabled())
        view.freeze.click()
        self.assertEqual(view.freeze.text(),'Wznów synchronizację')
        def choose(confirm):
            dialog=app.activeModalWidget()
            if isinstance(dialog,QMessageBox):
                btn=next(b for b in dialog.buttons() if b.text()==confirm)
                btn.click()
        QTimer.singleShot(40,lambda:choose('Anuluj'))
        view.remove_btn.click()
        self.assertTrue(self.file.exists() and self.i in office.sessions)
        QTimer.singleShot(40,lambda:choose('Odłącz konto'))
        view.detach_btn.click()
        self.assertTrue(self.file.exists() and self.i not in office.sessions)
        self.assertTrue(view.remove_btn.isEnabled() and not view.freeze.isEnabled())
        QTimer.singleShot(40,lambda:choose('Usuń kopie'))
        view.remove_btn.click()
        self.assertEqual(view.table.rowCount(),0)
        self.assertFalse(self.file.exists())
        view.close()
        win.close()

if __name__=='__main__':unittest.main()
