"""RAM-only accounting. The database is opened writable only by explicit flush()."""
import atexit
import math
import sqlite3
import threading
from contextlib import closing
from pathlib import Path


class Database:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self._lock = threading.RLock()
        self._closed = False
        self._pending = {}
        self._totals = {}
        self._needs_migration = False
        if self.path.exists():
            # Immutable read avoids creating WAL/SHM/journal or doing recovery writes.
            # Never ignore a potentially uncheckpointed legacy journal.
            for suffix in ('-wal', '-journal'):
                sidecar = Path(str(self.path) + suffix)
                if sidecar.exists() and sidecar.stat().st_size:
                    raise RuntimeError('Database có WAL/journal chưa xử lý. Hãy phục hồi/sao lưu bằng SQLite trước khi mở chế độ RAM-Only.')
            with closing(sqlite3.connect(self.path.as_uri() + '?mode=ro&immutable=1', uri=True)) as connection:
                columns = {r[1] for r in connection.execute('PRAGMA table_info(daily)')}
                if columns:
                    self._needs_migration = not {'tracked_seconds', 'model'} <= columns
                    seconds = 'tracked_seconds' if 'tracked_seconds' in columns else '0'
                    model = 'model' if 'model' in columns else "''"
                    for s, d, r, w, t, m in connection.execute(f'SELECT serial,day,read,write,{seconds},{model} FROM daily'):
                        self._totals[s, d] = (int(r), int(w), float(t), m)
        atexit.register(self.close)

    def add(self, serial, day, read, write, tracked_seconds=0, model=''):
        if not isinstance(read, int) or not isinstance(write, int) or read < 0 or write < 0:
            raise ValueError('Byte counts must be nonnegative integers')
        if not math.isfinite(tracked_seconds) or tracked_seconds < 0:
            raise ValueError('Tracked seconds must be finite and nonnegative')
        with self._lock:
            if self._closed:
                raise RuntimeError('Database is closed')
            if read == write == tracked_seconds == 0:
                return
            key = serial, day
            r, w, t, m = self._totals.get(key, (0, 0, 0, ''))
            self._totals[key] = r + read, w + write, t + tracked_seconds, model or m
            r, w, t, m = self._pending.get(key, (0, 0, 0, ''))
            self._pending[key] = r + read, w + write, t + tracked_seconds, model or m

    def stats(self, serial, day=None):
        with self._lock:
            if day is not None:
                return self._totals.get((serial, day), (0, 0, 0, ''))[:3]
            rows = [v for (s, _), v in self._totals.items() if s == serial]
            return tuple(sum(v[i] for v in rows) for i in range(3))

    def total(self, serial, day=None):
        return self.stats(serial, day)[:2]

    def history(self):
        """A detached RAM snapshot, including unflushed data and older disks."""
        with self._lock:
            names = {s: m for (s, _), (_, _, _, m) in self._totals.items() if m}
            return [dict(serial=s, day=d, read=r, write=w, tracked_seconds=t, model=m or names.get(s, s))
                    for (s, d), (r, w, t, m) in sorted(self._totals.items(), key=lambda item: (item[0][1], item[0][0]))]

    def flush(self):
        with self._lock:
            if self._closed or (not self._pending and not self._needs_migration):
                return False
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path)) as connection:
                connection.execute('PRAGMA journal_mode=MEMORY')
                connection.execute('PRAGMA synchronous=NORMAL')
                connection.execute('PRAGMA temp_store=MEMORY')
                with connection:
                    connection.execute('BEGIN IMMEDIATE')
                    connection.execute('CREATE TABLE IF NOT EXISTS daily (serial TEXT, day TEXT, read TEXT NOT NULL, write TEXT NOT NULL, tracked_seconds REAL NOT NULL DEFAULT 0, model TEXT NOT NULL DEFAULT \'\', PRIMARY KEY(serial,day))')
                    columns = {r[1] for r in connection.execute('PRAGMA table_info(daily)')}
                    if 'tracked_seconds' not in columns:
                        connection.execute('ALTER TABLE daily ADD COLUMN tracked_seconds REAL NOT NULL DEFAULT 0')
                    if 'model' not in columns:
                        connection.execute("ALTER TABLE daily ADD COLUMN model TEXT NOT NULL DEFAULT ''")
                    for (serial, day), (read, write, seconds, model) in self._pending.items():
                        old = connection.execute('SELECT read,write,tracked_seconds,model FROM daily WHERE serial=? AND day=?',
                                                 (serial, day)).fetchone() or ('0', '0', 0, '')
                        connection.execute('INSERT OR REPLACE INTO daily (serial,day,read,write,tracked_seconds,model) VALUES (?,?,?,?,?,?)',
                                           (serial, day, str(int(old[0]) + read), str(int(old[1]) + write),
                                            old[2] + seconds, model or old[3]))
            # Only a successful commit may clear pending data / migration work.
            self._pending.clear()
            self._needs_migration = False
            return True

    def close(self):
        with self._lock:
            if not self._closed:
                self.flush()
                self._closed = True
                atexit.unregister(self.close)
