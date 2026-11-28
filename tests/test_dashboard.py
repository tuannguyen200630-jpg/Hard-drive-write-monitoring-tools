import csv
from src.core.interfaces import Disk, Sample
from src.core.monitor import Reading
from src.storage.database import Database
from src.ui.dashboard import SessionTotals, export_history


def test_session_reset_does_not_change_history(tmp_path):
    db = Database(tmp_path / 'history.db')
    reading = Reading(Sample(Disk(0, 'serial', 'model', 'SSD', 'C:'), 0, 0), 12, 34, 0, 0)
    totals = SessionTotals()
    assert totals.add(reading) == (12, 34)
    assert totals.add(reading) == (24, 68)
    db.add('serial', '2026-11-29', 24, 68)
    totals.reset()
    assert totals.add(reading) == (12, 34)
    assert db.total('serial') == (24, 68)
    db.close()


def test_csv_all_days_disks_exact_bytes_and_escaped_serial(tmp_path):
    db = Database(tmp_path / 'history.db')
    db.add('ổ,1', '2026-11-28', 2**64, 20)
    db.add('=formula', '2026-11-29', 30, 40)
    path = tmp_path / 'history.csv'
    db.flush()
    assert export_history(db, path) == 2
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.reader(stream))
    assert rows == [['SerialNumber', 'Date', 'ReadBytes', 'WriteBytes', 'TrackedSeconds', 'Model'],
                    ['ổ,1', '2026-11-28', str(2**64), '20', '0', 'ổ,1'],
                    ["'=formula", '2026-11-29', '30', '40', '0', "'=formula"]]
    db.close()
