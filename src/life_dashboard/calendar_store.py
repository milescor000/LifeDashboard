"""Calendar-only model and versioned SQLite storage.

The filename and directory are independent of the checkout and Qt app metadata.
Every edit is an event-level transaction; unrelated saved entries are never replaced.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
import os
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

from .state import EVENT_TYPES, Event, Occurrence, OccurrenceOverride

SCHEMA_VERSION = 2
CATEGORIES = dict(EVENT_TYPES)
CATEGORIES["Test"] = ("School", "Test / open–close range", "#ff7878", None)


def database_path():
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        if not root.is_absolute():
            root = Path.home() / "AppData" / "Local"
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        candidate = Path(os.environ.get("XDG_DATA_HOME", ""))
        root = candidate if candidate.is_absolute() else Path.home() / ".local" / "share"
    return root / "LifeDashboard" / "calendar.sqlite3"


@dataclass
class CalendarEntry(Event):
    revision: int = 0

    def occurs_on(self, day):
        if self.kind == "Test":
            return self.start <= day <= self.end
        return super().occurs_on(day)


class CalendarData:
    """Only calendar entries; no dashboard state or unrelated tabs."""
    def __init__(self, entries=()):
        self.events = list(entries)

    def occurrences_on(self, day, group="All"):
        result = []
        for entry in self.events:
            if group != "All" and CATEGORIES[entry.kind][0] != group:
                continue
            if entry.occurs_on(day) and day not in entry.excluded:
                override = entry.overrides.get(day)
                if override is None or override.day == day:
                    result.append(Occurrence(entry, day, day))
            for original, override in entry.overrides.items():
                if original != day and override.day == day and original not in entry.excluded:
                    result.append(Occurrence(entry, original, day))
        return sorted(result, key=lambda occurrence: (occurrence.time, occurrence.title.casefold()))


class StoreError(Exception):
    """An error that must be shown without resetting or overwriting stored data."""


class ConflictError(StoreError):
    pass


MIGRATIONS = {
    1: (
        """CREATE TABLE calendar_events (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL CHECK(length(trim(title)) > 0),
            category TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            time TEXT NOT NULL DEFAULT '',
            revision INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
        )""",
    ),
    2: (
        """CREATE TABLE calendar_exclusions (
            event_id TEXT NOT NULL REFERENCES calendar_events(id) ON DELETE CASCADE,
            original_date TEXT NOT NULL,
            PRIMARY KEY(event_id, original_date)
        )""",
        """CREATE TABLE calendar_overrides (
            event_id TEXT NOT NULL REFERENCES calendar_events(id) ON DELETE CASCADE,
            original_date TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT,
            PRIMARY KEY(event_id, original_date)
        )""",
        "CREATE INDEX calendar_override_dates ON calendar_overrides(date)",
    ),
}


class CalendarStore:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else database_path()
        self.connection = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.connection = sqlite3.connect(self.path, isolation_level=None, timeout=5)
            self.connection.row_factory = sqlite3.Row
            self.connection.execute("PRAGMA foreign_keys = ON")
            self._migrate()
        except Exception:
            self.close()
            raise

    @contextmanager
    def transaction(self):
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.connection.execute("COMMIT")
        except Exception:
            if self.connection.in_transaction:
                self.connection.execute("ROLLBACK")
            raise

    def _migrate(self):
        version = self.connection.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise StoreError(f"This calendar uses schema {version}; this version supports up to {SCHEMA_VERSION}. Update the app. The database was not changed.")
        tables = self.connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
        if version == 0 and tables:
            raise StoreError("An unrecognized, unversioned database already exists here. It was left unchanged; no empty calendar was substituted.")
        expected = {"calendar_events": {"id", "title", "category", "start_date", "end_date", "time", "revision", "created_at", "updated_at"}}
        if version >= 2:
            expected.update({"calendar_exclusions": {"event_id", "original_date"},
                             "calendar_overrides": {"event_id", "original_date", "date", "time"}})
        if version:
            for table, columns in expected.items():
                actual = {row["name"] for row in self.connection.execute(f"PRAGMA table_info({table})")}
                if not columns <= actual:
                    raise StoreError(f"The existing calendar schema is incomplete or unrecognized ({table}). It was left unchanged.")
        if version == SCHEMA_VERSION:
            return
        if version > 0:
            # SQLite backup includes committed journal/WAL contents. A failure aborts migration.
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup = self.path.with_name(f"calendar.before-v{version}-to-v{SCHEMA_VERSION}-{stamp}-{uuid4().hex[:8]}.sqlite3")
            with sqlite3.connect(backup) as destination:
                self.connection.backup(destination)
        with self.transaction():
            # Another instance may have completed the upgrade while we were backing up.
            version = self.connection.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise StoreError("A newer app upgraded this database. Reopen with the newer app.")
            for target in range(version + 1, SCHEMA_VERSION + 1):
                for statement in MIGRATIONS[target]:
                    self.connection.execute(statement)
                self.connection.execute(f"PRAGMA user_version = {target}")

    @staticmethod
    def validate(entry):
        if not entry.title.strip():
            raise ValueError("Enter an event title.")
        if entry.kind not in CATEGORIES:
            raise ValueError("Unknown event category. No data was changed.")
        if entry.end < entry.start:
            raise ValueError("The ending date must be on or after the starting date.")
        if entry.kind not in ("Test", "Multi-day") and entry.end != entry.start:
            raise ValueError("This category has a single start/due date.")
        for value in (entry.time, *(override.time for override in entry.overrides.values())):
            if value:
                try:
                    parsed = datetime.strptime(value, "%H:%M")
                except ValueError as exc:
                    raise ValueError("Select a valid time.") from exc
                if parsed.strftime("%H:%M") != value:
                    raise ValueError("Time must use HH:MM format.")

    def list_entries(self):
        # One read snapshot keeps events and their exceptions consistent across writers.
        self.connection.execute("BEGIN")
        try:
            entries = {}
            for row in self.connection.execute("SELECT * FROM calendar_events ORDER BY start_date, id"):
                entry = CalendarEntry(row["title"], date.fromisoformat(row["start_date"]),
                                      date.fromisoformat(row["end_date"]), row["category"],
                                      row["time"], id=row["id"], revision=row["revision"])
                entries[entry.id] = entry
            for row in self.connection.execute("SELECT * FROM calendar_exclusions"):
                entries[row["event_id"]].excluded.add(date.fromisoformat(row["original_date"]))
            for row in self.connection.execute("SELECT * FROM calendar_overrides"):
                entries[row["event_id"]].overrides[date.fromisoformat(row["original_date"])] = OccurrenceOverride(date.fromisoformat(row["date"]), row["time"])
            for entry in entries.values():
                self.validate(entry)
            self.connection.execute("COMMIT")
            return list(entries.values())
        except Exception:
            if self.connection.in_transaction:
                self.connection.execute("ROLLBACK")
            raise

    def save(self, entry):
        self.validate(entry)
        with self.transaction():
            if entry.revision == 0:
                self.connection.execute(
                    "INSERT INTO calendar_events(id,title,category,start_date,end_date,time) VALUES(?,?,?,?,?,?)",
                    (entry.id, entry.title.strip(), entry.kind, entry.start.isoformat(), entry.end.isoformat(), entry.time))
            else:
                result = self.connection.execute(
                    """UPDATE calendar_events SET title=?, category=?, start_date=?, end_date=?, time=?,
                        revision=revision+1, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                        WHERE id=? AND revision=?""",
                    (entry.title.strip(), entry.kind, entry.start.isoformat(), entry.end.isoformat(), entry.time, entry.id, entry.revision))
                if result.rowcount != 1:
                    raise ConflictError("This entry changed in another window or app. Reload and try again; your stored entry was not overwritten.")
            self.connection.execute("DELETE FROM calendar_exclusions WHERE event_id=?", (entry.id,))
            self.connection.execute("DELETE FROM calendar_overrides WHERE event_id=?", (entry.id,))
            self.connection.executemany("INSERT INTO calendar_exclusions VALUES(?,?)",
                                        [(entry.id, day.isoformat()) for day in entry.excluded])
            self.connection.executemany("INSERT INTO calendar_overrides VALUES(?,?,?,?)",
                                        [(entry.id, original.isoformat(), override.day.isoformat(), override.time)
                                         for original, override in entry.overrides.items()])
        entry.revision += 1

    def delete(self, entry):
        with self.transaction():
            result = self.connection.execute("DELETE FROM calendar_events WHERE id=? AND revision=?", (entry.id, entry.revision))
            if result.rowcount != 1:
                raise ConflictError("This entry changed elsewhere. Reload and try again; nothing was deleted.")

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
