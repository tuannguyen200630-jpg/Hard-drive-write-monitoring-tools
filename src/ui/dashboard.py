"""Presentation state and CSV export, independent of Tk and hardware APIs."""
import csv
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from ..core.monitor import Reading
from .i18n import Locale


def format_duration(seconds, compact=False, locale=None):
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return (locale or Locale())('duration_short' if compact else 'duration_full',
                                hours=hours, minutes=minutes, seconds=seconds)


def format_total_duration(seconds, locale=None):
    days, remainder = divmod(max(0, int(seconds)), 86400)
    key = 'duration_day' if days == 1 else 'duration_days'
    return (locale or Locale())(key, days=days, hours=remainder // 3600)


def tracked_days(end, seconds):
    """Split observed time at local midnight; never invent time between samples."""
    start = end - timedelta(seconds=seconds)
    while start < end:
        boundary = datetime.combine(start.date() + timedelta(days=1), time.min, tzinfo=start.tzinfo)
        stop = min(end, boundary)
        yield start.date().isoformat(), (stop - start).total_seconds()
        start = stop


@dataclass(frozen=True)
class DashboardRow:
    reading: Reading
    session: tuple
    session_seconds: float
    today: tuple  # read, write, tracked_seconds
    total: tuple
    wave: tuple = ()


class SessionTotals:
    def __init__(self):
        self.totals = {}
        self.seconds = {}
        self.elapsed = 0.0  # Union of valid sampled intervals, not sum across disks.

    def reset(self):
        self.totals.clear()
        self.seconds.clear()
        self.elapsed = 0.0

    def add(self, reading):
        serial = reading.sample.disk.serial
        read, write = self.totals.get(serial, (0, 0))
        self.totals[serial] = (read + reading.read_delta, write + reading.write_delta)
        self.seconds[serial] = self.seconds.get(serial, 0) + reading.tracked_seconds
        return self.totals[serial]


def spreadsheet_text(value):
    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) else value


def export_history(database, path):
    rows = database.history()
    with open(path, 'w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(('SerialNumber', 'Date', 'ReadBytes', 'WriteBytes', 'TrackedSeconds', 'Model'))
        for row in rows:
            writer.writerow((spreadsheet_text(row['serial']), row['day'], row['read'], row['write'],
                             row['tracked_seconds'], spreadsheet_text(row['model'])))
    return len(rows)
