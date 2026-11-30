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

### Review the prototype

Only **Dashboard**, **Calendar**, and **Habits** are implemented in this launcher.
Headings match those sidebar labels. Calendar and habit records save immediately;
new installations start with no calendar entries. Existing data is preserved.

1. **Dashboard:** the live local date and 12-hour AM/PM clock stay at the top.
   Study Time combines focus, logged breaks, credited time, earned break credit,
   and balance. Focus adds 50.00 minutes and earns 10.00 break minutes; a logged
   break adds 10.00 credited minutes. Unused credit never counts. Undo removes
   one logged period, including its earned credit when undoing focus. Each date
   has its own balance. The eight-section bar stops filling at 8.00 credited
   hours, with a closed final border; actual totals and percentages stay uncapped.
2. **Widgets:** the Dashboard's **Widgets** menu shows/hides Study Time and Week
   calendar. **Arrange widgets…** provides Up/Down buttons and visibility
   checkboxes. Changes save immediately and survive restart. The menu and clock
   remain available with every widget hidden. Hiding a widget does not delete logs.
3. **Week calendar:** arrows toggle this week/next week, defaulting to this week,
   Sunday–Saturday. Entries use their measured wrapped height; expansion appears
   only when the day is actually full. Open Calendar, event editing/completion,
   recurrence, and drag moves retain their existing behavior. Untimed entries
   display only their titles. The Calendar tab retains Week/Month and filters.
4. **Habits:** the current monthly grid fits every day and up to 20 rows without
   scrolling. Existing compact cell rendering is retained. Previous/current/next
   month navigation reviews history; month rollover follows the new month. Click
   check-ins to toggle; double-click numeric amounts. Earlier tracked days remain
   editable. Before creation is blank/non-editable; future dates are read-only.
   Study Time cells open the same combined manual logger for that selected day.
5. **Targets and units:** Add/Edit Habit offers done/not-done or numeric tracking,
   a numeric target/unit, and long-term (white) or short-term (blue) classification.
   When editing, choose **Effective from** for target/type/unit changes. Dates
   before it retain their old targets, units, types, and completion outcomes;
   editing an earlier amount uses that earlier date's target. A new change applies
   from its date forward, replacing later planned targets. Choose a future date
   to schedule a change. Name/group edits alone preserve planned targets.
6. **Manage habits:** drag names within each colored group to save their order.
   Click a name to select Edit/Delete, including in months with only blank cells.
   The 20-habit limit includes both defaults. Deleting requires confirmation and
   removes that definition and its history; Study Time remains required for the
   linked eight-hour accounting. There are no archive controls. Legacy archived
   definitions and history are recovered; an over-limit legacy collection is kept
   intact and adding remains disabled until below 20.
7. **Manage tabs:** Dashboard stays visible and first. Drag visible Calendar/Habits
   below it to reorder. **Manage tabs** shows/hides them and always remains in the
   sidebar, even with both hidden. Visibility and complete ordering save locally.
   Hiding a tab keeps its records and Dashboard data; Dashboard links can still
   open the hidden section. Showing it through Manage tabs restores its button.
8. Measurements, totals, numeric targets, and percentages display exactly two
   decimals. Raw integer study minutes and stored numeric precision are retained;
   opening an amount/target editor without changing the value does not round it.

### Database files and location controls

All files stay in the fixed per-user **LifeDashboard** directory:

| OS | Directory |
|---|---|
| Windows | `%LOCALAPPDATA%\LifeDashboard` |
| macOS | `~/Library/Application Support/LifeDashboard` |
| Linux | `$XDG_DATA_HOME/LifeDashboard`, defaulting to `~/.local/share/LifeDashboard` for unset/relative XDG paths |

| File | Owner / current schema | Where its path is shown |
|---|---|---|
| `calendar.sqlite3` | Calendar entries/exceptions, version 7 | Calendar → Database location |
| `habits.sqlite3` | Definitions, group/order, logs, and effective target history, version 2 | Habits → Database location |
| `settings.sqlite3` | App preferences: tab visibility/order and Dashboard layout, version 1 | `python -m life_dashboard --print-db-path` |

The per-tab buttons display **only the file path** in a message; they do not open
folders. There is no global/sidebar Data locations button. Dashboard reads the
Calendar and Habits owners and has no database. Paths remain independent of the
source folder, branch, virtual environment, and app title.

### Full backup and restore

Use the persistent sidebar **Backup/restore** button:

1. **Create full backup…** saves one `.ldbackup` file containing Calendar, Habits,
   and all saved preferences. The file is a ZIP container with an application
   manifest, record fingerprints, and SHA-256 checksums. Writers are paused while
   coherent SQLite snapshots are taken. The finished backup is verified before
   replacing a previously selected backup file.
2. **Restore full backup…** selects a `.ldbackup`, validates its complete contents,
   supported schemas, integrity/foreign keys, records, and preferences, then asks
   for confirmation. Close other LifeDashboard instances first.
3. Before replacing anything, restore makes a verified full safety backup of the
   current data beside the databases:
   `LifeDashboard-before-restore-<timestamp>-<id>.ldbackup`.
4. Verified candidates are staged persistently. Current handles close, each file
   is installed atomically and verified, and the app reopens all owners and
   reloads layout/data. A durable `storage-restore.json` tracks interrupted work;
   startup completes pending recovery before normal database access. If another
   instance blocks replacement, close it and reopen LifeDashboard.
5. Invalid, incomplete, unsupported, or changed candidates are refused without
   resetting current data. A failed backup leaves an existing selected archive
   intact. Restore refuses newer current writes rather than overwriting them;
   original safety backups and staged candidates remain available after errors.

Keep populated databases, `.ldbackup` archives, and recovery manifests private
and outside Git. There is no sync or CSV export. The requirements, decisions,
and roadmap documents are intentionally unchanged for this refinement.

### Automatic upgrades and data preservation

Legacy combined Calendar schemas 4–6 still migrate through a verified original
`calendar.before-split-<timestamp>-<id>.sqlite3` backup and staged separate files.
Every calendar row/exception and raw habit value is compared before switching;
`storage-split.json` resumes an interrupted split. The original backup is retained.
Calendar-only versions 1–3 retain their ordered backup/upgrade path.

Existing Habits version 1 upgrades to version 2 by adding `habit_targets` with
per-habit effective dates, types, goals, and units. A
`habits.before-v1-to-v2-<timestamp>-<id>.sqlite3` backup is made first. All original
habit/log tables stay unchanged; earlier recorded metadata seeds the timeline
so earlier completion results remain intact. Failed upgrades roll back. Older
builds that do not understand the newer schema refuse it rather than reset it.

Use this updated branch after upgrading. Replacing the source folder does not
move or clear local data. Close older instances before installation.

### Verification

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
python -m compileall -q src/life_dashboard tests
git diff --check
```

Tests use disposable databases, not personal data. Checks cover Calendar flows,
legacy splits, effective-target migration/history and rollback, numeric precision,
full-grid fitting, saved visibility/layout/order, the live clock, closed segment
borders, backup validation, retained safety backups, interrupted restore recovery,
changed-data refusal, and reopen/restart behavior. On Windows/a graphical desktop,
omit `QT_QPA_PLATFORM=offscreen` and use your installed environment's Python.

## Calendar-only prototype on `feature/calendar-prototype`

The independent **Calendar-only** PySide6 / Qt Widgets launcher remains available
with local SQLite storage. It opens only Calendar after safe storage preparation. The
original multi-tab in-memory prototype and its files remain available below.
The SQLite requirements and schema are documented in [requirements.md](docs/requirements.md),
the design choices in [decisions.md](docs/decisions.md), and completed/future
storage work in [roadmap.md](docs/roadmap.md). Those planning documents include the current per-tab persistence design. The calendar interaction and version-3 foundation
are described below; this habit branch uses Calendar schema version 7, Habits version 2, and a separate settings file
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
launcher writes only calendar entries after any necessary legacy split; Habits
records live separately. Quotes and Projects remain deferred. There is no device sync or user export feature.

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
- Calendar on this branch supports schema 7; older builds supporting only schemas 1–6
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
