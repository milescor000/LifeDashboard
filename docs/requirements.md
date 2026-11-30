# LifeDashboard Requirements

Working specification for a standalone Python desktop dashboard using PySide6
and Qt Widgets. The active prototype persists Calendar and Habits in separate
local SQLite files and includes only Dashboard, Calendar, and Habits. To-dos,
Statistics, Quotes, and Projects below describe future scope; do not add them
as part of this refinement. Legacy in-memory UI files remain separate.

## Interface and navigation

- Keep Dashboard, Calendar, and Habits in the active sidebar. Dashboard remains
  fixed first; drag Calendar/Habits to reorder them. Save their order locally.
  Additional planned tabs are deferred until separately implemented.
- Use a black background, white text, green accents, and a readable monospaced,
  retro-computer style. Prefer clear labels, generous spacing, and few borders
  over dense terminal decorations.
- Show the live local date and a 12-hour clock with AM/PM.
- Calendar starts empty on first use and reopens saved entries thereafter.
  Preserve data across source replacements and updates.
- Display measurements, numeric habit values/goals, linked homework totals,
  and progress percentages to exactly two decimal places. Dates, day numbers,
  clock times, slot counts, and ordering numbers keep normal formats. Formatting
  is presentation only: retain raw stored precision, integer focus/break minutes,
  and original values when opening an editor without changing the amount.

## Dashboard

- Show the live local date and 12-hour time with AM/PM at the top. Quotes await
  their future integration; this prototype has no Quotes section.
- Place one combined Study Time and break-balance widget below the header: credited goal time (focus
  plus logged breaks), progress toward eight hours, and focus/break buttons.
  Distinguish focused minutes, logged break minutes, total break credit earned,
  credited minutes toward the goal, and remaining break balance.
- Make the week calendar the main focus after the study logger. Reuse the
  Calendar tab's Sunday–Saturday layout, event colors, completion controls,
  editing, and drag/drop interactions.
- Display one full week with all seven day columns and no vertical scrollbar.
  Use measured wrapped event heights to fill each day, without a fixed preview
  count or clipped entries. Offer expansion only when more events actually
  exceed the available height. Recalculate when the window is resized.
- Offer only Current week and Next week, switched with arrows; default current. These refer to the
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
  preserving duration. Red entries move independently.
- No separate desktop event notifications.

### School colors and dates

| Color | Type | Dates shown |
|---|---|---|
| Blue | Homework | Due date |
| Red | Exams & projects | Each entry has one selected opening, closing, or due date |
| Orange | Planned work | Planned work day, not necessarily the due date |
| Yellow | Organizational tasks | Selected date |

Create separate single-date entries for an exam opening and closing. The red
type has no range; entries do not appear on intervening dates.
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

- Start with Study Time and Scripture Study, showing a count and Add Habit.
  Enforce 20 total definitions, including defaults; disable adding at the limit.
  Reject blank/duplicate names. Retain every restored legacy habit even if a
  pre-existing archived collection raises the recovered total above 20; block
  new additions until below 20 rather than dropping records.
- Display a monthly grid with one row per habit and one column per date. Fit
  all dates (including 31-day months) and up to 20 rows without horizontal or
  vertical scrolling at the prototype's supported window sizes (minimum
  1180 × 760). Use compact text, cells, and spacing; keep names/date headers
  readable, with tooltips for full names, units, goals, and precise context.
- Default to the current month. Provide previous/current/next month navigation
  for saved history; automatically show the new current month on local rollover.
- Classify definitions as long-term (white) or short-term (blue). Show distinct
  blocks, long-term first. Drag habit-name headers to reorder within each block;
  save the classification and order across restarts. Edit classification to
  transfer a habit between blocks rather than dragging across the boundary.
- Add/Edit Habit has a type dropdown: done/not-done or numeric. Numeric habits
  have a positive goal and an optional unit. Clicking a check-in toggles done or
  undone; double-clicking a numeric cell edits its absolute daily amount, shown
  to two decimals with its completion status. No textual type label in cells.
- Study Time stays numeric with a fixed 8.00-hour credited-time goal. Its daily
  cell derives directly from saved focus plus logged breaks; clicking opens a
  linked manual focus/break editor for that date. Do not store an independent
  credited total. Other habits are logged on Habits only.
- Tracking starts at creation. Earlier cells are blank, non-editable, and not
  counted as missed. Past days on/after creation remain editable. Future days
  are read-only and not missed. Completed, missed past goals, and pending today
  have separate colors/symbols. Preserve recorded type/goal/unit on old logs
  when definitions change; explicitly editing a day uses its current definition.
- Editing a habit preserves its ID, creation date, and history. Confirm deletion
  before removing the definition and all its logs. Study Time remains required
  for Dashboard accounting. No archive/restore controls or behavior remain.
- Migrate every formerly archived habit back to the visible list with history.
  Resolve name collisions by suffixing the recovered name and retaining its
  original name/flag in recovery metadata; show a recovery notice on Habits.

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
- Start each local date with its own zero balance/counters; do not carry
  credit or deficits forward. Preserve prior logs locally across restarts.
- Offer undo of one recorded focus or break period, guarded against negative
  logged totals. Removing focus also removes its earned break credit.
- Draw exactly eight fixed one-hour progress sections. Cap visual fill at
  8.00 credited hours; never grow or add sections. Continue showing actual focus
  and credited totals and the uncapped actual percentage (e.g. 125.00%).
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

Both launchers use Calendar-owned local storage. The active dashboard also
opens Habits and global settings. Calendar definitions/migrations are in
[calendar_store.py](../src/life_dashboard/calendar_store.py); Habits schema is in
[habit_schema.py](../src/life_dashboard/habit_schema.py); verified legacy split
logic is in [storage_migration.py](../src/life_dashboard/storage_migration.py).
Current independent versions are Calendar **7**, Habits **1**, settings **1**.

### Location and lifetime

Use the same fixed per-user `LifeDashboard` directory outside the repository,
independent of checkout, branch, working directory, virtual environment, title,
and application version:

| OS | Directory |
|---|---|
| Windows | `%LOCALAPPDATA%\LifeDashboard` (fallback `~/AppData/Local/LifeDashboard`) |
| macOS | `~/Library/Application Support/LifeDashboard` |
| Linux | `$XDG_DATA_HOME/LifeDashboard` when absolute; otherwise `~/.local/share/LifeDashboard` |

- Calendar owns `calendar.sqlite3`; Habits owns `habits.sqlite3`. Future tabs
  that own data get their own named SQLite file and independent schema versions.
- Global tab ordering uses `settings.sqlite3`. Dashboard only reads Calendar
  and Habits, so it has no database. Do not duplicate their editable records.
- Show paths through Data locations and `python -m life_dashboard --print-db-path`.
  The command prints locations without opening/creating any databases.
- Create empty calendar data on first use only. Never reset existing data on a
  load/migration error. Close older instances before updating storage formats.

### Tables and schema versions

Each file has independent `PRAGMA user_version`:

| File/version | Tables and purpose |
|---|---|
| Calendar v7 | `calendar_events`: stable ID, title/category, inclusive start/end ISO dates, optional local time, urgency, revision, UTC timestamps. `calendar_exclusions`: event ID + original date. `calendar_overrides`: event ID + original date + moved date + nullable time. `calendar_legacy_entries`: retained v3 conversion recovery snapshots. Moved-date index retained. |
| Habits v1 | `habit_definitions`: stable ID, name, kind, goal, unit, tracking start date, revision/timestamps, `term` (long/short), `position` within group. `habit_daily_logs`: date, raw integer focused/break minutes, legacy Scripture boolean, revision/timestamps. `habit_logs`: habit/date primary key, full numeric value, recorded kind/goal/unit, revision/timestamps. `legacy_habit_metadata`: original recovered name and old archive flag, retained for recovery only; no active archive state. |
| Settings v1 | `preferences`: key + JSON value; current key `tab_order`, validated to keep Dashboard first and each current tab exactly once. |

- Enforce foreign keys on connections. Calendar child rows cascade on parent
  deletion; habit logs are deleted with their definition only after confirmation.
- Recurring identity remains event ID plus original scheduled date. Time override
  NULL inherits the series, empty clears time, and `HH:MM` supplies one. Derive
  recurring occurrences instead of materializing unlimited future entries.
- Save each owner's edits atomically and preserve unrelated records. Use
  revisions to reject stale entry/definition edits. Study increments/corrections
  use guarded atomic integer SQL updates. Numeric cells replace daily absolute
  values; display rounding never feeds into later sums.

### Migrations and failure handling

- Legacy combined Calendar versions 4–6 contain habit tables. Before changing
  ownership, take a SQLite-consistent `calendar.before-split-<stamp>-<id>.sqlite3`
  backup and verify it against the original's schema/version/rows.
- Upgrade only a temporary copy of older combined schemas. Build separate staged
  Calendar v7 and Habits v1 files; compare every migrated row/column, checking
  integrity and foreign keys before installation. Preserve calendar IDs, all
  exceptions, raw habit values and precision, historical metadata, tracking
  dates, revisions, and timestamps. Restore archives as described above.
- Keep the original in place until staging verifies. Retain its complete backup
  after success. Write a durable `storage-split.json` prepared manifest with
  verified fingerprints before atomically installing the two destinations.
  Finish or refuse a pending installation before opening either tab normally.
- Recover interrupted installation without reimporting over later edits. Refuse
  changed originals, changed/missing staged files, or an unrelated existing
  destination. Lock migration preparation between app instances. Do not overwrite
  ambiguous files or silently substitute an empty database.
- Existing combined versions 1–3 only contain calendar data; their ordered
  calendar upgrade retains automatic backups and applies an empty Habits setup
  only when that tab is opened. Legacy v3 red-type normalization remains intact.
- Future upgrades must remain ordered, versioned, transactional and backed up
  before potentially risky changes. Backup failure aborts migration; failed
  staging leaves the original unchanged. Refuse unknown/newer/incomplete schemas.
- Older builds may refuse the split Calendar version and cannot read the new
  Habits file. Do not use an old build after upgrading or copy old backup files
  over current databases as an automatic recovery step.

## Data scope and later work

- The active prototype implements Dashboard, Calendar, and Habits only. The
  Calendar-only launcher reads only Calendar's file after the shared legacy
  split preparation. Brown scheduled to-dos are still standalone calendar entries.
- Keep additional data-owning tabs in separate databases when integrated. Do
  not expand the habit prototype into unfinished Quotes/Projects/Statistics.
- Keep data local; no automatic device sync, personal examples, Goodnotes
  import, CSV export, or user-facing full backup/restore in this revision.
- Populated databases, migration manifests/backups, and private records belong
  outside the repository. Verification must use temporary databases.
