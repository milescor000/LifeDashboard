# LifeDashboard Requirements

Working specification for a standalone Python desktop dashboard using PySide6
and Qt Widgets. The active Calendar-only prototype persists calendar entries
in local SQLite. The earlier multi-tab prototype remains in-memory; persistence
for its other features is deferred. The feature requirements below retain that
full-dashboard specification; Calendar-only interaction/date refinements and
launch instructions are described in [README.md](../README.md).

## Interface and navigation

- Keep Dashboard, Calendar, Habits, To-dos, Statistics, Quotes, and Projects in the sidebar.
- Use a black background, white text, green accents, and a readable monospaced,
  retro-computer style. Prefer clear labels, generous spacing, and few borders
  over dense terminal decorations.
- Show the live local date and a 12-hour clock with AM/PM.
- Calendar starts empty on first use and reopens saved entries on later runs
  of the Calendar-only launcher. Do not clear it on application updates or
  branch changes. The earlier multi-tab prototype still resets its own
  in-memory state on exit: empty calendar/to-dos/quotes/projects and only
  Study Time and Scripture Study added initially.

## Dashboard

- Show a quote of the day at the top, with an actionable empty state linking to
  Quotes when there are none.
- Place today's Study Time logger below the quote: credited goal time (focus
  plus logged breaks), progress toward eight hours, and focus/break buttons.
  Distinguish focused minutes, logged break minutes, total break credit earned,
  credited minutes toward the goal, and remaining break balance.
- Make the week calendar the main focus after the study logger. Reuse the
  Calendar tab's Sunday–Saturday layout, event colors, completion controls,
  editing, and drag/drop interactions.
- Offer only Current week and Next week on the Dashboard. These refer to the
  calendar weeks containing today and today plus seven days.
- Show scheduled tasks in brown. Do not show an undated to-do list or other
  habit logging here.

## Calendar

- Open in Week view, with Month view available. Weeks run Sunday–Saturday.
- Allow previous/next navigation and Today in the Calendar tab.
- Show School and Life together by default, with filters for either group.
- Date-only events are the default; allow an optional time. With no selected
  time, show only the event title; omit any “all day” label, including tooltips.
- Show each Week event as a separate colored label with a completion checkbox.
  Multiple event colors must remain visible on the same date.
- Show a separate colored marker for every event in Month view. Keep all
  markers available by scrolling within crowded days.
- Clicking a date (or a Month marker) opens that day's event list with an
  Add Event control. Date selection in event entry defaults to that day.
- Show completion checkboxes in the selected day's list as well as Week view.
  Checking a regular event removes it from the active calendar. Checking a
  recurring event removes only that occurrence. No completed-event history.
- Clicking an event label opens editing controls. Drag an event label or Month
  marker onto another date to move it. Also provide a date picker as an
  accessible alternative for moves across weeks or months.
- Moving a recurring occurrence leaves the series schedule unchanged. Moving
  a multi-day event shifts its entire range by the same number of days,
  preserving duration. A dragged endpoint of a test shifts both endpoints.
- No separate desktop event notifications.

### School colors and dates

| Color | Type | Dates shown |
|---|---|---|
| Blue | Homework | Due date |
| Red | Tests | Opening and closing dates only; one entry if identical |
| Red | Projects | Due date |
| Orange | Planned work | Planned work day, not necessarily the due date |
| Yellow | Organizational tasks | Selected date |

Tests keep an open and close date but do not fill the intervening dates.
Homework titles support free text such as `HT - HW 293031`.

### Life colors and recurrence

| Color | Type | Behavior |
|---|---|---|
| White | One-time event | Selected date; white replaces Goodnotes black on this interface |
| Green | Weekly event | Every seven days from the start date |
| Pink | Biweekly event | Every fourteen days from the start date |
| Purple | Monthly event | Same day number each month; skip months without that day |
| Gray | Multi-day event | Every date in the inclusive start/end range |
| Brown | Scheduled to-do | Planned task day |

- Use a separate colored label/marker for each event, with legible text and
  type available in its tooltip/editor.
- Allow deletion of one recurring occurrence or the entire series (including
  moved occurrences). Confirm entire-series deletion.
- A title change applies to the whole recurring series, including moved dates.
- A time change offers Only this occurrence or Entire series. A series-wide
  time change replaces earlier per-occurrence time overrides; moved dates and
  completed/deleted occurrences remain unchanged.
- Type and its corresponding color are fixed defining properties of the
  series. Change them by creating a new event/series, not editing an occurrence.

## To-dos

- Keep one simple list in the To-dos tab, showing scheduled and undated tasks.
- Add tasks with free-text titles. Each task has a completion checkbox.
- Choose a planned work date from the task; allow changing/removing that date.
  The date is not an implied due date.
- Scheduled tasks appear in brown on Calendar and Dashboard week views.
  Dragging one to another date updates the same task's planned date.
- Allow manual priority ordering with up/down controls. Tasks of the same
  calendar time follow this priority order.
- Completing a task from the list or calendar removes it everywhere.
  Do not show a completed-task history.

## Habits

- Show only habits that have been added; start with Study Time and Scripture
  Study. Show a count such as `2 of 20 habits` and an Add Habit control.
- Enforce a maximum of 20 total habits, including both defaults. Reject empty
  or duplicate names and disable Add Habit at the limit.
- Study Time logging stays on Dashboard. Its Habits entry shows today's total
  (credited focus plus logged breaks) and links back to the Dashboard logger.
- Other habits are logged on Habits. Support daily done/not-done habits and
  daily quantity totals with a positive goal and an optional unit.
- New habit names, goals, and daily logs are in-memory only. Added habits are
  scheduled daily from their addition date; management of arbitrary schedules
  and habit removal are deferred.

### Study Time and breaks

- Daily goal: eight hours of logged focus plus logged break time. Each logged
  ten-minute break counts even if the break balance is negative. Earned but
  unused break credit does not count toward the goal.
- Retain raw focused and break minutes separately; derive credited goal time as
  their sum, preserving existing logs without rewriting them.
- Manual +50 minute focus button: add 50 focused minutes and earn 10 minutes
  of break credit. No built-in session timer; timing happens on the watch.
- Manual +10 minute break button: record 10 break minutes; repeat for longer
  breaks. Breaks may be logged before earning credit, so balance may be negative.
- Reset daily break credit/balance and today's counters at local midnight.
  Keep prior daily logs only while this app session remains open.
- Monthly credited-hour averages use all calendar days, including unlogged
  days as zero. Statistics also show separate focus and logged-break totals.

### Scripture Study

Daily 10-minute goal, tracked as done/not done on Habits.

## Statistics

- Offer Week, Month, and Year; weeks mean Sunday–Saturday.
- Show a daily credited-hours graph (focus + logged breaks), an eight-hour goal
  line, and an average-hours summary. Keep focus and logged-break totals
  distinguishable. Unused earned break credit never enters these totals.
- Week and Month include a grid with one row per added habit and one column per
  day. Keep habit names fixed while scrolling across Month dates.
- Label cells with symbols as well as colors: completed (✓), missed scheduled
  past day (×), not scheduled (—), and pending today/future (○). Tooltips provide
  the habit, full date, status, and value/goal where scheduled.
- Retain the existing daily schedules: defaults are scheduled every day in the
  selected period; added habits start on their addition date. Earlier dates are
  not scheduled for added habits. Custom weekday schedules remain deferred.
- Completion percentages use scheduled days through today, with missed days
  incomplete; pending future days are excluded from completion denominators.
  Current unfinished days are pending, not missed. Average credited hours
  still use all days in the selected period. Explain both rules in the UI.
- Show completion measures for every habit and average quantities for quantity
  habits. Year keeps the chart and summaries without a daily habit grid.

## Quotes

- Add a Quotes sidebar section to view, add, and delete quotes. Require text;
  author/source is optional. Treat user-entered quotes as plain text.
- Start with no quotes and provide useful empty states in Quotes and Dashboard.
- Select the Dashboard quote from the user's quotes and keep the selection
  stable for the local day within this app session, including after additions
  or navigation. Rotate when the local day changes. If the selected quote is
  explicitly deleted, replace it from the remaining quotes, or show the empty
  state if none remain. Do not display a deleted quote.
- Quotes and the daily choice are in-memory only until local saving is added.

## Projects

- Add a Projects sidebar section to add/delete projects and toggle each project
  active/inactive. Confirm deleting a project and its next steps.
- Manage next steps within each project: add, edit text, delete, complete, and
  reopen. New projects are active by default; reject blank project/step titles.
- Show only unfinished steps from active projects on Dashboard, below its week
  calendar. Completing a Dashboard step updates Projects too. Inactive projects
  retain all their steps but do not contribute Dashboard items.
- Provide useful empty states for no projects, no next steps within a project,
  and no unfinished steps from active projects on Dashboard.
- These projects are independent of the calendar's red School Project events;
  there is no implicit scheduling or creation of calendar entries.
- Projects, activation, steps, and completion are in-memory only for now.

## SQLite calendar storage

The Calendar-only launcher (`python -m life_dashboard.calendar_app`) saves
calendar entries locally. The canonical schema, migrations, and storage code
are in [calendar_store.py](../src/life_dashboard/calendar_store.py). The current
schema version is **2**, tracked with SQLite `PRAGMA user_version`.

### Location and lifetime

- Use a fixed `LifeDashboard/calendar.sqlite3` file under the operating
  system's per-user application data directory, outside the repository.
- Keep this path independent of the checkout, Git branch, working directory,
  virtual environment, application title, and version. Replacing source files
  or reopening an updated app must preserve and reuse saved entries.
- Create an empty database on first use only. Reopen an existing compatible
  database; never substitute a fresh one when loading or migration fails.
- Show the exact path through the Calendar's Database location control and
  the `--print-db-path` command (which does not create/open the file).

| OS | Database path |
|---|---|
| Windows | `%LOCALAPPDATA%\LifeDashboard\calendar.sqlite3`; fallback: `~/AppData/Local/LifeDashboard/calendar.sqlite3` |
| macOS | `~/Library/Application Support/LifeDashboard/calendar.sqlite3` |
| Linux | `$XDG_DATA_HOME/LifeDashboard/calendar.sqlite3` when absolute; otherwise `~/.local/share/LifeDashboard/calendar.sqlite3` |

### Tables and schema versions

| Added in version | Table | Columns and purpose |
|---|---|---|
| 1 | `calendar_events` | `id TEXT PRIMARY KEY` (stable entry/series ID); `title TEXT` (required, nonblank); `category TEXT` (stable category key); `start_date TEXT`, `end_date TEXT` (ISO `YYYY-MM-DD`); `time TEXT` (local `HH:MM`, or empty string when unset); `revision INTEGER` (starts at 1); `created_at TEXT`, `updated_at TEXT` (UTC timestamps) |
| 2 | `calendar_exclusions` | `event_id TEXT`, `original_date TEXT`; composite primary key `(event_id, original_date)`; records a recurring occurrence removed through completion/deletion |
| 2 | `calendar_overrides` | `event_id TEXT`, `original_date TEXT`, `date TEXT`, nullable `time TEXT`; composite primary key `(event_id, original_date)`; stores a moved occurrence and/or its time override |

- Both child tables reference `calendar_events(id)` with `ON DELETE CASCADE`;
  enable foreign-key enforcement on each connection. Version 2 also creates
  the `calendar_override_dates` index on `calendar_overrides(date)`.
- Keep the original scheduled date as an occurrence's identity even when it
  moves to another date. Override time `NULL` inherits the series time; an
  empty string explicitly clears the time; `HH:MM` supplies another time.
- Recurrence is derived from category and start date (weekly, biweekly, or
  monthly); do not materialize an unlimited list of future occurrences.
- Preserve category keys and entry IDs across app updates. Validate category,
  time format, and date/range rules in the application before saving; these
  rules are not all SQL constraints. The SQL also requires event fields other
  than the primary key to be non-null and checks that titles are nonblank.
- Commit each entry and its recurring exceptions in one transaction. Changes
  must affect only that entry, preserving unrelated rows. Increment its
  revision on updates, retain its creation timestamp, and update its modified
  timestamp. Reject stale updates/deletions rather than overwriting a newer
  edit from another window; provide Reload so the user can resolve the conflict.

### Migrations and failure handling

- Apply ordered, versioned, non-destructive migrations in a transaction. A
  fresh database applies versions 1 and 2 together without adding sample data.
- Before upgrading any existing versioned database, make a consistent SQLite
  backup beside it using SQLite's backup API. Name it
  `calendar.before-v<old>-to-v<new>-<timestamp>-<suffix>.sqlite3`.
- Abort an upgrade if its backup fails. Roll back a failed migration; do not
  drop, clear, or replace existing user data as an error-recovery shortcut.
- Refuse newer unsupported versions, unrecognized unversioned databases, and
  incomplete/unrecognized schemas with an error, leaving them unchanged.
- Report save/load failures visibly. A failed save must not be presented as a
  successful edit. Preserve the user's editor input so they can retry.

## Data scope and later work

- SQLite persistence currently covers only the independent Calendar launcher.
  Its brown scheduled to-dos are calendar entries; linking them to the separate
  To-dos list is future integration work. No other tab's data is stored in this
  schema yet; the older multi-tab app does not read or write this database.
- Keep calendar data local to the laptop. Do not seed sample personal entries,
  migrate Goodnotes records automatically, or add automatic device sync.
- Keep private records, populated databases, migration backups, and secrets out
  of Git. Tests must use disposable databases rather than the real user file.
- Extend this storage foundation through future versioned migrations when
  integrating the full dashboard, preserving calendar IDs, records, and the
  established file location. Add persistent schemas for other features only
  when that work is explicitly undertaken.
- User-facing full backup/restore and CSV export remain deferred. Automatic
  pre-migration backups protect upgrades and do not constitute those features.
