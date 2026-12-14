"""Keep release profiles clean and keep console launchers out of the installer."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from wallfice.__main__ import open_workspace

class Release(unittest.TestCase):
    def test_new_profile_and_existing_project(self):
        with TemporaryDirectory() as folder:
            store = open_workspace(folder)
            self.assertEqual(store.projects(), [])
            p = store.new_project("Moje dokumenty")
            store.remind(p, "Termin", "2027-01-03")
            store.db.close()
            store = open_workspace(folder)
            try:
                self.assertEqual([r["name"] for r in store.projects()], ["Moje dokumenty"])
                self.assertEqual(store.sources(p), [])
                self.assertEqual([r["title"] for r in store.reminders(p)], ["Termin"])
            finally:
                store.db.close()

    def test_installer_rejects_console_or_invalid_launcher(self):
        spec = spec_from_file_location("installer",Path(__file__).resolve().parents[1]/"scripts/windows/build_installer.py")
        builder = module_from_spec(spec)
        spec.loader.exec_module(builder)
        data = bytearray(256)
        data[:2] = b"MZ"
        struct.pack_into("<I",data,60,64)
        data[64:68] = b"PE\0\0"
        struct.pack_into("<H",data,68,0x8664)
        struct.pack_into("<H",data,88,0x20b)
        with TemporaryDirectory() as folder:
            path = Path(folder)/"Wallfice.exe"
            for subsystem in (2,3):
                struct.pack_into("<H",data,156,subsystem)
                path.write_bytes(data)
                if subsystem == 2:
                    builder.validate_launcher(path)
                else:
                    with self.assertRaises(ValueError):
                        builder.validate_launcher(path)
            path.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                builder.validate_launcher(path)
