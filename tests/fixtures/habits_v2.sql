-- Schema only, frozen from main at 32b68ef; contains no personal data.
-- Keep the original column order to exercise real pre-Macro upgrades.
CREATE TABLE habit_definitions (
        id TEXT PRIMARY KEY, name TEXT NOT NULL CHECK(trim(name)!=''),
        kind TEXT NOT NULL CHECK(kind IN ('study','check','quantity')),
        goal REAL NOT NULL CHECK(goal>0), unit TEXT NOT NULL DEFAULT '',
        created_on TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        term TEXT NOT NULL DEFAULT 'long' CHECK(term IN ('long','short')),
        position INTEGER NOT NULL DEFAULT 0
    );
CREATE UNIQUE INDEX habit_names ON habit_definitions(lower(name));
CREATE TABLE habit_daily_logs (
        log_date TEXT PRIMARY KEY, focused_minutes INTEGER NOT NULL DEFAULT 0 CHECK(focused_minutes>=0),
        break_minutes INTEGER NOT NULL DEFAULT 0 CHECK(break_minutes>=0),
        scripture_done INTEGER NOT NULL DEFAULT 0 CHECK(scripture_done IN (0,1)),
        revision INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    );
CREATE TABLE habit_logs (
        habit_id TEXT NOT NULL REFERENCES habit_definitions(id), log_date TEXT NOT NULL,
        value REAL NOT NULL CHECK(value>=0), revision INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        recorded_kind TEXT, recorded_goal REAL, recorded_unit TEXT,
        PRIMARY KEY(habit_id,log_date)
    );
CREATE INDEX habit_log_dates ON habit_logs(log_date);
CREATE TABLE legacy_habit_metadata (
        habit_id TEXT PRIMARY KEY REFERENCES habit_definitions(id) ON DELETE CASCADE,
        original_name TEXT NOT NULL, was_archived INTEGER NOT NULL
    );
CREATE TABLE habit_targets (
    habit_id TEXT NOT NULL REFERENCES habit_definitions(id) ON DELETE CASCADE,
    effective_date TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('study','check','quantity')),
    goal REAL NOT NULL CHECK(goal>0), unit TEXT NOT NULL,
    PRIMARY KEY(habit_id,effective_date)
);
PRAGMA user_version=2;
