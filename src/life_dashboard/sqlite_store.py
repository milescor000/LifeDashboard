"""Small common SQLite mechanics; each owner defines its own schema."""
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
import sqlite3
from uuid import uuid4


def backup_database(connection, path, tag):
    path = Path(path)
    backup = path.with_name(f'{path.stem}.{tag}-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:8]}.sqlite3')
    with closing(sqlite3.connect(backup)) as destination:
        connection.backup(destination)
    return backup


class SQLiteStore:
    def __init__(self, path):
        self.path = Path(path)
        self.connection = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.connection = sqlite3.connect(self.path, isolation_level=None, timeout=10)
            self.connection.row_factory = sqlite3.Row
            self.connection.execute('PRAGMA foreign_keys=ON')
            self._migrate()
        except Exception:
            self.close()
            raise

    @contextmanager
    def transaction(self):
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.connection.execute('COMMIT')
        except Exception:
            if self.connection.in_transaction:
                self.connection.execute('ROLLBACK')
            raise

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
