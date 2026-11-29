"""Background controller without Tk: bounded snapshots, RAM sampling, explicit flushes."""
from collections import deque
import atexit
import queue
import threading
import time
from datetime import datetime
from dataclasses import replace
from ..core.monitor import Monitor
from ..core.interfaces import Notice
from ..storage.database import Database
from .dashboard import SessionTotals, DashboardRow, tracked_days, export_history


class Runtime:
    def __init__(self, provider, path, clock=time.monotonic, wall_clock=datetime.now):
        self.provider = provider
        self.clock = clock
        self.wall_clock = wall_clock
        self.suspended = False
        self.baseline_generation = 0
        self.db = Database(path)
        self.events = queue.Queue()  # User commands/results only, never periodic samples.
        self.commands = queue.Queue()
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.stopping = threading.Event()
        self.interval = 1.0
        self.snapshot = ([], Notice('scanning'), {}, 0.0)
        self.revision = 0
        self.monitor = Monitor()
        self.session = SessionTotals()
        self.waves = {}
        self.storage_error = None
        self.discovery_error = None
        self.worker = threading.Thread(target=self.run, daemon=True, name='disk-sampler')
        atexit.register(self.close)

    def start(self):
        self.worker.start()

    def publish(self, rows, status):
        with self.lock:
            self.snapshot = rows, status, dict(self.provider.health), self.session.elapsed
            self.revision += 1

    def latest(self):
        with self.lock:
            return self.revision, self.snapshot

    def command(self, name, argument=None):
        self.commands.put((name, argument))
        self.wake.set()

    def set_interval(self, seconds):
        with self.lock:
            self.interval = seconds
        self.wake.set()

    def flush(self):
        with self.lock:
            try:
                result = self.db.flush()
            except Exception as exc:
                self.storage_error = exc
                raise
            self.storage_error = None
            return result

    def suspend(self):
        with self.lock:
            self.suspended = True
            self.baseline_generation += 1
            self.monitor.previous.clear()
            self.wake.set()
            try:
                self.flush()
            except Exception as exc:
                self.events.put(('fatal', Notice('before_sleep_error', error=exc)))
                raise

    def resume(self):
        with self.lock:
            self.suspended = False
            self.baseline_generation += 1
            self.monitor.previous.clear()
            self.wake.set()

    def request_stop(self):
        # Serialized with ingestion: no sample can add bytes after the final flush.
        with self.lock:
            self.stopping.set()
            self.wake.set()
            self.flush()

    def process_commands(self):
        while not self.commands.empty() and not self.stopping.is_set():
            name, argument = self.commands.get_nowait()
            try:
                if name == 'reset':
                    self.flush()
                    with self.lock:
                        self.session.reset()
                        rows, status, _, _ = self.snapshot
                        self.publish([replace(row, session=(0, 0), session_seconds=0) for row in rows], status)
                elif name == 'export':
                    with self.lock:
                        self.flush()
                        count = export_history(self.db, argument)
                    self.events.put(('exported', (argument, count)))
                elif name == 'refresh':
                    self.provider.refresh()
                    self.discovery_error = None
                    with self.lock:
                        self.baseline_generation += 1
                        self.monitor.previous.clear()
                self.events.put(('done', name))
            except Exception as exc:
                if name == 'refresh':
                    self.discovery_error = exc
                self.events.put(('command_error', (name, exc)))

    def sample_once(self):
        with self.lock:
            if self.stopping.is_set() or self.suspended:
                return
            generation = self.baseline_generation
        samples = self.provider.sample()
        now, wall = self.clock(), self.wall_clock()
        with self.lock:
            # A sample issued before suspend must not cross the resume boundary.
            if self.stopping.is_set() or self.suspended or generation != self.baseline_generation:
                return
            readings = self.monitor.update(samples, now)
            rows = []
            day = wall.date().isoformat()
            self.session.elapsed += max((r.tracked_seconds for r in readings), default=0)
            active = {r.sample.disk.serial for r in readings}
            self.waves = {s: points for s, points in self.waves.items() if s in active}
            for reading in readings:
                disk = reading.sample.disk
                # Bytes remain assigned to the sample's ending day; time is split
                # at midnight. I/O cannot be reconstructed within an interval.
                self.db.add(disk.serial, day, reading.read_delta, reading.write_delta, model=disk.model)
                for measured_day, seconds in tracked_days(wall, reading.tracked_seconds):
                    self.db.add(disk.serial, measured_day, 0, 0, seconds, disk.model)
                points = self.waves.setdefault(disk.serial, deque(maxlen=30))
                points.append((reading.read_speed, reading.write_speed))
                totals = self.session.add(reading)
                rows.append(DashboardRow(reading, totals, self.session.seconds[disk.serial],
                                         self.db.stats(disk.serial, day), self.db.stats(disk.serial), tuple(points)))
            status = list(self.provider.errors) or [Notice('monitored_drives', count=len(rows), time=f'{wall:%H:%M:%S}')]
            status.append(Notice('ram_only'))
            if self.discovery_error:
                status.append(Notice('metadata_error', error=self.discovery_error))
            if self.storage_error:
                status.append(Notice('pending_save_error', error=self.storage_error))
            self.publish(rows, tuple(status))

    def run(self):
        try:
            try:
                self.provider.refresh()
            except Exception as exc:
                self.discovery_error = exc
                self.publish([], Notice('discovery_error', error=exc))
            while not self.stopping.is_set():
                self.wake.clear()
                started = self.clock()
                # Process requested actions at a sample boundary. Reset includes the
                # last interval in persistence, then begins a clean session.
                try:
                    self.sample_once()
                except Exception as exc:
                    with self.lock:
                        self.monitor.previous.clear()
                    self.publish([], Notice('counter_error', error=exc))
                self.process_commands()
                if not self.stopping.is_set() and not self.suspended:
                    self.provider.refresh_health_if_due()
                with self.lock:
                    interval = self.interval
                self.wake.wait(max(.05, interval - (self.clock() - started)))
        except Exception as exc:
            self.events.put(('fatal', exc))
        finally:
            # A background failure is not permission to write: RAM remains until
            # an explicit action, power/session event, or interpreter exit.
            self.provider.close()

    def close(self):
        self.request_stop()
        # No GUI dependency: also safe from atexit / shutdown callbacks.
        if self.worker.is_alive() and threading.current_thread() is not self.worker:
            self.worker.join(timeout=2)
        self.db.close()
        atexit.unregister(self.close)
