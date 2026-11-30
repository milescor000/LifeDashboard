"""Habits-owned schema, independent of calendar schema versions."""
HABIT_SCHEMA_VERSION = 3
HABIT_TABLES = ('habit_definitions', 'habit_daily_logs', 'habit_logs', 'legacy_habit_metadata', 'habit_targets')
SCHEMA = (
    """CREATE TABLE habit_definitions (
        id TEXT PRIMARY KEY, name TEXT NOT NULL CHECK(trim(name)!=''),
        kind TEXT NOT NULL CHECK(kind IN ('study','check','quantity')),
        goal REAL NOT NULL CHECK(goal>0), goal_mode TEXT NOT NULL DEFAULT 'min' CHECK(goal_mode IN ('min','max','range','check')),
        goal_max REAL, unit TEXT NOT NULL DEFAULT '',
        created_on TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        term TEXT NOT NULL DEFAULT 'long' CHECK(term IN ('long','short')),
        position INTEGER NOT NULL DEFAULT 0
    )""",
    'CREATE UNIQUE INDEX habit_names ON habit_definitions(lower(name))',
    """CREATE TABLE habit_daily_logs (
        log_date TEXT PRIMARY KEY, focused_minutes INTEGER NOT NULL DEFAULT 0 CHECK(focused_minutes>=0),
        break_minutes INTEGER NOT NULL DEFAULT 0 CHECK(break_minutes>=0),
        scripture_done INTEGER NOT NULL DEFAULT 0 CHECK(scripture_done IN (0,1)),
        revision INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    )""",
    """CREATE TABLE habit_logs (
        habit_id TEXT NOT NULL REFERENCES habit_definitions(id), log_date TEXT NOT NULL,
        value REAL NOT NULL CHECK(value>=0), revision INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        recorded_kind TEXT, recorded_goal REAL, recorded_goal_mode TEXT, recorded_goal_max REAL, recorded_unit TEXT,
        PRIMARY KEY(habit_id,log_date)
    )""",
    'CREATE INDEX habit_log_dates ON habit_logs(log_date)',
    """CREATE TABLE legacy_habit_metadata (
        habit_id TEXT PRIMARY KEY REFERENCES habit_definitions(id) ON DELETE CASCADE,
        original_name TEXT NOT NULL, was_archived INTEGER NOT NULL
    )""",
)

TARGET_SCHEMA = """CREATE TABLE habit_targets (
    habit_id TEXT NOT NULL REFERENCES habit_definitions(id) ON DELETE CASCADE,
    effective_date TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('study','check','quantity')),
    goal REAL NOT NULL CHECK(goal>0), goal_mode TEXT NOT NULL DEFAULT 'min' CHECK(goal_mode IN ('min','max','range','check')),
    goal_max REAL, unit TEXT NOT NULL,
    PRIMARY KEY(habit_id,effective_date)
)"""


def seed_target_history(connection):
    """Retain v1 completion results, including older recorded targets/types."""
    connection.execute("""INSERT INTO habit_targets(habit_id,effective_date,kind,goal,goal_mode,goal_max,unit)
                          SELECT id,created_on,kind,goal,CASE WHEN kind='check' THEN 'check' ELSE 'min' END,NULL,unit
                          FROM habit_definitions WHERE true ON CONFLICT DO NOTHING""")
    # Restore the definition after each old recorded day, then give the saved
    # day's own metadata precedence. Adjacent logged days therefore stay exact.
    connection.execute("""INSERT INTO habit_targets(habit_id,effective_date,kind,goal,goal_mode,goal_max,unit)
        SELECT l.habit_id,date(l.log_date,'+1 day'),d.kind,d.goal,d.goal_mode,d.goal_max,d.unit
        FROM habit_logs l JOIN habit_definitions d ON d.id=l.habit_id
        WHERE date(l.log_date,'+1 day') IS NOT NULL ON CONFLICT DO NOTHING""")
    connection.execute("""INSERT INTO habit_targets(habit_id,effective_date,kind,goal,goal_mode,goal_max,unit)
        SELECT l.habit_id,l.log_date,COALESCE(l.recorded_kind,d.kind),
               COALESCE(l.recorded_goal,d.goal),COALESCE(l.recorded_goal_mode,d.goal_mode),
               COALESCE(l.recorded_goal_max,d.goal_max),COALESCE(l.recorded_unit,d.unit)
        FROM habit_logs l JOIN habit_definitions d ON d.id=l.habit_id WHERE true
        ON CONFLICT(habit_id,effective_date) DO UPDATE SET
        kind=excluded.kind,goal=excluded.goal,goal_mode=excluded.goal_mode,
        goal_max=excluded.goal_max,unit=excluded.unit""")
