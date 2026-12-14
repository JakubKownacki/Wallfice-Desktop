from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from docx import Document
from docx.shared import RGBColor
from pypdf import PdfReader
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication,QFileDialog,QInputDialog,QWidget

from wallfice.editors import word,pdf,pdf_review
from wallfice.editors.files import DocumentDraft
from wallfice.office import backup,inbox
from wallfice.sheets.book import blank_bytes
from wallfice.storage.workspace import Workspace
from wallfice.ui.document_editor import WordEditor,PdfEditor
from wallfice.ui import pdf_tools,word_tools,word_desktop
from wallfice.ui.inbox import Inbox


class DocumentWorkflow(unittest.TestCase):
    def setUp(self):
        self.home=TemporaryDirectory()
        self.path=Path(self.home.name)
        self.store=Workspace(self.path/'profil')
        self.p=self.store.new_project('Dokumenty')
        self.app=QApplication.instance() or QApplication([])
        self.w=QWidget()
        self.w.project,self.w.store=self.p,self.store
        self.office=SimpleNamespace(w=self.w)
        self.dialogs=[]

    def tearDown(self):
        for d in reversed(self.dialogs):d.close()
        self.w.close()
        self.store.db.close()
        self.home.cleanup()

    def word(self,doc):
        e=WordEditor(self.w,self.store,self.p,'docx',word.saved(doc),'Oferta')
        self.dialogs.append(e)
        return e

    def test_edit_page_multiparagraph_and_partial_format_roundtrip(self):
        d=Document()
        p=d.add_paragraph()
        p.add_run('Cena ').italic=True
        p.add_run('100 zł').font.color.rgb=RGBColor.from_string('146A55')
        d.add_paragraph('Drugi akapit.')
        d.add_table(1,1).cell(0,0).text='Istniejąca tabela'
        d.add_paragraph('Trzeci akapit')
        e=self.word(d)
        self.assertIn('Drugi akapit',e.edit.toPlainText())
        c=e.edit.textCursor()
        c.setPosition(5)
        c.setPosition(8,QTextCursor.KeepAnchor)
        e.edit.setTextCursor(c)
        e.format_range('bold')
        c=e.edit.textCursor()
        c.movePosition(QTextCursor.End)
        c.insertBlock()
        c.insertText('Termin: piątek')
        e.edit.setTextCursor(c)
        e.commit()
        exported=self.path/'gotowy.docx'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(exported),'')):
            e.export()
        doc=Document(exported)
        self.assertEqual([p.text for p in doc.paragraphs],['Cena 100 zł','Drugi akapit.','Trzeci akapit','Termin: piątek'])
        runs=doc.paragraphs[0].runs
        self.assertTrue(runs[0].italic)
        self.assertTrue(next(r for r in runs if r.text=='100').bold)
        self.assertEqual(str(runs[-1].font.color.rgb),'146A55')
        self.assertEqual(doc.tables[0].cell(0,0).text,'Istniejąca tabela')
        again=DocumentDraft.open(self.store,self.p,'docx',e.draft.id)
        self.assertEqual(Document(BytesIO(again.data)).paragraphs[-1].text,'Termin: piątek')
        e.history(False)
        self.assertEqual(len(Document(BytesIO(e.draft.data)).paragraphs),3)

    def test_native_comment_search_replace_style_and_pdf(self):
        d=Document()
        d.add_paragraph('Cena 😀 za usługę')
        d.add_paragraph('Cena za transport')
        e=self.word(d)
        e.styles.setCurrentIndex(e.styles.findData('Heading 1'))
        e.apply_style()
        self.assertEqual(Document(BytesIO(e.draft.data)).paragraphs[0].style.name,'Heading 1')
        with patch.object(QInputDialog,'getText',side_effect=[('Cena',True),('Kwota',True)]):
            word_tools.search(e,True)
        with patch.object(QInputDialog,'getText',return_value=('usługę',True)):
            word_tools.search(e,False)
        self.assertEqual(e.edit.textCursor().selectedText(),'usługę')
        with patch.object(QInputDialog,'getMultiLineText',return_value=('Potwierdź termin',True)):
            word_tools.add_comment(e)
        doc=Document(BytesIO(e.draft.data))
        self.assertEqual(next(iter(doc.comments)).text,'Potwierdź termin')
        self.assertEqual(doc.paragraphs[1].text,'Kwota za transport')
        out=self.path/'oferta.pdf'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(out),'')):
            word_tools.export_pdf(e)
        text=' '.join(page.extract_text() for page in PdfReader(out).pages).replace('\t',' ')
        self.assertIn('Kwota',text)
        self.assertIn('transport',text)

    def test_word_exchange_parallel_version(self):
        d=Document()
        d.add_paragraph('Oferta')
        e=self.word(d)
        path=self.path/'Oferta.docx'
        with patch.object(word_desktop,'office_executable',return_value=Path('WINWORD.EXE')),patch.object(
                word_desktop.subprocess,'Popen') as launch,patch.object(QFileDialog,'getSaveFileName',return_value=(str(path),'')):
            word_desktop.open_copy(e)
            launch.assert_called_once_with(['WINWORD.EXE',str(path)])
        e.edit.setPlainText('Wersja Wallfice')
        e.commit()
        first=e.draft.id
        external=Document(path)
        external.add_paragraph('Wersja Word')
        external.save(path)
        word_desktop.import_copy(e)
        self.assertNotEqual(e.draft.id,first)
        self.assertEqual(Document(BytesIO(e.draft.data)).paragraphs[1].text,'Wersja Word')
        own=DocumentDraft.open(self.store,self.p,'docx',first)
        self.assertEqual(Document(BytesIO(own.data)).paragraphs[0].text,'Wersja Wallfice')

    def test_pdf_search_selection_zoom_annotation_pages_and_form(self):
        first=pdf.insert_text(pdf.blank(),0,'Cena 145 PLN',25,55,15)
        second=pdf.insert_text(pdf.blank(),0,'Inna cena',40,75,14)
        data=pdf.change_pages(first,0,'append',second)
        e=PdfEditor(self.w,self.store,self.p,'pdf',data,'Ceny')
        self.dialogs.append(e)
        original=e.preview.pixmap().size()
        e.find_text.setText('cena')
        pdf_tools.find(e)
        self.assertEqual(e.find_hit[0],0)
        pdf_tools.find(e)
        self.assertEqual(e.find_hit[0],1)
        pdf_tools.find(e)
        self.assertEqual(e.find_hit[0],0)
        e.zoom.setCurrentIndex(4)
        e.display(0)
        self.assertGreater(e.preview.pixmap().width(),original.width())
        pdf_tools.mark(e)
        page=pdf.reader(e.draft.data).pages[0]
        self.assertEqual(page['/Annots'][0].get_object()['/Subtype'],'/Highlight')
        e.pages('rotate')
        e.find_text.setText('PLN')
        pdf_tools.find(e)
        self.assertTrue(e.preview.outline[0].isValid())
        self.assertTrue(e.preview.pixmap().rect().intersects(e.preview.outline[0].toAlignedRect()))
        path=self.path/'wybrane.pdf'
        with patch.object(QInputDialog,'getText',return_value=('2, 1',True)),patch.object(QFileDialog,'getSaveFileName',return_value=(str(path),'')):
            pdf_tools.extract(e)
        reopened=PdfReader(path)
        self.assertIn('Inna cena',reopened.pages[0].extract_text())
        self.assertEqual(reopened.pages[1].rotation,90)
        self.assertEqual(reopened.pages[1]['/Annots'][0].get_object()['/Subtype'],'/Highlight')
        with self.assertRaises(ValueError):pdf_review.extract(data,'1-3')

    def test_mail_to_docx_and_pdf_duplicates_scope_and_original(self):
        d=Document()
        d.add_paragraph('Oferta 100 zł')
        msg=EmailMessage()
        msg['Subject']='Załączniki do oferty'
        msg['From']='Jan <jan@example.test>'
        msg.set_content('Sprawdź ofertę przed piątkiem.')
        files=[('Oferta.docx',word.saved(d)),('Oferta.pdf',pdf.blank()),('Arkusz.xlsx',blank_bytes()),('Oferta.docx',word.blank())]
        for name,data in files:msg.add_attachment(data,maintype='application',subtype='octet-stream',filename=name)
        path=self.path/'Mail.eml'
        path.write_bytes(msg.as_bytes())
        self.store.import_path(self.p,path)
        sid=inbox.messages(self.store,self.p,'jan')[0][0]
        reader=Inbox(self.office,sid)
        self.dialogs.append(reader)
        self.assertIn('piątkiem',reader.body.toPlainText())
        self.assertEqual(reader.attach.count(),4)
        def receive(e):
            e.edit.setPlainText('Oferta 120 zł')
            e.commit()
            return 0
        with patch.object(WordEditor,'exec',new=receive):
            reader.open_attachment()
        kind,draft=inbox.attachment_draft(self.store,self.p,sid,0)
        self.assertEqual(Document(BytesIO(draft.data)).paragraphs[0].text,'Oferta 120 zł')
        self.assertNotEqual(inbox.attachment_draft(self.store,self.p,sid,3)[1].id,draft.id)
        _,_,items=inbox.read(self.store,self.p,sid)
        self.assertEqual(items[0].data,files[0][1])
        self.assertEqual(inbox.attachment_draft(self.store,self.p,sid,1)[0],'pdf')
        self.assertEqual(inbox.attachment_draft(self.store,self.p,sid,2)[0],'xlsx')
        other=self.store.new_project('Inny')
        with self.assertRaises(ValueError):inbox.attachment_draft(self.store,other,sid,0)
        dest=self.path/'kopia.zip'
        backup.create(self.store,dest)
        restored=Workspace(backup.restore(self.path/'odzyskane',dest))
        try:
            self.assertEqual(inbox.attachment_draft(restored,self.p,sid,0)[1].data,draft.data)
        finally:restored.db.close()

    def test_reply_draft_selected_versions_and_headers(self):
        from email import policy
        from email.parser import BytesParser
        from wallfice.ui.inbox import Reply
        doc=Document()
        doc.add_paragraph('Umowa')
        msg=EmailMessage()
        msg['From']='Jan <jan@example.test>'
        msg['Reply-To']='biuro@example.test'
        msg['Message-ID']='<sprawa@example.test>'
        msg['Subject']='Sprawa 8'
        msg.set_content('Proszę o odpowiedź.')
        msg.add_attachment(word.saved(doc),maintype='application',subtype='octet-stream',filename='Umowa.docx')
        msg.add_attachment(pdf.blank(),maintype='application',subtype='pdf',filename='Dane.pdf')
        path=self.path/'sprawa.eml'
        path.write_bytes(msg.as_bytes())
        self.store.import_path(self.p,path)
        sid=inbox.messages(self.store,self.p)[0][0]
        _,draft=inbox.attachment_draft(self.store,self.p,sid,0)
        doc.add_paragraph('Dodany termin')
        draft.change(word.saved(doc))
        reader=Inbox(self.office,sid)
        self.dialogs.append(reader)
        reply=Reply(reader,sid)
        reply.body.setPlainText('W załączeniu poprawiona umowa.')
        self.assertFalse(any(box.isChecked() for _,box in reply.boxes))
        reply.boxes[0][1].setChecked(True)
        out=self.path/'Odpowiedz.eml'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(out),'')):
            reply.save()
        restored=Reply(reader,sid)
        self.assertEqual(restored.body.toPlainText(),'W załączeniu poprawiona umowa.')
        self.assertTrue(restored.boxes[0][1].isChecked())
        restored.close()
        sent=BytesParser(policy=policy.default).parsebytes(out.read_bytes())
        self.assertEqual(sent['X-Unsent'],'1')
        self.assertEqual((sent['To'],sent['In-Reply-To'],sent['Subject']),('biuro@example.test','<sprawa@example.test>','Re: Sprawa 8'))
        attachments=list(sent.iter_attachments())
        self.assertEqual(len(attachments),1)
        self.assertEqual(attachments[0].get_payload(decode=True),draft.data)
        self.assertIn('poprawiona',sent.get_body().get_content())
        with self.assertRaises(ValueError):inbox.make_reply(self.store,self.p,sid,'x\nBcc: other','','aaa',[])

    def test_pdf_ink_appearance_undo_and_rotation(self):
        from PySide6.QtCore import QEvent,QPointF
        from PySide6.QtGui import QMouseEvent
        data=pdf.change_pages(pdf.blank(),0,'rotate')
        e=PdfEditor(self.w,self.store,self.p,'pdf',data,'Rysunek')
        self.dialogs.append(e)
        before=e.preview.original.toImage()
        e.draw.setChecked(True)
        for typ,p,button,held in [(QEvent.MouseButtonPress,(40,80),Qt.LeftButton,Qt.LeftButton),
                                  (QEvent.MouseMove,(80,100),Qt.NoButton,Qt.LeftButton),
                                  (QEvent.MouseButtonRelease,(110,80),Qt.LeftButton,Qt.NoButton)]:
            pos=QPointF(*p)
            QApplication.sendEvent(e.preview,QMouseEvent(typ,pos,pos,button,held,Qt.NoModifier))
        page=pdf.reader(e.draft.data).pages[0]
        mark=page['/Annots'][0].get_object()
        self.assertEqual(mark['/Subtype'],'/Ink')
        self.assertEqual(len(mark['/InkList'][0]),6)
        self.assertIn('/N',mark['/AP'])
        self.assertNotEqual(before,e.preview.original.toImage())
        e.history(False)
        self.assertEqual(before,e.preview.original.toImage())

    def test_edit_merged_table_in_grid_and_preserve_cell_format(self):
        d=Document()
        d.add_paragraph('Przed tabelą')
        table=d.add_table(2,3)
        table.cell(0,0).merge(table.cell(0,1)).text='Pozycje'
        p=table.cell(1,1).paragraphs[0]
        p.add_run('Cena ').bold=True
        p.add_run('17')
        e=self.word(d)
        e.views.setCurrentIndex(2)
        grid=e.table_grid
        self.assertEqual(grid.columnSpan(0,0),2)
        grid.item(1,1).setText('Cena 200')
        self.assertEqual(Document(BytesIO(e.draft.data)).tables[0].cell(1,1).text,'Cena 200')
        self.assertTrue(Document(BytesIO(e.draft.data)).tables[0].cell(1,1).paragraphs[0].runs[0].bold)
        e.history(False)
        self.assertEqual(e.table_grid.item(1,1).text(),'Cena 17')
