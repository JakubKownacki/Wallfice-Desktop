"""Guided entry, real document exports and explicit acceptance of model proposals."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QWidget, QLineEdit, QDialog
from pptx import Presentation
from pypdf import PdfReader

from wallfice.storage.workspace import Workspace
from wallfice.ui import atelier, site_studio, easy_start as easy, tool_commands
from wallfice.ui.launchpad import ALL


class StartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        s=self.s=QWidget()
        s.h=SimpleNamespace(w=s)
        s.project=1
        s.store=Workspace(self.root/'home')
        self.addCleanup(s.store.db.close)
        s.windows={}
        s.paths=[]
        s.input=QLineEdit(s)
        s.input.setMaxLength(2000)
        self.addCleanup(s.deleteLater)

    def test_small_creators_keep_export(self):
        from PySide6.QtWidgets import QPushButton
        for window, action in ((site_studio.Studio(self.s),'Zapisz ZIP'),
                               (atelier.Studio(self.s,False),'Zapisz PPTX'),
                               (atelier.Studio(self.s,True),'Zapisz PDF')):
            with self.subTest(action=action):
                if isinstance(window,atelier.Studio):
                    self.assertIsNone(window.output)
                    window.begin(False,values={'name':'Tytuł'})
                window.show()
                for width,height in [(683,384),(1092,614),(1366,768),(683,384)]:
                    window.resize(width,height)
                    self.app.processEvents()
                    self.assertLessEqual(window.width(),width)
                    self.assertLessEqual(window.height(),height)
                    save=next(b for b in window.findChildren(QPushButton) if b.text()==action)
                    self.assertTrue(save.isVisible())
                    self.assertTrue(window.rect().contains(save.mapTo(window,save.rect().bottomRight())))
                    self.assertGreaterEqual(save.width(),save.fontMetrics().horizontalAdvance(action))
                window.hide()

    def test_click_target_stays_put_during_press(self):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QFocusEvent
        from wallfice.ui.tool_catalog import Catalog
        catalog=Catalog(self.s)
        button=catalog.buttons['scan']
        with patch.object(catalog.scroll,'ensureWidgetVisible') as reveal:
            catalog.eventFilter(button,QFocusEvent(QEvent.FocusIn,Qt.MouseFocusReason))
            reveal.assert_not_called()
            catalog.eventFilter(button,QFocusEvent(QEvent.FocusIn,Qt.TabFocusReason))
            reveal.assert_called_once_with(button,2,2)

    def test_entire_guide(self):
        guide=easy.Guide(self.s)
        self.assertEqual(len(guide.keys),119)
        self.assertEqual(set(guide.keys),set(ALL))
        for index,key in enumerate(guide.keys):
            guide.list.setCurrentRow(index)
            self.assertTrue(guide.step.text())
            self.assertTrue(guide.needs.text())
            self.assertEqual(tool_commands.resolve(guide.command(),ALL),(key,''))
            if key in easy.INPUT_FIELDS:
                self.assertEqual(guide.text.toPlainText(),'')
                guide.text.setPlainText('Własna treść')
                self.assertTrue(guide.detail())
                self.assertEqual(tool_commands.resolve(guide.command(),ALL)[0],key)
        guide.search.setText('chcę zrobić prezentację')
        self.assertIn('slides',guide.keys)
        guide.search.setText('qzxv123785')
        self.assertFalse(guide.open.isEnabled())
        guide.search.clear()
        guide.list.setCurrentRow(guide.keys.index('cv'))
        self.assertEqual(guide.text.toPlainText(),'Własna treść')
        guide.list.setCurrentRow(guide.keys.index('phone'))
        self.assertFalse(guide.detail())

    def test_direct_and_insert(self):
        def choose():
            dialog=self.app.activeModalWidget()
            dialog.open.click()
        QTimer.singleShot(60,choose)
        with patch.object(tool_commands,'execute') as execute:
            tool_commands.catalog_dialog(self.s,'code')
            execute.assert_called_once_with(self.s,'code','')
        QTimer.singleShot(60,lambda:self.app.activeModalWidget().copy.click())
        with patch.object(tool_commands,'execute') as execute:
            tool_commands.catalog_dialog(self.s,'cv')
            execute.assert_not_called()
        self.assertEqual(self.s.input.text(),'AI: '+ALL['cv'])

    def test_notes_to_real_pptx(self):
        w=atelier.Studio(self.s,False)
        w.source.setPlainText('Woda w mieście\nOgród: Posadź rośliny.\nDeszcz — Zbieraj deszczówkę.')
        w.from_notes()
        self.assertEqual(w.total,3)
        with patch.object(atelier,'save') as save:
            w.export()
        slides=Presentation(BytesIO(save.call_args.args[-1])).slides
        self.assertEqual(len(slides),3)
        self.assertTrue(any('Zbieraj deszczówkę.' in getattr(s,'text','') for s in slides[2].shapes))
        before=w.values()
        w.show_brief()
        w.begin(False)
        self.assertEqual(w.values(),before)
        w.show_brief()
        w.source.setPlainText('Pojedynczy tytuł')
        w.from_notes()
        self.assertEqual(w.values(),before)
        self.assertIn('wierszu',w.hint.text())

    def test_new_existing_entries_and_order(self):
        w=easy.Entries(self.s,'pages','A | Jeden\nB | Dwa')
        w.move(1)
        w.fields[0].setText('Z')
        self.assertEqual(w.items,['B | Dwa','Z | Jeden'])
        w.append()
        w.accept()
        self.assertFalse(w.result())
        w.remove()
        w.accept()
        self.assertEqual(w.result(),QDialog.Accepted)
        row=easy.Entries(self.s,'jobs','')
        for field,value in zip(row.fields,('2021','Grafik','Pracownia')):
            field.setText(value)
        row.body.setPlainText('Przygotowanie publikacji.')
        self.assertEqual(row.items,['2021 | Grafik | Pracownia\nPrzygotowanie publikacji.'])
        cv=atelier.Studio(self.s,True)
        cv.begin(False)
        cv.fill({'name':'Ala Maj','jobs':row.items[0]})
        with patch.object(atelier,'save') as save:
            cv.export()
        self.assertTrue(PdfReader(BytesIO(save.call_args.args[-1])).pages)

    def test_blank_until_created(self):
        w=atelier.Studio(self.s,False)
        self.assertIsNone(w.output)
        self.assertTrue(w.preview_panel.isHidden())
        self.assertFalse(any(w.values().values()))
        w.source.setPlainText('Ogród')
        with self.assertRaisesRegex(ValueError,'Utwórz'):
            w.ready()

    def test_review_only_for_existing_content(self):
        w=atelier.Studio(self.s,False)
        w.source.setPlainText('Ogród')
        proposal={'name':'Ogród','pages':'Miejsce | Wybierz balkon.'}
        with patch('wallfice.ui.dom_tools.ai',side_effect=lambda h,t,job,done:done(proposal)):
            with patch.object(atelier.QDialog,'exec',side_effect=AssertionError('Niepotrzebne pytanie')):
                w.generate()
            self.assertTrue(w.editing)
            self.assertEqual(w.values()['name'],'Ogród')
            self.assertEqual(w.total,2)
            proposal['name']='Drugi'
            QTimer.singleShot(60,lambda:self.app.activeModalWidget().reject())
            w.generate()
            self.assertEqual(w.values()['name'],'Ogród')

    def test_site_review_and_switch_template(self):
        # Manual composition still honours an explicit layout and manual edits.
        from wallfice.office import sites_local as sites
        w=site_studio.Studio(self.s)
        self.s.windows['code']=w
        w.prompt.setText('Strona aplikacji „Nurt” dla fotografów')
        w.designer.initial.setCurrentText('Studio produktu')
        w.palette.setCurrentText('Północ')
        data=sites.plan(w.prompt.text())
        data['answer1']='Aplikacja działa na Androidzie i kosztuje 14 zł.'
        self.assertIn('answer1',sites.review_flags(w.prompt.text(),data))
        with patch.object(site_studio,'confirm',return_value=True):
            w.design()
        w.designer.inputs['intro'].setPlainText('Wybierz zdjęcia i zapisz album.')
        self.assertTrue(w.ensure())
        self.assertFalse(w.designer.canvas.images[0].isNull())
        self.assertIn('class="workbench"',w.files()['index.html'])
        w.designer.another()
        self.assertIn('class="frontpage"',w.files()['index.html'])
        self.assertIn('Wybierz zdjęcia i zapisz album.',w.files()['index.html'])
        self.assertNotIn('Androidzie',w.files()['index.html'])
        self.assertEqual(w.data['brand'],'Nurt')
        w.timer.stop()

    def test_site_design_review_and_zip(self):
        w=site_studio.Studio(self.s)
        self.s.windows['code']=w
        w.prompt.setPlainText('Strona kawiarni „Poranna” z menu, galerią i kontaktem. Jasne kolory, spokojny styl. W ofercie kawa, ciasta i śniadania.')
        original=w.files()
        # Generation now gives an immediate draft with undo. A manual code
        # replacement still needs confirmation and cancel must preserve it.
        w.ai()
        self.assertNotEqual(original,w.files())
        self.assertEqual('Poranna',w.data['brand'])
        w.undo_design()
        self.assertEqual(original,w.files())
        w.prompt.setPlainText('Strona kawiarni „Poranna” z menu, galerią i kontaktem. Jasne kolory, spokojny styl. W ofercie kawa, ciasta i śniadania.')
        w.toggle()
        w.edits['style.css'].appendPlainText('/* moja zmiana */')
        before=w.files()
        with patch.object(site_studio,'confirm',return_value=False) as confirm:
            w.ai()
            confirm.assert_called_once()
        self.assertEqual(before,w.files())
        with patch.object(site_studio,'confirm',return_value=True):
            w.design()
        self.assertEqual(w.designer.tabs.currentIndex(),1)
        self.assertEqual(w.data['brand'],'Poranna')
        self.assertIn('Poranna',w.files()['index.html'])
        with patch.object(site_studio,'save') as save, patch.object(site_studio,'confirm',return_value=True):
            from PySide6.QtCore import QTimer
            from PySide6.QtWidgets import QApplication,QMessageBox
            def approve_checked_copy():
                box=QApplication.activeModalWidget()
                if isinstance(box,QMessageBox) and box.windowTitle()=="Sprawdź przed udostępnieniem":
                    next(b for b in box.buttons() if b.text()=="Zapisz mimo to").click()
            QTimer.singleShot(0,approve_checked_copy)
            w.export()
        with ZipFile(BytesIO(save.call_args.args[-1])) as z:
            self.assertIn(b'Poranna',z.read('index.html'))
        self.assertTrue(w.ensure())
        w.timer.stop()


if __name__=='__main__':
    unittest.main()
