"""Public regression cases. Uses only synthetic data and bundled resources."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from zipfile import ZipFile
from PySide6.QtWidgets import QApplication,QWidget
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from openpyxl import load_workbook
from wallfice.ui import word_icons,tool_catalog,launchpad,dom
from wallfice.office import guard,operator,desk_commands,catalog,sync,quick
from wallfice.sheets.book import Book,blank_bytes,user_value
from wallfice.sheets.workspace import Draft
from wallfice.storage.workspace import Workspace

PROMPT='Przygotuj kosztorys remontu w Excelu z podsumowaniem wydatków'
OFFER='Stwórz profesjonalną ofertę handlową, zapisz ją jako DOCX i PDF oraz przygotuj szkic maila'


class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def test_icon_inventory_and_decoder(self):
        from wallfice.ui.icons import RESOURCES,icon
        self.assertFalse(icon('brand').pixmap(32,32).isNull())
        self.assertFalse(QImage(str(RESOURCES/'wallfice-logo.png')).isNull())
        names={p.stem for p in word_icons.ROOT.glob('*.png')}
        expected=set(word_icons.LABELS.values())
        expected.update(tool_catalog.metadata(k)[1] for k in launchpad.ALL)
        expected.update(e[2] for e in launchpad.ESSENTIALS)
        expected.update(e[1] for e in dom.TABS)
        self.assertIn('Clock',names)
        self.assertFalse(expected-names,expected-names)
        self.assertEqual(set(tool_catalog.EXTRA_ICONS),set(launchpad.ALL)-set(launchpad.TOOLS)-set(tool_catalog.PROJECT_TOOLS))
        with self.assertNoLogs(word_icons.__name__,level='WARNING'):
            word_icons.glyph.cache_clear()
            for name in sorted(names):
                im=QImage(str(word_icons.ROOT/(name+'.png')))
                self.assertFalse(im.isNull(),name)
                self.assertTrue(im.hasAlphaChannel(),name)
                mask=word_icons.glyph(name).pixmap(24,24).toImage()
                self.assertTrue(any(mask.pixelColor(x,y).alpha() for x in range(mask.width()) for y in range(mask.height())),name)

    def test_fallback_is_visible_logged_and_recoverable(self):
        word_icons.glyph.cache_clear()
        self.addCleanup(word_icons.glyph.cache_clear)
        (self.root/'Clock.png').write_bytes(b'bad')
        with patch.object(word_icons,'ROOT',self.root):
            for name in ('Clock','Missing','../outside'):
                with self.assertLogs(word_icons.__name__,level='WARNING'):
                    image=word_icons.glyph(name).pixmap(32,32).toImage()
                    self.assertFalse(image.isNull())
                    self.assertTrue(any(image.pixelColor(x,y).alpha() for x in range(32) for y in range(32)))

    def test_catalog_filters_keyboard_and_dispatch(self):
        start=QWidget()
        start.run=Mock()
        cat=tool_catalog.Catalog(start)
        start.resize(1200,470)
        start.show()
        cat.setStyleSheet(dom.STYLE)
        cat.resize(470,420)
        cat.show()
        QTest.qWait(50)
        self.assertEqual(cat.columns,1)
        self.assertEqual(set(cat.buttons),set(launchpad.ALL))
        for i,(_,keys) in enumerate(tool_catalog.groups_for(launchpad.ALL),1):
            cat.category.setCurrentIndex(i)
            self.assertEqual(cat.visible_keys,list(keys))
            for k in keys:
                start.run.reset_mock()
                b=cat.buttons[k]
                self.assertFalse(b.isHidden())
                self.assertFalse(b.icon().isNull())
                b.click()
                start.run.assert_called_once_with(k)
        cat.category.setCurrentIndex(0)
        cat.search.setText('czekam na odpowiedz')
        self.assertEqual(cat.visible_keys,['project_waiting'])
        start.run.reset_mock()
        cat.search.returnPressed.emit()
        start.run.assert_called_once_with('project_waiting')
        cat.search.clear()
        cat.resize(1180,420)
        QTest.qWait(60)
        self.assertEqual(cat.columns,2)
        self.assertEqual(cat.scroll.horizontalScrollBar().maximum(),0)
        cat.hide()

    def test_model_plan_cannot_add_steps_or_fake_output(self):
        model=Mock()
        model.ask.return_value={'steps':['summary','send','event','remove']}
        self.assertEqual(operator.steps(PROMPT,model),['estimate'])
        self.assertEqual(operator.steps(OFFER,model),['bundle'])
        with self.assertRaises(ValueError):
            operator.request(OFFER,'bundle')
        self.assertEqual(operator.steps('Anuluj kosztorys',model),[])
        for request in ['Nie zmniejszaj fotki','Nie, zmniejsz fotkę','Anuluj zmniejszanie fotki']:
            fake=Mock()
            fake.input.text.return_value=request
            with patch.object(launchpad,'notice') as notice:
                launchpad.Start.go(fake)
                notice.assert_called_once()
                fake.run.assert_not_called()

    def test_estimate_reopen_permission_revocation_and_cancel(self):
        store=Workspace(self.root/'dane')
        self.addCleanup(store.db.close)
        project=store.new_project('Pracownia')
        folder=self.root/'oferty'
        folder.mkdir()
        source=catalog.subscribe(store.db,project,'folder',str(folder))
        (folder/'Oferta remontu.txt').write_text('Robocizna\nMalowanie: 40 m² × 35 zł/m² netto\nMateriały\nFarba: 7 l × 35 zł/l netto\n',encoding='utf8')
        cfg=store.db.execute('SELECT * FROM office_inputs WHERE id=?',(source,)).fetchone()
        while sync.folders(store,cfg,lambda:False,lambda msg:None):
            continue
        request=operator.request(PROMPT,'estimate')
        with self.assertRaises(InterruptedError):
            desk_commands.create(store,project,request,lambda:True)
        kind,ident=desk_commands.create(store,project,request)
        self.assertEqual(kind,'xlsx')
        draft=Draft.open(store,project,ident)
        dest=self.root/'Kosztorys Łódź.xlsx'
        draft.book.export(dest)
        x=load_workbook(dest,data_only=True)
        self.assertEqual(x['Podsumowanie']['F5'].value,1645)
        for sheet in x:
            self.assertTrue(sheet.sheet_properties.pageSetUpPr.fitToPage)
            self.assertEqual(sheet.page_setup.fitToWidth,1)
            self.assertEqual(sheet.page_setup.fitToHeight,0)
            self.assertEqual(sheet.page_setup.orientation,'landscape')
        self.assertTrue(x['Materiały']['L5'].alignment.wrap_text)
        x.close()
        with store.db:
            store.db.execute('INSERT INTO output_rights VALUES(?,?,0)',(project,source))
            store.db.execute('INSERT INTO hub_rights VALUES(?,?,0)',(project,source))
        with self.assertRaises(ValueError):
            desk_commands.create(store,project,request)
        with self.assertRaises(ValueError):
            guard.check_draft(store,project,kind,ident)
        self.assertEqual(store.db.execute('SELECT count(*) FROM sheet_drafts').fetchone()[0],1)

    def test_zip_interruption_and_collisions(self):
        data=self.root/'Łódź.txt'
        data.write_bytes(b'a'*2100000)
        output=self.root/'test.zip'
        with self.assertRaises(InterruptedError):
            quick.pack([data],output,cancel=Mock(side_effect=[False,False,True]))
        self.assertFalse(output.exists())
        quick.pack([data],output)
        with self.assertRaises(FileExistsError):
            quick.pack([data],output)
        with self.assertRaises(InterruptedError):
            quick.unpack(output,self.root/'dest',False,Mock(side_effect=[False,False,True]))
        self.assertFalse((self.root/'dest').exists())
        self.assertEqual(quick.unpack(output,self.root/'dest',False),1)
        self.assertEqual((self.root/'dest'/data.name).read_bytes(),data.read_bytes())

    def test_ambiguous_xlsx_rejected_without_overwrite(self):
        buf=BytesIO(blank_bytes())
        with ZipFile(buf,'a') as z,self.assertWarns(UserWarning):
            z.writestr('xl/workbook.xml',z.read('xl/workbook.xml'))
        with self.assertRaisesRegex(ValueError,'powtórzone'):
            Book(buf.getvalue())

    def test_future_database_is_not_modified(self):
        import sqlite3
        f=self.root/'workspace.sqlite'
        db=sqlite3.connect(f)
        db.executescript('CREATE TABLE future(data TEXT); PRAGMA user_version=999;')
        db.close()
        before=f.read_bytes()
        with self.assertRaisesRegex(ValueError,'nowszej'):
            Workspace(self.root)
        self.assertEqual(f.read_bytes(),before)
        self.assertFalse((self.root/'workspace.sqlite-wal').exists())

    def test_synthetic_schema_10_preserves_sheet(self):
        store=Workspace(self.root)
        p=store.new_project('Pracownia')
        draft=Draft.create(store,p,'Ceny',blank_bytes())
        ident=draft.id
        store.db.executescript('DROP TABLE sort_settings; DROP TABLE sort_moves; PRAGMA user_version=10;')
        store.db.close()
        for _ in range(2):
            store=Workspace(self.root)
            try:
                self.assertEqual(store.db.execute('PRAGMA user_version').fetchone()[0],11)
                self.assertEqual(Draft.open(store,p,ident).title,'Ceny')
                self.assertEqual(store.db.execute('SELECT count(*) FROM sort_moves').fetchone()[0],0)
                self.assertEqual(store.db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            finally:
                store.db.close()

    def test_macro_extension_mismatch_prompts_before_write(self):
        from wallfice.ui import sheet_save
        for macro,suffix in [(True,'.xlsx'),(False,'.xlsm')]:
            file=self.root/('Faktura'+suffix)
            file.write_bytes(b'original')
            e=Mock()
            e.draft.title='Faktura'
            e.book.macro=macro
            with patch.object(sheet_save,'target',return_value={'path':str(file)}),patch.object(
                    sheet_save.QFileDialog,'getSaveFileName',return_value=('','')) as ask:
                self.assertFalse(sheet_save.save(e))
                self.assertTrue(ask.call_args.args[2].endswith('.xlsm' if macro else '.xlsx'))
                e.book.export.assert_not_called()
            self.assertEqual(file.read_bytes(),b'original')

    def test_disk_full_does_not_replace_workbook(self):
        b=Book(blank_bytes())
        s=next(iter(b.sheets))
        b.set_cells({(s,'B2'):user_value('3,5'),(s,'E4'):user_value('12'),(s,'F4'):user_value('=E4*$B$2')})
        out=self.root/'Próba.xlsx'
        b.export(out)
        old=out.read_bytes()
        self.assertEqual(Book(old).value(s,'F4'),42)
        b.set_cells({(s,'E4'):user_value('10')})
        self.assertEqual(b.value(s,'F4'),35)
        with patch('wallfice.sheets.book.os.replace',side_effect=OSError(28,'Brak miejsca')),self.assertRaises(OSError):
            b.export(out)
        self.assertEqual(out.read_bytes(),old)
        self.assertEqual(list(self.root.iterdir()),[out])


if __name__=='__main__':
    unittest.main(verbosity=2)
