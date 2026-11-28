"""Presentation state and CSV export, independent of Tk and hardware APIs."""
import csv


class SessionTotals:
    def __init__(self):
        self.totals = {}

    def reset(self):
        self.totals.clear()

    def add(self, reading):
        serial = reading.sample.disk.serial
        read, write = self.totals.get(serial, (0, 0))
        self.totals[serial] = (read + reading.read_delta, write + reading.write_delta)
        return self.totals[serial]


def export_history(connection, path):
    # One SELECT supplies a consistent SQLite snapshot; bytes remain exact integers.
    rows = connection.execute(
        'SELECT serial,day,read,write FROM daily ORDER BY day,serial'
    ).fetchall()
    with open(path, 'w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(('SerialNumber', 'Date', 'ReadBytes', 'WriteBytes'))
        for serial, day, read, write in rows:
            # Hardware-provided serials must not become spreadsheet formulas.
            if serial.lstrip().startswith(('=', '+', '-', '@')):
                serial = "'" + serial
            writer.writerow((serial, day, int(read), int(write)))
    return len(rows)
