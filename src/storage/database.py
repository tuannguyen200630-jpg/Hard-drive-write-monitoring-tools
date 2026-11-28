"""RAM-backed totals with explicit, atomic batch persistence (one writer per app)."""
import atexit
import sqlite3
import threading
import time


class Database:
    FLUSH_SECONDS = 300

    def __init__(self, path, clock=time.monotonic):
        self._lock = threading.RLock()
        self._clock = clock
        self._closed = False
        self._pending = {}
        self.connection = sqlite3.connect(path, check_same_thread=False)
        self.connection.execute('PRAGMA journal_mode=MEMORY')
        self.connection.execute('PRAGMA synchronous=NORMAL')
        self.connection.execute('PRAGMA temp_store=MEMORY')
        self.connection.execute('CREATE TABLE IF NOT EXISTS daily (serial TEXT, day TEXT, read TEXT NOT NULL, write TEXT NOT NULL, PRIMARY KEY(serial,day))')
        self._totals = {(s, d): (int(r), int(w)) for s, d, r, w in
                        self.connection.execute('SELECT serial,day,read,write FROM daily')}
        self._last_flush = clock()
        atexit.register(self.close)

    def add(self, serial, day, read, write):
        if not isinstance(read, int) or not isinstance(write, int) or read < 0 or write < 0:
            raise ValueError('Byte counts must be nonnegative integers')
        with self._lock:
            if self._closed:
                raise RuntimeError('Database is closed')
            if read == write == 0:
                return
            key = serial, day
            r, w = self._totals.get(key, (0, 0))
            self._totals[key] = r + read, w + write
            r, w = self._pending.get(key, (0, 0))
            self._pending[key] = r + read, w + write

    def total(self, serial, day=None):
        with self._lock:
            if day is not None:
                return self._totals.get((serial, day), (0, 0))
            rows = [v for (s, _), v in self._totals.items() if s == serial]
            return sum(r for r, _ in rows), sum(w for _, w in rows)

    def flush_if_due(self):
        with self._lock:
            if self._clock() - self._last_flush >= self.FLUSH_SECONDS:
                return self.flush()
            return False

    def flush(self):
        with self._lock:
            if self._closed:
                return False
            if not self._pending:
                self._last_flush = self._clock()
                return False
            # Clear RAM only after a successful commit; failures keep every pending byte.
            with self.connection:
                self.connection.execute('BEGIN IMMEDIATE')
                for (serial, day), (read, write) in self._pending.items():
                    old = self.connection.execute(
                        'SELECT read,write FROM daily WHERE serial=? AND day=?', (serial, day)
                    ).fetchone() or ('0', '0')
                    self.connection.execute('INSERT OR REPLACE INTO daily VALUES (?,?,?,?)',
                                            (serial, day, str(int(old[0]) + read), str(int(old[1]) + write)))
            self._pending.clear()
            self._last_flush = self._clock()
            return True

    def close(self):
        with self._lock:
            if not self._closed:
                self.flush()
                self.connection.close()
                self._closed = True
                atexit.unregister(self.close)
