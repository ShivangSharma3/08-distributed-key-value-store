import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .models import Record


@contextmanager
def connection(path):
    db = sqlite3.connect(path)
    try:
        with db:
            yield db
    finally:
        db.close()


class Disk:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with connection(self.path) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS records (key TEXT PRIMARY KEY, version INTEGER, payload TEXT)")

    def get(self, key):
        with connection(self.path) as db:
            row = db.execute("SELECT payload FROM records WHERE key=?", (key,)).fetchone()
        return Record.model_validate_json(row[0]) if row else None

    def put(self, key, record):
        with connection(self.path) as db:
            db.execute("""INSERT INTO records VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET
                       version=excluded.version,payload=excluded.payload WHERE excluded.version>records.version""",
                       (key, record.version, record.model_dump_json()))
            current = db.execute("SELECT payload FROM records WHERE key=?", (key,)).fetchone()[0]
        return Record.model_validate_json(current) == record

    def keys(self):
        with connection(self.path) as db:
            return [row[0] for row in db.execute("SELECT key FROM records ORDER BY key")]

    def discard(self, key):
        with connection(self.path) as db:
            db.execute("DELETE FROM records WHERE key=?", (key,))
