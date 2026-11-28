import ctypes as c
import sqlite3
import struct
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


def test_buffered_sql_no_per_tick_queries_or_writes(tmp_path):
    now = [0]
    path = tmp_path / 'history.db'
    db = Database(path, clock=lambda: now[0])
    statements = []
    db.connection.set_trace_callback(statements.append)
    for i in range(299):
        now[0] = i
        db.add('a', '2026-11-29', 1, 2)
        assert db.total('a', '2026-11-29') == (i + 1, (i + 1) * 2)
        assert not db.flush_if_due()
    assert statements == []
    now[0] = 300
    assert db.flush_if_due()
    assert sum(s == 'COMMIT' for s in statements) == 1
    statements.clear()
    now[0] = 600
    db.add('a', '2026-11-29', 0, 0)
    assert not db.flush_if_due()
    assert statements == []
    assert db.connection.execute('PRAGMA journal_mode').fetchone()[0] == 'memory'
    assert db.connection.execute('PRAGMA synchronous').fetchone()[0] == 1
    assert db.connection.execute('PRAGMA temp_store').fetchone()[0] == 2
    assert not list(tmp_path.glob('*-wal')) and not list(tmp_path.glob('*-journal'))
    db.close()


def test_flush_failure_preserves_pending_and_is_atomic(tmp_path):
    db = Database(tmp_path / 'db')
    db.add('a', 'day1', 2**70, 3)
    db.add('b', 'day2', 4, 5)
    db.connection.execute("CREATE TRIGGER fail_write BEFORE INSERT ON daily WHEN NEW.serial='b' BEGIN SELECT RAISE(ABORT, 'test failure'); END")
    with pytest.raises(sqlite3.IntegrityError):
        db.flush()
    assert db.connection.execute('SELECT * FROM daily').fetchall() == []
    assert db.total('a') == (2**70, 3)
    db.connection.execute('DROP TRIGGER fail_write')
    db.flush()
    assert len(db.connection.execute('SELECT * FROM daily').fetchall()) == 2
    assert not db.flush()
    db.close()


def test_runtime_reset_export_and_shutdown_flush(tmp_path):
    api = FakeAPI()
    p = provider(api)
    p.refresh()
    runtime = Runtime(p, tmp_path / 'db')
    runtime.sample_once()
    api.bytes += 10
    runtime.sample_once()
    assert runtime.db.connection.execute('SELECT * FROM daily').fetchall() == []
    runtime.command('reset')
    runtime.process_commands()
    assert runtime.db.total('serial') == (10, 20)
    assert runtime.session.totals == {}
    assert runtime.db.connection.execute('SELECT read,write FROM daily').fetchone() == ('10', '20')
    api.bytes += 10
    runtime.sample_once()
    runtime.command('export', tmp_path / 'out.csv')
    runtime.process_commands()
    assert '20,40' in (tmp_path / 'out.csv').read_text(encoding='utf-8-sig')
    api.bytes += 10
    runtime.sample_once()
    runtime.request_stop()
    assert runtime.db.connection.execute('SELECT read,write FROM daily').fetchone() == ('30', '60')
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
