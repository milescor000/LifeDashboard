# Roadmap

This is a high-level sequence for building LifeDashboard while requirements are still being gathered.

Current focus: finalize the independent Calendar-only prototype and its SQLite
storage foundation before integrating the other dashboard tabs. The earlier
multi-tab prototype remains available with in-memory data.

## 1. Finish initial product decisions

- Resolve the open questions in [requirements.md](requirements.md).
- Agree on the main-page layout and calendar views.

## 2. Calendar storage foundation

- [x] Use local SQLite at a stable per-user application data path outside the
  repository: `LifeDashboard/calendar.sqlite3`. Reopen saved entries across
  application updates, source-folder replacements, and branches.
- [x] Implement schema version 1 (`calendar_events`) and version 2 (recurring
  `calendar_exclusions`, `calendar_overrides`, and moved-date index), tracked
  by `PRAGMA user_version`. See [schema requirements](requirements.md#sqlite-calendar-storage)
  and the canonical migrations in [calendar_store.py](../src/life_dashboard/calendar_store.py).
- [x] Save entry changes and recurring exceptions atomically, with stable IDs,
  foreign keys, timestamps, and revision checks against stale edits.
- [x] Back up existing versioned databases before upgrades; abort on backup
  failure, roll back failed migrations, and refuse unsupported or unrecognized
  schemas without replacing existing data.
- [x] Verify first-run emptiness, reopening/editing/deletion, recurring
  exceptions, backups, rollback, and stale-write protection using temporary
  databases; keep populated databases and migration backups out of Git.
- [ ] Continue refining the Calendar UI through desktop use while preserving
  saved entries and the established database location.
- [ ] Add future schema changes as ordered, non-destructive migrations with
  backup and data-retention checks; do not reset calendar data to upgrade.

## 3. Build the first usable dashboard

- [ ] Integrate the finalized Calendar widgets and storage layer into the
  normal sidebar layout without relocating the database or discarding entries.
- [ ] Connect Dashboard calendar views and To-dos to the same saved calendar
  records. The Calendar-only launcher's brown entries currently stand alone.
- [ ] Bring the existing study-time, scripture-study, other habits, quotes,
  project next steps, and statistics interfaces into the integrated dashboard.
- [ ] Design persistent schemas for those additional features only when their
  integration is undertaken. Extend the versioned database without rewriting
  or deleting existing calendar records; their current prototype state remains
  in memory until then.
- [ ] Keep event colors and habit goals readable and easy to use.

## 4. Refine and package

- Improve usability based on actual use.
- Keep setup, database-location, schema, and migration instructions current.
- Add user-facing full backup/restore and CSV export in a later phase, with an
  explicit import action. Existing pre-migration backups only protect upgrades.
- Prepare a convenient way to run the app on the laptop.
