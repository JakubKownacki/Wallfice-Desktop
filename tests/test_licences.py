from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from wallfice.domain.licences import explicit_dates
from wallfice.readers.files import read_bytes
from wallfice.storage.workspace import Workspace


class LicenceTests(TestCase):
    def test_expiry_and_advance_reminder_keep_evidence_and_deduplicate(self):
        with TemporaryDirectory() as folder:
            store = Workspace(Path(folder))
            project = store.new_project("Biuro")
            doc = read_bytes("Licencja.txt", "Licencja ważna do: 03.01.2027".encode())
            store.ingest(project, doc)
            store.ingest(project, doc)
            rows = store.reminders(project)
            self.assertEqual([r["day"] for r in rows], ["2026-12-27", "2027-01-03"])
            self.assertEqual(rows[1]["quote"], "Licencja ważna do: 03.01.2027")
            store.remove_reminder(project, rows[1]["id"])
            self.assertEqual(len(store.reminders(project)), 1)
            store.db.close()

    def test_renewal_date(self):
        values = list(
            explicit_dates(
                [
                    {
                        "label": "Akapit 2",
                        "text": "Termin odnowienia licencji | 2027-02-01",
                    }
                ]
            )
        )
        self.assertEqual(str(values[0][1]), "2027-02-01")
        self.assertEqual(values[0][0], "Odnowienie licencji")

    def test_ignores_conflicts_invalid_dates_and_other_deadlines(self):
        lines = [
            "Licencja ważna do 30.02.2027",
            "Licencja ważna do 05.01.2028",
            "Licencja ważna do 05.01.2027",
            "Czy licencja wygasa 01.01.2027?",
            "Termin płatności: 02.03.2027",
        ]
        self.assertEqual(
            list(explicit_dates([{"label": "Strona 1", "text": "\n".join(lines)}])), []
        )
