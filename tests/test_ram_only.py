from datetime import datetime, timedelta
from types import SimpleNamespace
import sqlite3
import threading
import pytest
from src.core.interfaces import Disk, Sample
from src.core.monitor import Monitor
from src.storage.database import Database
from src.ui.dashboard import format_duration, format_total_duration, tracked_days
from src.ui.i18n import Locale
from src.ui.runtime import Runtime
from src.ui.windows_session import SessionHook, WM_POWERBROADCAST, PBT_APMSUSPEND, PBT_APMRESUMEAUTOMATIC
from src.ui import data_folder


class Provider:
    health = {}
    errors = []
    def __init__(self):
        self.count = 100
        self.calls = 0
    def sample(self):
        self.calls += 1
        return [Sample(Disk(0, 's', 'NVMe model', 'NVMe', 'C:'), self.count, self.count)]
    def close(self):
        pass


def make_runtime(tmp_path):
    tick = [0]
    provider = Provider()
    runtime = Runtime(provider, tmp_path / 'history.db', clock=lambda: tick[0],
                      wall_clock=lambda: datetime(2026, 11, 29, 12) + timedelta(seconds=tick[0]))
    return runtime, provider, tick


def test_legacy_database_loads_without_write_and_migrates_only_on_flush(tmp_path):
    path = tmp_path / 'legacy.db'
    with sqlite3.connect(path) as connection:
        connection.execute('CREATE TABLE daily (serial TEXT,day TEXT,read TEXT,write TEXT,PRIMARY KEY(serial,day))')
        connection.execute('INSERT INTO daily VALUES (?,?,?,?)', ('s', '2026-11-28', str(2**64), '100'))
    before, stamp = path.read_bytes(), path.stat().st_mtime_ns
    db = Database(path)
    assert db.stats('s') == (2**64, 100, 0)
    db.add('s', '2026-11-29', 10, 20, 12.5, 'NVMe model')
    assert len(db.history()) == 2
    assert path.read_bytes() == before and path.stat().st_mtime_ns == stamp
    db.flush()
    with sqlite3.connect(path) as connection:
        assert {'tracked_seconds', 'model'} <= {r[1] for r in connection.execute('PRAGMA table_info(daily)')}
        assert connection.execute('SELECT tracked_seconds FROM daily ORDER BY day').fetchall() == [(0,), (12.5,)]
    db.close()
    reopened = Database(path)
    assert reopened.stats('s') == (2**64 + 10, 120, 12.5)
    reopened.close()


def test_sleep_resume_does_not_count_sleep_or_jump_bytes(tmp_path):
    runtime, provider, tick = make_runtime(tmp_path)
    runtime.sample_once()
    tick[0] = 2
    provider.count += 10
    runtime.sample_once()
    assert runtime.db.stats('s') == (10, 10, 2)
    runtime.suspend()
    assert runtime.db.path.exists()
    saved = runtime.db.path.read_bytes()
    tick[0] = 3602
    provider.count += 999999
    calls = provider.calls
    runtime.sample_once()
    assert calls == provider.calls
    runtime.resume()
    runtime.sample_once()  # New baseline after sleep, no extrapolation.
    assert runtime.db.stats('s') == (10, 10, 2)
    tick[0] += 1
    provider.count += 5
    runtime.sample_once()
    assert runtime.db.stats('s') == (15, 15, 3)
    assert runtime.session.elapsed == 3
    assert runtime.db.path.read_bytes() == saved
    runtime.command('reset')
    runtime.process_commands()
    assert runtime.latest()[1][3] == 0
    assert runtime.latest()[1][0][0].session_seconds == 0
    assert runtime.db.stats('s') == (15, 15, 3)
    runtime.close()


def test_inflight_sample_discarded_across_suspend_resume(tmp_path):
    runtime, provider, tick = make_runtime(tmp_path)
    runtime.sample_once()
    entered, release = threading.Event(), threading.Event()
    original = provider.sample
    def blocked():
        result = original()
        entered.set()
        assert release.wait(2)
        return result
    provider.sample = blocked
    tick[0] = 1
    provider.count = 100000
    worker = threading.Thread(target=runtime.sample_once)
    worker.start()
    assert entered.wait(2)
    runtime.suspend()
    runtime.resume()
    release.set()
    worker.join(2)
    assert not worker.is_alive()
    assert runtime.db.total('s') == (0, 0)
    assert runtime.monitor.previous == {}
    runtime.close()


def test_no_timer_flush_even_after_hours_of_sampling(tmp_path, monkeypatch):
    runtime, provider, tick = make_runtime(tmp_path)
    runtime.sample_once()
    with monkeypatch.context() as patch:
        patch.setattr(runtime.db, 'flush', lambda: pytest.fail('Unexpected periodic flush'))
        for i in range(1, 7202):
            tick[0] = i
            runtime.sample_once()
        assert runtime.session.elapsed == 7201
        assert runtime.db.history()[0]['tracked_seconds'] == 7201
        assert not runtime.db.path.exists()
    runtime.close()


def test_tracked_time_midnight_and_formatting():
    assert list(tracked_days(datetime(2026, 11, 29, 0, 0, 1), 2)) == [('2026-11-28', 1), ('2026-11-29', 1)]
    vietnamese = Locale('vi')
    assert format_duration(5055) == '01h 24m 15s'
    assert format_duration(13500, compact=True, locale=vietnamese) == '03g 45p'
    assert format_total_duration(2 * 86400 + 5 * 3600, locale=vietnamese) == '2 ngày • 5 giờ'


def test_invalid_or_missing_sample_does_not_add_time():
    p = Provider()
    monitor = Monitor()
    assert monitor.update(p.sample(), 0)[0].tracked_seconds == 0
    assert monitor.update(p.sample(), 1)[0].tracked_seconds == 1
    p.count = 0
    assert monitor.update(p.sample(), 2)[0].tracked_seconds == 0
    assert monitor.update(p.sample(), 100)[0].tracked_seconds == 0
    monitor.update([], 101)
    assert monitor.update(p.sample(), 102)[0].tracked_seconds == 0


def test_power_messages_flush_then_resume_baseline():
    events = []
    hook = SessionHook.__new__(SessionHook)
    hook.suspend = lambda: events.append('save+suspend')
    hook.resume = lambda: events.append('reset-baseline')
    hook.original = 1
    hook.api = SimpleNamespace(CallWindowProcW=lambda *args: 0)
    assert hook.dispatch(1, WM_POWERBROADCAST, PBT_APMSUSPEND, 0) == 1
    assert hook.dispatch(1, WM_POWERBROADCAST, PBT_APMRESUMEAUTOMATIC, 0) == 1
    assert events == ['save+suspend', 'reset-baseline']


def test_explorer_selects_database_without_creating_missing_file(tmp_path, monkeypatch):
    opened, selected = [], []
    monkeypatch.setattr(data_folder.os, 'startfile', opened.append, raising=False)
    monkeypatch.setattr(data_folder.subprocess, 'Popen', selected.append)
    path = tmp_path / 'not-created' / 'history.sqlite3'
    assert not data_folder.open_data_location(path)
    assert opened == [str(tmp_path)] and not path.parent.exists()
    path = tmp_path / 'history.sqlite3'
    path.write_bytes(b'data')
    assert data_folder.open_data_location(path)
    assert selected == [f'explorer.exe /select,"{path}"']


def test_runtime_midnight_and_multiple_disks_count_header_once(tmp_path):
    runtime, provider, tick = make_runtime(tmp_path)
    runtime.wall_clock = lambda: datetime(2026, 11, 28, 23, 59, 59) + timedelta(seconds=tick[0])
    original = provider.sample
    provider.sample = lambda: original() + [Sample(Disk(1, 's2', 'Second', 'SSD', 'D:'), 0, 0)]
    runtime.sample_once()
    tick[0] = 2
    runtime.sample_once()
    assert runtime.session.elapsed == 2  # Not four seconds for two drives.
    for serial in ('s', 's2'):
        assert runtime.db.stats(serial, '2026-11-28')[2] == 1
        assert runtime.db.stats(serial, '2026-11-29')[2] == 1
    assert not runtime.db.path.exists()
    runtime.close()


def test_worker_failure_does_not_implicitly_flush(tmp_path):
    runtime, provider, tick = make_runtime(tmp_path)
    runtime.db.add('s', 'day', 10, 20, 1, 'Model')
    provider.refresh = lambda: None
    def fatal_health():
        raise OSError('health query failed')
    provider.refresh_health_if_due = fatal_health
    runtime.run()
    assert not runtime.db.path.exists()
    assert runtime.db.stats('s') == (10, 20, 1)
    runtime.close()


def test_resume_notification_alone_resets_baseline(tmp_path):
    runtime, provider, tick = make_runtime(tmp_path)
    runtime.sample_once()
    provider.count = 99999
    tick[0] = 2
    runtime.resume()
    runtime.sample_once()
    assert runtime.db.total('s') == (0, 0)
    runtime.close()
