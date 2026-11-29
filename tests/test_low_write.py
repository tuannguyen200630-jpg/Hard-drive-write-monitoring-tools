import ctypes as c
import sqlite3
import struct
from datetime import datetime
from types import SimpleNamespace
import pytest
from src.storage.database import Database
from src.core.win32_disk import WindowsDiskProvider, Performance, IOCTL_DISK_PERFORMANCE, IOCTL_STORAGE_QUERY_PROPERTY
from src.core.interfaces import Disk, Sample
from src.ui.runtime import Runtime


class FakeAPI:
    def __init__(self):
        self.opens = []
        self.closes = []
        self.ioctls = []
        self.fail = False
        self.bytes = 100

    def CreateFileW(self, *args):
        self.opens.append(args)
        return len(self.opens)

    def CloseHandle(self, handle):
        self.closes.append(handle)
        return True

    def DeviceIoControl(self, handle, code, inp, in_size, out, out_size, count, overlap):
        self.ioctls.append(code)
        if code == IOCTL_DISK_PERFORMANCE:
            if self.fail:
                return False
            out._obj.read = self.bytes
            out._obj.write = self.bytes * 2
            count._obj.value = c.sizeof(Performance)
        elif in_size == 560:
            raw = bytearray(560)
            struct.pack_into('<12I', raw, 0, 48, 48, 3, 2, 2, 0, 40, 512, 0, 0, 0, 0)
            raw[80:96] = (2**80).to_bytes(16, 'little')
            raw[96:112] = (123).to_bytes(16, 'little')
            c.memmove(out, bytes(raw), 560)
            count._obj.value = 560
        else:
            count._obj.value = 36
        return True


def provider(api, clock=lambda: 0):
    rows = [dict(index=0, serial='serial', model='model', kind='NVMe', volumes='C:')]
    return WindowsDiskProvider(api=api, inventory=lambda: rows, clock=clock)


def test_poll_only_performance_cached_handles_and_fixed_abi():
    assert c.sizeof(Performance) == 88
    assert Performance.query_time.offset == 56
    api = FakeAPI()
    p = provider(api)
    p.refresh()
    assert api.opens[0][1] == 0  # No GENERIC_READ / admin access request.
    api.ioctls.clear()
    p._inventory = lambda: pytest.fail('metadata called in hot loop')
    for _ in range(100):
        assert p.sample()[0].read == 100
    assert api.ioctls == [IOCTL_DISK_PERFORMANCE] * 100
    assert len(api.opens) == 1 and api.closes == []
    p.close()
    p.close()
    assert api.closes == [1]


def test_failed_disk_not_retried_until_manual_refresh():
    api = FakeAPI()
    p = provider(api)
    p.refresh()
    api.fail = True
    assert p.sample() == []
    count = len(api.ioctls)
    assert p.sample() == []
    assert len(api.ioctls) == count
    api.fail = False
    p.refresh()
    assert p.sample()
    assert api.closes == []
    p.close()
    assert api.closes == [1, 2]


def test_nvme_health_is_separate_and_throttled():
    clock = [0]
    api = FakeAPI()
    p = provider(api, lambda: clock[0])
    p.refresh()
    api.ioctls.clear()
    p.refresh_health_if_due()
    assert p.health['serial'] == (2**80 * 512000, 123 * 512000)
    for instant in (1, 299, 899):
        clock[0] = instant
        p.refresh_health_if_due()
    assert api.ioctls == [IOCTL_STORAGE_QUERY_PROPERTY]
    clock[0] = 900
    p.refresh_health_if_due()
    assert len(api.ioctls) == 2
    p.close()


def test_ram_only_no_sql_or_file_creation_until_explicit_flush(tmp_path, monkeypatch):
    path = tmp_path / 'new-folder' / 'history.db'
    db = Database(path)
    original_connect = sqlite3.connect
    with monkeypatch.context() as patch:
        patch.setattr(sqlite3, 'connect', lambda *a, **k: pytest.fail('SQL connection during RAM-only sampling'))
        for i in range(4000):
            db.add('a', '2026-11-29', 1, 2, .5, 'Model')
            assert db.total('a', '2026-11-29') == (i + 1, (i + 1) * 2)
        assert db.history()[0]['tracked_seconds'] == 2000
        assert not path.parent.exists()
    assert db.flush()
    with original_connect(path) as connection:
        assert connection.execute('SELECT read,write,tracked_seconds FROM daily').fetchone() == ('4000', '8000', 2000)
    assert not list(tmp_path.rglob('*-wal')) and not list(tmp_path.rglob('*-journal'))
    assert not db.flush()
    db.close()


def test_flush_failure_preserves_pending_and_is_atomic(tmp_path):
    path = tmp_path / 'db'
    db = Database(path)
    db.add('existing', 'day0', 1, 1)
    db.flush()
    db.add('a', 'day1', 2**70, 3)
    db.add('b', 'day2', 4, 5)
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TRIGGER fail_write BEFORE INSERT ON daily WHEN NEW.serial='b' BEGIN SELECT RAISE(ABORT, 'test failure'); END")
    with pytest.raises(sqlite3.IntegrityError):
        db.flush()
    with sqlite3.connect(path) as connection:
        assert connection.execute('SELECT serial FROM daily').fetchall() == [('existing',)]
        connection.execute('DROP TRIGGER fail_write')
    assert db.total('a') == (2**70, 3)
    db.flush()
    with sqlite3.connect(path) as connection:
        assert connection.execute('SELECT COUNT(*) FROM daily').fetchone()[0] == 3
    assert not db.flush()
    db.close()


def persisted_counts(path):
    with sqlite3.connect(path) as connection:
        return connection.execute('SELECT read,write FROM daily').fetchone()


def test_runtime_reset_export_and_shutdown_flush(tmp_path):
    api = FakeAPI()
    p = provider(api)
    p.refresh()
    clock = iter(range(5))
    runtime = Runtime(p, tmp_path / 'db', clock=clock.__next__,
                      wall_clock=lambda: datetime(2026, 11, 30, 12))
    runtime.sample_once()
    api.bytes += 10
    runtime.sample_once()
    assert not runtime.db.path.exists()
    runtime.command('reset')
    runtime.process_commands()
    assert runtime.db.total('serial') == (10, 20)
    assert runtime.session.totals == {}
    assert runtime.session.seconds == {}
    assert runtime.session.elapsed == 0
    reset_row = runtime.latest()[1][0][0]
    assert reset_row.session == (0, 0)
    assert reset_row.session_seconds == 0
    assert persisted_counts(runtime.db.path) == ('10', '20')
    api.bytes += 10
    runtime.sample_once()
    runtime.command('export', tmp_path / 'out.csv')
    runtime.process_commands()
    assert '20,40' in (tmp_path / 'out.csv').read_text(encoding='utf-8-sig')
    api.bytes += 10
    runtime.sample_once()
    runtime.request_stop()
    assert persisted_counts(runtime.db.path) == ('30', '60')
    api.bytes += 10
    runtime.sample_once()
    assert runtime.db.total('serial') == (30, 60)
    runtime.close()
    p.close()


def test_snapshot_does_not_enqueue_periodic_gui_events(tmp_path):
    api = FakeAPI()
    p = provider(api)
    p.refresh()
    runtime = Runtime(p, tmp_path / 'db')
    for _ in range(500):
        api.bytes += 1
        runtime.sample_once()
    assert runtime.events.empty()
    assert len(runtime.latest()[1][0]) == 1
    runtime.close()
    p.close()


def test_atexit_flushes_pending_bytes(tmp_path):
    import subprocess
    import sys
    path = tmp_path / 'at-exit.db'
    subprocess.run([sys.executable, '-c',
                    'from src.storage.database import Database; import sys; '
                    'db=Database(sys.argv[1]); db.add("serial", "day", 42, 84)', str(path)], check=True)
    with sqlite3.connect(path) as connection:
        assert connection.execute('SELECT read,write FROM daily').fetchone() == ('42', '84')


def test_health_rejects_malformed_descriptor():
    class InvalidHealth(FakeAPI):
        def DeviceIoControl(self, handle, code, inp, in_size, out, out_size, count, overlap):
            result = super().DeviceIoControl(handle, code, inp, in_size, out, out_size, count, overlap)
            if in_size == 560:
                c.memmove(c.addressof(out) + 24, struct.pack('<I', 0xFFFFFFFF), 4)
            return result
    p = provider(InvalidHealth())
    p.refresh()
    p.refresh_health_if_due()
    assert p.health == {}
    p.close()
