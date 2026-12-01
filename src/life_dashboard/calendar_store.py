"""Calendar model and shared versioned SQLite storage foundation.

The filename and directory are independent of the checkout and Qt app metadata.
Every edit is an event-level transaction; unrelated saved entries are never replaced.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date, datetime
import os
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

from .state import Event, Occurrence, OccurrenceOverride
from .sqlite_store import data_write_lock
from .calendar_policy import CATEGORIES, DAY_GROUPS, default_urgency, effective_urgency, occurrence_sort_key

SCHEMA_VERSION = 7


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
    urgency: str = ""

    def __post_init__(self):
        if not self.urgency:
            self.urgency = default_urgency(self.kind)

    @property
    def category_info(self):
        return CATEGORIES[self.kind]

    @property
    def day_group(self):
        return effective_urgency(self.kind, self.urgency)

    @property
    def recurring(self):
        return CATEGORIES[self.kind][3] is not None

    def occurs_on(self, day):
        if self.kind == "ExamProject":
            return day == self.start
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
        return sorted(result, key=occurrence_sort_key)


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
    3: (
        "ALTER TABLE calendar_events ADD COLUMN urgency TEXT NOT NULL DEFAULT 'before_midnight'",
        """CREATE TABLE calendar_legacy_entries (
            source_id TEXT PRIMARY KEY,
            snapshot TEXT NOT NULL,
            close_event_id TEXT,
            migrated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
        )""",
    ),
    4: (
        """CREATE TABLE habit_daily_logs (
            log_date TEXT PRIMARY KEY,
            focused_minutes INTEGER NOT NULL DEFAULT 0 CHECK(focused_minutes >= 0),
            break_minutes INTEGER NOT NULL DEFAULT 0 CHECK(break_minutes >= 0),
            scripture_done INTEGER NOT NULL DEFAULT 0 CHECK(scripture_done IN (0,1)),
            revision INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
        )""",
    ),
    5: (
        """CREATE TABLE habit_definitions (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL CHECK(length(trim(name)) > 0),
            kind TEXT NOT NULL CHECK(kind IN ('study','check','quantity')),
            goal REAL NOT NULL CHECK(goal > 0),
            unit TEXT NOT NULL DEFAULT '',
            archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)),
            created_on TEXT NOT NULL,
            revision INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
        )""",
        "CREATE UNIQUE INDEX active_habit_names ON habit_definitions(lower(name)) WHERE archived=0",
        """INSERT INTO habit_definitions(id,name,kind,goal,unit,created_on)
           VALUES('study','Study Time','study',480,'minutes',
               COALESCE((SELECT min(log_date) FROM habit_daily_logs),date('now','localtime'))),
                 ('scripture','Scripture Study','check',1,'10-minute goal',
               COALESCE((SELECT min(log_date) FROM habit_daily_logs),date('now','localtime')))""",
        """CREATE TABLE habit_logs (
            habit_id TEXT NOT NULL REFERENCES habit_definitions(id),
            log_date TEXT NOT NULL,
            value REAL NOT NULL CHECK(value >= 0),
            revision INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            PRIMARY KEY(habit_id,log_date)
        )""",
        "CREATE INDEX habit_log_dates ON habit_logs(log_date)",
    ),
    6: (
        "ALTER TABLE habit_logs ADD COLUMN recorded_kind TEXT",
        "ALTER TABLE habit_logs ADD COLUMN recorded_goal REAL",
        "ALTER TABLE habit_logs ADD COLUMN recorded_unit TEXT",
        """UPDATE habit_logs SET
           recorded_kind=(SELECT kind FROM habit_definitions WHERE id=habit_id),
           recorded_goal=(SELECT goal FROM habit_definitions WHERE id=habit_id),
           recorded_unit=(SELECT unit FROM habit_definitions WHERE id=habit_id)""",
        """INSERT INTO habit_logs(habit_id,log_date,value,recorded_kind,recorded_goal,recorded_unit)
           SELECT 'scripture',log_date,scripture_done,'check',1,'10-minute goal'
           FROM habit_daily_logs WHERE EXISTS(SELECT 1 FROM habit_definitions WHERE id='scripture')
           ON CONFLICT(habit_id,log_date) DO NOTHING""",
        """UPDATE habit_definitions SET created_on=min(created_on,
           COALESCE((SELECT min(log_date) FROM habit_logs WHERE habit_id=habit_definitions.id),created_on),
           CASE WHEN id='study' THEN COALESCE((SELECT min(log_date) FROM habit_daily_logs),created_on) ELSE created_on END)""",
    ),
    # v7 identifies a Calendar-owned file. The verified split copies Calendar
    # tables into a new file; it never drops tables from the combined original.
    7: (),
}


class CalendarStore:
    def __init__(self, path=None, *, _legacy=False, _staged=False):
        self.path = Path(path) if path is not None else database_path()
        self.schema_version = 6 if _legacy else SCHEMA_VERSION
        self.legacy_mode = _legacy
        if not _legacy and not _staged:
            from .storage_migration import prepare_databases
            prepare_databases(self.path)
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
        with data_write_lock(self.path):
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                yield
                self.connection.execute('COMMIT')
            except Exception:
                if self.connection.in_transaction:
                    self.connection.execute('ROLLBACK')
                raise

    def _migrate(self):
        version = self.connection.execute("PRAGMA user_version").fetchone()[0]
        if version > self.schema_version:
            raise StoreError(f"This calendar uses schema {version}; this version supports up to {self.schema_version}. Update the app. The database was not changed.")
        if not self.legacy_mode and 4 <= version <= 6:
            raise StoreError('Legacy storage preparation did not finish. Original retained; no tables were removed.')
        tables = self.connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
        if version == 0 and tables:
            raise StoreError("An unrecognized, unversioned database already exists here. It was left unchanged; no empty calendar was substituted.")
        expected = {"calendar_events": {"id", "title", "category", "start_date", "end_date", "time", "revision", "created_at", "updated_at"}}
        if version >= 2:
            expected.update({"calendar_exclusions": {"event_id", "original_date"},
                             "calendar_overrides": {"event_id", "original_date", "date", "time"}})
        if version >= 3:
            expected["calendar_events"].add("urgency")
            expected["calendar_legacy_entries"] = {"source_id", "snapshot", "close_event_id", "migrated_at"}
        if 4 <= version < 7:
            expected["habit_daily_logs"] = {"log_date", "focused_minutes", "break_minutes", "scripture_done", "revision", "created_at", "updated_at"}
        if 5 <= version < 7:
            expected["habit_definitions"] = {"id", "name", "kind", "goal", "unit", "archived", "created_on", "revision", "created_at", "updated_at"}
            expected["habit_logs"] = {"habit_id", "log_date", "value", "revision", "created_at", "updated_at"}
        if version == 6:
            expected["habit_logs"].update({"recorded_kind", "recorded_goal", "recorded_unit"})
        if version:
            for table, columns in expected.items():
                actual = {row["name"] for row in self.connection.execute(f"PRAGMA table_info({table})")}
                if not columns <= actual:
                    raise StoreError(f"The existing calendar schema is incomplete or unrecognized ({table}). It was left unchanged.")
        if version == self.schema_version:
            return
        if version > 0:
            # SQLite backup includes committed journal/WAL contents. A failure aborts migration.
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup = self.path.with_name(f"calendar.before-v{version}-to-v{self.schema_version}-{stamp}-{uuid4().hex[:8]}.sqlite3")
            with closing(sqlite3.connect(backup)) as destination:
                self.connection.backup(destination)
        with self.transaction():
            # Another instance may have completed the upgrade while we were backing up.
            version = self.connection.execute("PRAGMA user_version").fetchone()[0]
            if version > self.schema_version:
                raise StoreError("A newer app upgraded this database. Reopen with the newer app.")
            for target in range(version + 1, self.schema_version + 1):
                if not self.legacy_mode and target in (4,5,6):
                    continue  # Habit schemas only belong in the legacy upgrade copy.
                for statement in MIGRATIONS[target]:
                    self.connection.execute(statement)
                if target == 3:
                    self._upgrade_event_types()
                self.connection.execute(f"PRAGMA user_version = {target}")

    def _upgrade_event_types(self):
        """Normalize legacy red types, retaining a recoverable original snapshot."""
        life_types = [key for key, info in CATEGORIES.items() if info[0] == "Life"]
        self.connection.execute(
            f"UPDATE calendar_events SET urgency='life' WHERE category IN ({','.join('?' for _ in life_types)})", life_types)
        rows = self.connection.execute("SELECT * FROM calendar_events WHERE category IN ('Test','Project')").fetchall()
        for row in rows:
            exclusions = [dict(r) for r in self.connection.execute("SELECT * FROM calendar_exclusions WHERE event_id=?", (row["id"],))]
            overrides = [dict(r) for r in self.connection.execute("SELECT * FROM calendar_overrides WHERE event_id=?", (row["id"],))]
            close_id = uuid4().hex if row["category"] == "Test" and row["end_date"] != row["start_date"] else None
            snapshot = json.dumps({"event": dict(row), "exclusions": exclusions, "overrides": overrides}, ensure_ascii=False)
            self.connection.execute("INSERT INTO calendar_legacy_entries(source_id,snapshot,close_event_id) VALUES(?,?,?)",
                                    (row["id"], snapshot, close_id))
            self.connection.execute(
                "UPDATE calendar_events SET category='ExamProject', end_date=start_date, revision=revision+1 WHERE id=?", (row["id"],))
            if close_id:
                self.connection.execute(
                    """INSERT INTO calendar_events(id,title,category,start_date,end_date,time,created_at,updated_at,urgency)
                       VALUES(?,?,'ExamProject',?,?,?,?,?,'before_midnight')""",
                    (close_id, row["title"], row["end_date"], row["end_date"], row["time"], row["created_at"], row["updated_at"]))
                # Endpoint exceptions, if present, belong to the independent closing entry.
                for table in ("calendar_exclusions", "calendar_overrides"):
                    self.connection.execute(f"UPDATE {table} SET event_id=? WHERE event_id=? AND original_date=?",
                                            (close_id, row["id"], row["end_date"]))

    @staticmethod
    def validate(entry):
        if not entry.title.strip():
            raise ValueError("Enter an event title.")
        if entry.kind not in CATEGORIES:
            raise ValueError("Unknown event category. No data was changed.")
        if entry.end < entry.start:
            raise ValueError("The ending date must be on or after the starting date.")
        if entry.kind != "Multi-day" and entry.end != entry.start:
            raise ValueError("This category has a single start/due date.")
        if entry.urgency not in {key for key, _, _ in DAY_GROUPS}:
            raise ValueError("Choose a valid day group.")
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
                                      row["time"], id=row["id"], revision=row["revision"], urgency=row["urgency"])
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
        if entry.revision and self._todo_change(entry,'save'):
            entry.revision+=1
            return
        with self.transaction():
            if entry.revision == 0:
                self.connection.execute(
                    "INSERT INTO calendar_events(id,title,category,start_date,end_date,time,urgency) VALUES(?,?,?,?,?,?,?)",
                    (entry.id, entry.title.strip(), entry.kind, entry.start.isoformat(), entry.end.isoformat(), entry.time, entry.urgency))
            else:
                result = self.connection.execute(
                    """UPDATE calendar_events SET title=?, category=?, start_date=?, end_date=?, time=?, urgency=?,
                        revision=revision+1, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                        WHERE id=? AND revision=?""",
                    (entry.title.strip(), entry.kind, entry.start.isoformat(), entry.end.isoformat(), entry.time, entry.urgency, entry.id, entry.revision))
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
        if self._todo_change(entry,'delete'):return
        self._delete(entry)

    def complete(self,entry):
        if self._todo_change(entry,'complete'):return
        self._delete(entry)

    def _todo_change(self,entry,action):
        path=self.path.with_name('todos.sqlite3')
        if not path.is_file():return False
        from .todo_store import TodoStore
        with closing(TodoStore(path)) as todos:return todos.calendar_change(entry,self,action)

    def _delete(self,entry):
        with self.transaction():
            result = self.connection.execute("DELETE FROM calendar_events WHERE id=? AND revision=?", (entry.id, entry.revision))
            if result.rowcount != 1:
                raise ConflictError("This entry changed elsewhere. Reload and try again; nothing was deleted.")

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
