import sqlite3

class Database:
    def __init__(self, path):
        self.connection = sqlite3.connect(path)
        self.connection.execute('PRAGMA journal_mode=WAL')
        self.connection.execute('CREATE TABLE IF NOT EXISTS daily (serial TEXT, day TEXT, read TEXT NOT NULL, write TEXT NOT NULL, PRIMARY KEY(serial,day))')

    def add(self, serial, day, read, write):
        if read < 0 or write < 0:
            raise ValueError('Negative byte count')
        with self.connection:
            self.connection.execute('BEGIN IMMEDIATE')
            r, w = self.total(serial, day)
            self.connection.execute('INSERT OR REPLACE INTO daily VALUES (?,?,?,?)',
                                    (serial, day, str(r + read), str(w + write)))

    def total(self, serial, day=None):
        query = 'SELECT read,write FROM daily WHERE serial=?'
        args = [serial]
        if day is not None:
            query += ' AND day=?'
            args.append(day)
        rows = self.connection.execute(query, args).fetchall()
        return sum(int(r) for r, _ in rows), sum(int(w) for _, w in rows)

    def close(self):
        self.connection.close()
