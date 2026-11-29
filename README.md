# LifeDashboard

A Python-based laptop dashboard for keeping habits, calendar events, and important personal information easy to see and update.

## Habit-tracking prototype on `feature/habit-tracking-prototype`

This branch is based on `main` at `18c6fe4`, which contains the latest
calendar prototype and its automatic Life grouping. The runnable prototype has
**exactly three sections: Dashboard, Calendar, and Habits**. The earlier legacy
UI files are retained but are not loaded by this prototype. No Quotes, Projects,
Statistics, or other unfinished tabs are included in its navigation.

### Run Dashboard / Calendar / Habits

Close any older LifeDashboard instance before installing the update. Open the
extracted folder containing `pyproject.toml` in VS Code. Windows PowerShell:

```powershell
py -m venv "$env:USERPROFILE\ld-venv"
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m pip install -e .
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m life_dashboard
```

macOS / Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m life_dashboard
```

After installation, `life-dashboard` or `python -m life_dashboard.habit_app`
opens the same three-section prototype. The existing standalone calendar
still works with `python -m life_dashboard.calendar_app` or `life-calendar`.

### Manually verify habits and restart behavior

1. **Dashboard:** inspect today's study-progress, break-balance, scripture,
   cards. Click a card's text/background to open today's Habits. Use the
   Dashboard's +50-minute focus and +10-minute break buttons to log homework
   periods directly. The scripture checkbox also saves today's check-in.
2. **Calendar:** confirm your existing entries reopen. Create a new entry for
   a date in this week or next week and return to Dashboard. The two separate
   schedule sections show Sunday through Saturday for each week, with the same
   colors, urgency ordering, and title-only untimed labels as Calendar. Each
   schedule has its own Open Calendar button, which opens the corresponding
   week. Use This week ↓ / Next week ↓ to jump between the two sections.
   Date/event clicks, completion, and moves use the Calendar's controls. Existing Week/Month views, colors, three School urgency
   choices, automatic Life grouping, editing, dragging, and recurrence remain
   available. A new database has no seeded entries.
3. **Habits:** press `+50 min focus`. Focus and credited time become 50 minutes;
   earned break credit and balance become 10 minutes. Unused earned credit
   does not count toward the goal. Press `+10 min break`: credited time becomes
   60 minutes, logged breaks become 10, and balance returns to zero. Eight logs
   of each reach 480 credited minutes. Breaks logged before earning credit are
   allowed, producing negative balances.
4. Check Scripture Study after completing its 10-minute daily goal. This is a
   done/not-done check-in, synchronized between Dashboard and Habits. There is
   no study/break session timer and no automatic duration logging.
5. Use **Log date** or click a **Saved dates** row to review earlier entries.
   The date is clearly labeled; manual controls/check-in affect that selected
   date only. Future dates are disabled. Historical dates may be backfilled.
   Dashboard always shows today. A day with no logs has zero credit/balance;
   previous credits or deficits never carry forward.
6. **Corrections:** Undo 50 min focus removes one period and its 10-minute
   earned break credit; Undo 10 min break removes one logged break. Progress and
   balance update immediately in Dashboard and Habits. Undo is disabled at zero
   and the database also rejects missing periods. Removing used credit may make
   the balance negative; it does not remove breaks that actually happened.
   A confirmation message in the status bar describes each successful undo.
7. **Custom habits:** Habits shows a slot count including Study Time and
   Scripture Study (the two fixed built-ins). Use Add Habit to create a daily
   done/not-done or quantity habit with a positive goal and optional unit.
   Custom checkboxes save immediately; quantity values use Save total for the
   selected date. Edit names/goals/units; tracking type stays fixed so old values
   are not reinterpreted. Goal/unit edits leave recorded values unchanged.
8. **20-slot limit:** At 20 active habits Add Habit is disabled and a visible
   message explains why. Archive a custom habit to free a slot; its definition
   and all dated logs remain saved. Enable Show archived habits to review them
   and restore when there is a free slot. A conflicting active name must be
   changed before restoring. Built-in habits cannot be archived. Archived
   definitions do not consume active slots.
9. Close the app completely, relaunch it, and confirm the calendar entries,
   today's totals/check-in, custom definitions/values, and earlier dates remain
   available. The data path
   is independent of the source folder, branch, or virtual environment.

### Shared SQLite storage and schema version 5

Calendar and habits use the same **LifeDashboard/calendar.sqlite3** file,
outside the repository, at the stable location documented below:

- Windows: `%LOCALAPPDATA%\LifeDashboard\calendar.sqlite3`.
- macOS: `~/Library/Application Support/LifeDashboard/calendar.sqlite3`.
- Linux: `$XDG_DATA_HOME/LifeDashboard/calendar.sqlite3`, defaulting to
  `~/.local/share/LifeDashboard/calendar.sqlite3` for an unset/relative XDG path.

Use **Data location** in the sidebar or `python -m life_dashboard --print-db-path`
to see the exact path (the command does not open or create the database).

Schema version 4 introduced `habit_daily_logs`: a primary-key `log_date`
(local ISO date), nonnegative `focused_minutes` and `break_minutes`, boolean
`scripture_done`, `revision`, and UTC creation/update timestamps. Existing
calendar tables, entry IDs, recurring exceptions, and upgrade snapshots are
unchanged. Goal credit and break balances are derived from the raw daily values,
not copied from another date. Habit increments are atomic SQL updates, so
another app instance's focus/break logs are not silently overwritten.

**Version 5** adds `habit_definitions` and `habit_logs` plus active-name and
log-date indexes. Definitions keep stable IDs, tracking kind, goal, unit,
archival state, creation date, revision, and timestamps. The two built-in
configuration rows map to existing `habit_daily_logs` fields: no saved study or
scripture data is copied, cleared, or rewritten. Custom logs store a nonnegative
value per habit/date. Archiving preserves those rows. The 20-active-habit limit
is checked inside the same transaction as adding/restoring a definition.
Custom-only log dates also appear in saved-date history.

The pre-version-5 calendar tables and `habit_daily_logs` are left unchanged.
Both logging and correction of focus/break counters use guarded SQL updates;
undo cannot make a logged total negative, including across two app instances.

Upgrades of existing versioned databases make a SQLite-consistent backup beside
the database **before** migrating. A version-4 upgrade creates a
`calendar.before-v4-to-v5-<timestamp>-<suffix>.sqlite3` backup. Failure rolls back;
backup failure aborts the upgrade. Newer or unrecognized schemas are refused
instead of reset. There is no sample personal data, sync, or export feature.
Do not commit the populated database or backups.

After upgrading, use a schema-5-compatible build. Earlier branch builds that
only understand schema 3/4 will refuse the upgraded file; they do not downgrade
it. The calendar-only launcher on this branch supports schema 5 and preserves
habit records when adding/editing/deleting calendar entries.

The requirements, decisions, and roadmap documents remain unchanged by request.
This README describes the prototype additions. The old in-memory UI has no
persisted habits to import automatically.

### Verification for this prototype

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
python -m compileall -q src/life_dashboard tests
git diff --check
```

On Windows or a graphical desktop, omit the `QT_QPA_PLATFORM=offscreen` prefix
and use your environment's Python. Checks use temporary databases, never the
real user file. They cover version-3 migration/backup/rollback, unchanged
calendar rows and exceptions, daily accounting and rollover, concurrent logs,
clickable cards, historical review, UI window restart, and a fresh-process
save/reopen of both calendar and habit records. Additional checks cover the
20-slot limit, archived logs, custom definitions/values after restart, guarded
undo, and the exact Sunday–Saturday boundaries of both Dashboard schedules.

## Calendar-only prototype on `feature/calendar-prototype`

This branch adds an independent **Calendar-only** PySide6 / Qt Widgets launcher
with local SQLite storage. It does not open or implement the other tabs. The
original multi-tab in-memory prototype and its files remain available below.
The SQLite requirements and schema are documented in [requirements.md](docs/requirements.md),
the design choices in [decisions.md](docs/decisions.md), and completed/future
storage work in [roadmap.md](docs/roadmap.md). Those planning documents remain
unchanged for this refinement. The calendar interaction and version-3 foundation
are described below; this habit branch extends the shared schema to version 5
as described above. The older in-memory UI files are unchanged.

### Run the Calendar prototype

Extract/open the folder containing `pyproject.toml` in VS Code. On Windows
PowerShell, run each line separately:

```powershell
py -m venv "$env:USERPROFILE\ld-venv"
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m pip install -e .
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m life_dashboard.calendar_app
```

On macOS / Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m life_dashboard.calendar_app
```

`life-calendar` also works with the virtual environment activated. Python 3.10+
and a graphical desktop are required. This is a different launcher from
`python -m life_dashboard`, which opens Dashboard / Calendar / Habits on this branch.

### Try the Calendar independently

1. First use starts empty. Subsequent runs reopen your saved calendar. Week
   opens Sunday–Saturday; switch to Month or navigate with Previous/Today/Next.
2. Click a date in either view: a new entry opens with that date preselected.
   Select School or Life categories and optionally include a time. Untimed
   labels show only the title. Canceling a form writes nothing.
3. Add differently colored entries on the same date. All shows both groups;
   use School/Life to filter. Month has one colored marker per occurrence;
   click a marker for that date's list, or use View date. Crowded dates scroll.
4. Click a Week event or a selected-day event label to edit its title, time,
   category (fixed for an existing recurring series), and date/range. Use the
   editor's Delete action to remove it. A completion checkbox also removes the
   active entry/occurrence. Changes save immediately after a successful action.
5. Choose the single red **Exams & projects** type. Create one entry for an
   exam's opening date and another for its closing date; each appears only on
   its own selected date. There is no range control for this type. Only gray
   Multi-day Life entries span a range. A brown scheduled To-do uses its planned
   work day; this launcher has no to-do-management tab.
   Every event-type menu option uses its associated color on a dark background,
   including while selected.
6. Weekly/biweekly/monthly Life recurrence, per-occurrence completion/deletion,
   series deletion, title edits for the series, and one-occurrence/series time
   edits remain supported. Monthly dates absent from a month are skipped.
7. Drag an event or Month marker onto another date. A recurring move affects
   only that occurrence; a gray Multi-day event shifts its full range,
   preserving duration. The date fields in the editor also let you move
   across weeks/months.
8. Close and reopen the Calendar launcher to verify saved entries, edits,
   deletions, and recurring exceptions survive. Replacing the downloaded source
   folder or switching branches does not relocate or clear the database.
9. For School entries, choose **Day group**: `1 - Before Midnight`,
   `2 - At Midnight`, or `3 - In Class`. Life categories are automatically placed
   in the bottom group, with no Life option in the dropdown. Week blocks and selected-date
   lists group entries from top to bottom: Before midnight (usually before
   class), Due at midnight, In class, then Life. Empty groups are omitted.
   This also places older Life entries in the bottom group without migrating
   or rewriting their saved records. School entries retain their saved groups;
   an old School entry explicitly assigned to the bottom group stays there
   until you choose one of the three options and save it.
   Within each group, types use one consistent color order, and each type's
   timed events precede its untimed events, sorted by time. Month markers use
   the same ordering. Changing an entry's type to Life automatically uses the
   bottom group; changing it back to School restores a valid School choice.

### Adjust day grouping and color/type order

Edit **DAY_GROUPS** and **EVENT_TYPE_ORDER** in
[src/life_dashboard/calendar_policy.py](src/life_dashboard/calendar_policy.py).
Their tuple order controls display priority; keep the stored keys stable.
The initial color/type order is blue homework, red exams/projects, orange
planned work, yellow organization, white one-time, green weekly, pink biweekly,
purple monthly, gray multi-day, and brown to-do. Equal type/time entries use
title and stable IDs as tie breakers. No database migration is needed just to
reorder these settings. Categories and group defaults live in that same module.

### Stable local database location

The Calendar launcher always uses **LifeDashboard/calendar.sqlite3** under the
operating system's per-user data directory, independent of the branch, source
folder, working directory, virtual environment, and Qt application title:

| OS | Location |
|---|---|
| Windows | `%LOCALAPPDATA%\LifeDashboard\calendar.sqlite3` (normally `C:\Users\<you>\AppData\Local\LifeDashboard\calendar.sqlite3`) |
| macOS | `~/Library/Application Support/LifeDashboard/calendar.sqlite3` |
| Linux | `$XDG_DATA_HOME/LifeDashboard/calendar.sqlite3`, or `~/.local/share/LifeDashboard/calendar.sqlite3` when XDG_DATA_HOME is unset/relative |

Use **Database location** in the window, or print the exact path without
creating/opening the database:

```powershell
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m life_dashboard.calendar_app --print-db-path
```

No populated database, sample personal events, or user records are committed.
The older in-memory app has no saved events to import automatically. This
launcher saves only calendar entries; the other prototype's habits, quotes,
and projects are unaffected. There is no device sync or user export feature.

### Schema and data protection

- `PRAGMA user_version` tracks the SQLite schema. Version 1 creates
  `calendar_events` (stable ID, title, category key, inclusive dates, optional
  time, revision, and timestamps). Version 2 adds `calendar_exclusions` and
  `calendar_overrides` for recurring occurrences, plus a date index. Child rows
  refer to the event ID with foreign keys. **Version 3** adds the saved `urgency`
  group and `calendar_legacy_entries` recovery snapshots for converted red types.
- During the version-3 upgrade, existing Test/Project records become the combined
  single-date type. A previous multi-date Test becomes independent opening and
  closing entries, retaining its title and time on both; a same-date Test or a
  Project remains one entry. The original entry ID stays with the opening entry;
  the closing entry has its own ID. Intermediate exam dates no longer appear.
  Original records (including old ranges, timestamps, and exceptions) remain
  archived in SQLite, and a full pre-upgrade backup is made first. Other event
  records and recurring exceptions are preserved. Existing Life entries default
  to the Life group; School entries default to Before midnight.
  The recovery snapshots are retained even if a converted event is later deleted;
  they are internal upgrade protection, not a user-visible event history.
- This branch supports schema 5; older builds that support only schema 1/2/3/4
  refuse newer database files. They do not downgrade or reset them.
- Migrations run in a transaction. Every upgrade of an already versioned
  database first makes a SQLite-consistent backup beside the database, named
  `calendar.before-v<old>-to-v<new>-<timestamp>-<suffix>.sqlite3`. Backup failure
  aborts the upgrade. A failed migration rolls back; the old file is not reset.
- Newer/unknown schema versions and unrecognized unversioned databases are
  refused with an error instead of being overwritten. Category keys and the
  database filename are stable identifiers for future migrations; the version-3
  Test/Project conversion is explicit and retains recovery copies.
- Entry changes and their recurring exceptions commit together; only the
  affected entry is changed. Revision checks refuse stale saves/deletes from
  another open window, and unrelated entries are preserved. Use Reload after
  closing a stale editor. Errors are shown rather than pretending a save worked.
- Automatic migration backups contain private calendar data and stay outside
  the repository. Do not commit or share the populated database or backups.

### Calendar verification

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
```

On a desktop, omit `QT_QPA_PLATFORM=offscreen` and use your installed interpreter.
Calendar tests use temporary databases, not the real per-user calendar. They
cover fresh schema creation, reopen/edit/delete, categories and date behavior,
recurring exceptions, versioned upgrade/backup and failure rollback, newer
schema rejection, stale-write protection, version-3 conversion/rollback,
urgency/type/time ordering, colored menus, and calendar-only UI interactions.

## Original multi-tab prototype (in-memory)

The following describes the original launcher, not the persistent Calendar-only
launcher above. Its behavior has not been expanded for this branch.

## Planned first version

- Main page with the current date and a live 12-hour clock.
- Calendar for school and personal events, following the existing color key.
- Current-week / next-week calendar on the Dashboard.
- Habit tracking and Week/Month completion grids.
- Quotes with a daily Dashboard selection, and active project next steps.
- A dedicated to-do list with priority ordering and calendar scheduling.

See [the requirements](docs/requirements.md) for the current working specification and open questions. See the [roadmap](docs/roadmap.md) for the proposed development sequence.

## Suggested repository layout

```text
LifeDashboard/
├── README.md
├── .gitignore
├── docs/
│   ├── requirements.md
│   └── roadmap.md
└── src/
    └── life_dashboard/   # Qt Widgets application and session state
```

## Personal data

Keep application code, documentation, database schema, and safe sample data in this repository. Keep the populated personal database on the laptop and out of Git. The `.gitignore` excludes common local databases, virtual environments, and secrets.

## Run the interface prototype

Use Python 3.10 or newer on a computer with a graphical desktop. Extract/open
the folder containing **pyproject.toml**, README.md, and src. If you downloaded
a ZIP, make sure you have this refinement branch's version, not an older ZIP.

### Windows PowerShell

Open that project folder in VS Code and choose Terminal → New Terminal.
Use a short virtual-environment path to avoid Windows path-length errors:

```powershell
py -m venv "$env:USERPROFILE\ld-venv"
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m pip install -e .
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m life_dashboard
```

Run each line separately. If you moved the source folder after installing,
repeat the install command from the new folder. You do not need to activate
the environment when using these full interpreter paths.

### macOS / Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -c "from life_dashboard.app import main; main()"
```

On Linux, Qt may require your distribution's XCB libraries (including
`libxcb-cursor0` on Debian/Ubuntu). The `life-dashboard` launcher also works
when your virtual environment is activated.

## Try the refinements manually

1. **Dashboard:** log +50 minutes of focus: goal progress is 50 minutes, not
   60. Log +10 minutes of break: credited time is now 60 minutes. Review raw
   focus, logged breaks, earned break credit, and remaining balance separately.
   Eight focus logs plus eight break logs reach the eight-hour goal. Switch Current week / Next week.
   The calendar is empty initially; there is no undated task list here.
2. **Calendar / Week:** click a date, then Add Event. Add two events of different
   types on the same date to see separate colored labels. An event without a
   selected time shows only its title. Check one to complete
   it. Click an event label to open its editor.
3. **Calendar / Month:** switch to Month. Each event has its own colored marker.
   Click a date or marker to see the day's list, completion boxes, and Add Event.
   Crowded dates scroll so no markers are hidden behind a count.
4. **Dates and movement:** create a Test with separated opening/closing dates;
   only those endpoints appear. Create a gray Multi-day event; every date in its
   range appears. Drag a label/marker onto another date. Multi-day ranges shift
   with duration preserved. The editor's Move to another date option also moves
   across weeks/months. Moves and deletes in the editor are immediate actions;
   save title/time changes separately before using them.
5. **Recurring events:** create a Weekly, Biweekly, or Monthly Life event.
   Move/check/delete one occurrence and verify the later occurrences remain.
   Edit its title to update the series. Change its time and choose Only this
   occurrence or Entire series. Entire-series time changes clear previous time
   overrides while keeping moved dates. Type/color remain fixed. The editor
   offers Delete this occurrence and Delete entire series.
6. **To-dos:** add tasks to the single list, choose Schedule on a task, and find
   it in brown on both calendars. Use ↑/↓ to change priority. Complete it from
   the list or a calendar; it disappears from both. The × beside a scheduled
   date removes that date while keeping the task.
7. **Habits:** start at 2 of 20. Log Scripture Study here; Study Time links back
   to Dashboard. Add a done/not-done or daily-quantity habit. At 20 total habits,
   Add Habit is disabled. Daily habit values reset at local midnight, with
   earlier logs remaining available only for the current app session.
8. **Statistics:** compare Week (Sunday–Saturday), Month, and Year. Week/Month
   grids have a habit row and a cell for every day. Look for ✓ completed,
   × missed scheduled past days, — not scheduled (before adding a habit),
   and ○ pending today/future. Hover for dates and totals. Completion percentages
   use scheduled days through today; credited-hour averages still use all dates
   in the selected period. The graph counts focus plus logged breaks.
9. **Quotes:** add a quote and optional author; find it at the top of Dashboard.
   Add another quote or navigate away and back: today's selection stays stable.
   Delete the displayed quote to get a replacement; delete all quotes to return
   to the useful empty state. The choice rotates on local day changes.
10. **Projects:** add a project and next steps; toggle Active to hide/show its
    unfinished steps on Dashboard. Edit, complete, reopen, or delete steps in
    Projects. A Dashboard completion updates Projects as well. Delete a project
    to remove it and its steps after confirmation. Projects are separate from
    the red School Project calendar event type.

**All data is temporary.** Closing the app clears events, tasks, quotes,
projects, added habits, daily quote choices, and logs. Local saving is deferred
by agreement. No database, persistent storage, sync, backup, or export is
included. No saved-data schema or migration is needed: the existing raw focus
and break fields remain intact, and credited minutes are computed from them.

## Verification

Use the manual walkthrough above for desktop interaction and visual review.
The repository's unittest checks now cover the current UI and data model:

```sh
python -m unittest discover -s tests -v
```

On a headless Linux computer, use the installed environment's interpreter:

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
```

Syntax and whitespace checks:

```sh
python -m compileall -q src/life_dashboard
git diff --check
```
