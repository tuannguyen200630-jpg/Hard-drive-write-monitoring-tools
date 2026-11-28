"""Background controller without Tk: bounded snapshots, RAM sampling, explicit flushes."""
import atexit
import queue
import threading
import time
from datetime import date
from ..core.monitor import Monitor
from ..storage.database import Database
from .dashboard import SessionTotals, export_history


class Runtime:
    def __init__(self, provider, path):
        self.provider = provider
        self.db = Database(path)
        self.events = queue.Queue()  # User commands/results only, never periodic samples.
        self.commands = queue.Queue()
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.stopping = threading.Event()
        self.interval = 1.0
        self.snapshot = ([], 'Đang tìm ổ đĩa…', {})
        self.revision = 0
        self.monitor = Monitor()
        self.session = SessionTotals()
        self.storage_error = None
        self.discovery_error = None
        self.worker = threading.Thread(target=self.run, daemon=True, name='disk-sampler')
        atexit.register(self.close)

    def start(self):
        self.worker.start()

    def publish(self, rows, status):
        with self.lock:
            self.snapshot = rows, status, dict(self.provider.health)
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
            result = self.db.flush()
            self.storage_error = None
            return result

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
                    self.session.reset()
                    rows, status, _ = self.snapshot
                    self.publish([(r, (0, 0), t) for r, _, t in rows], status)
                elif name == 'export':
                    with self.lock:
                        self.flush()
                        count = export_history(self.db.connection, argument)
                    self.events.put(('exported', (argument, count)))
                elif name == 'refresh':
                    self.provider.refresh()
                    self.discovery_error = None
                    self.monitor.previous.clear()
                self.events.put(('done', name))
            except Exception as exc:
                if name == 'refresh':
                    self.discovery_error = str(exc)
                self.events.put(('command_error', (name, str(exc))))

    def sample_once(self):
        readings = self.monitor.update(self.provider.sample(), time.monotonic())
        with self.lock:
            if self.stopping.is_set():
                return
            rows = []
            day = date.today().isoformat()
            for reading in readings:
                serial = reading.sample.disk.serial
                self.db.add(serial, day, reading.read_delta, reading.write_delta)
                rows.append((reading, self.session.add(reading), self.db.total(serial, day)))
            if self.storage_error is None:
                try:
                    self.db.flush_if_due()
                except Exception as exc:
                    # Preserve RAM and stop automatic retries; explicit actions may retry.
                    self.storage_error = str(exc)
            status = '\n'.join(self.provider.errors) or f'{len(rows)} ổ đang theo dõi • {time.strftime("%H:%M:%S")} • Lưu mỗi 5 phút'
            if self.discovery_error:
                status = f'Không quét được metadata: {self.discovery_error}. Bấm Làm mới.'
            if self.storage_error:
                status += f' • Chưa lưu được: {self.storage_error}'
            self.publish(rows, status)

    def run(self):
        try:
            try:
                self.provider.refresh()
            except Exception as exc:
                self.discovery_error = str(exc)
                self.publish([], f'Không quét được ổ: {exc}. Bấm Làm mới để thử lại.')
            while not self.stopping.is_set():
                self.wake.clear()
                started = time.monotonic()
                # Process requested actions at a sample boundary. Reset includes the
                # last interval in persistence, then begins a clean session.
                try:
                    self.sample_once()
                except Exception as exc:
                    self.monitor.previous.clear()
                    self.publish([], f'Lỗi bộ đếm: {exc}')
                self.process_commands()
                if not self.stopping.is_set():
                    self.provider.refresh_health_if_due()
                with self.lock:
                    interval = self.interval
                self.wake.wait(max(.05, interval - (time.monotonic() - started)))
        except Exception as exc:
            self.events.put(('fatal', str(exc)))
        finally:
            try:
                self.flush()
            except Exception as exc:
                self.events.put(('fatal', f'Dữ liệu còn trong RAM, không lưu được: {exc}'))
            self.provider.close()

    def close(self):
        self.request_stop()
        # No GUI dependency: also safe from atexit / shutdown callbacks.
        if self.worker.is_alive() and threading.current_thread() is not self.worker:
            self.worker.join(timeout=2)
        self.db.close()
        atexit.unregister(self.close)
