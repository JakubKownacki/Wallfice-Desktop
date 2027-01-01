from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from wallfice.office import guard, studio


class QualityCore(unittest.TestCase):
    def test_bad_lock_does_not_open_profile_or_alarms(self):
        from wallfice.ui import guard as ui
        with tempfile.TemporaryDirectory() as td, patch.object(ui.QMessageBox, "warning") as warn:
            file = Path(td)/"start.lock"
            self.assertTrue(ui.unlock(file.parent))
            for bad in (b"", b"g"*96, b"x"*2048, bytes([255])*96):
                file.write_bytes(bad)
                self.assertFalse(ui.unlock(file.parent))
                self.assertTrue(guard.has_lock(td))
                self.assertEqual(file.read_bytes(), bad)
            self.assertEqual(warn.call_count,4)

    def test_finance_year_boundary(self):
        rows = [dict(period=p,unit=u,basis="brutto",amount=v) for p,u,v in [
            ("2026-12","PLN","15.11"),("2026-12","EUR","19"),("2027-01","PLN","15.13"),
            ("2027-01","PLN","0.01"),("2027-03","PLN","0.07"),("","PLN","1.00")]]
        with patch("wallfice.office.automation.sales_data",return_value=(rows, [])), \
             patch("wallfice.office.automation.costs",return_value=([], ["?"])):
            groups,errors=studio.monthly_summary(None,None)
        self.assertEqual(errors,2)
        self.assertEqual(groups[0][0][5],"—")
        self.assertEqual(groups[1][0][4:],["15.14","+0.03","2"])


def test_removed_verifier_fails_closed_but_intentional_disable_works(tmp_path):
    import pytest
    from wallfice.office import guard
    from wallfice.ui import guard as screen
    path = tmp_path / "start.lock"
    password = 'hasło do testu blokady'
    guard.set_password(tmp_path,password)
    assert guard.check(tmp_path,password)
    record = path.read_bytes()
    path.unlink()
    assert guard.has_lock(tmp_path)
    with pytest.raises(ValueError):
        guard.check(tmp_path,password)
    with patch.object(screen.QMessageBox, "warning") as warn:
        assert not screen.unlock(tmp_path)
        warn.assert_called_once()
    path.write_bytes(record)
    guard.set_password(tmp_path,"")
    assert not guard.has_lock(tmp_path)
    path.write_bytes(record)  # previous version
    with patch.object(screen.QInputDialog,'getText',return_value=(password,True)):
        assert screen.unlock(tmp_path)
    path.unlink()
    assert guard.has_lock(tmp_path)
