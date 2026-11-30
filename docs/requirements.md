# LifeDashboard Requirements

Current implemented behavior of the Python/PySide6 Qt Widgets application on
`main`. Its tabs are Dashboard, Calendar, and Habits. Launch instructions are
in [README](../README.md); implementation choices are in [decisions](decisions.md).

## Interface and navigation

- Use a black background, white text, green accents, and readable monospaced
  styling. Keep headings identical to sidebar labels and instructions concise.
- Keep Dashboard visible and pinned first. Allow Calendar/Habits to be hidden
  and visible tabs to be drag-reordered below Dashboard.
- Keep Manage tabs accessible so hidden tabs can be restored. Save visibility
  and complete ordering immediately and restore them after restart.
- Hiding a tab does not delete data or prevent Dashboard from reading it.
  Dashboard links can open a hidden section without changing its visibility setting.
- Display measurements, numeric values/targets/totals, and percentages with
  exactly two decimals. Preserve calculation/storage precision, including an
  unchanged amount opened in an editor. Dates, times, and day numbers keep
  their normal formats.

## Dashboard

- Show the live local date and 12-hour AM/PM clock at the top, updating each second.
- Provide a combined Study Time widget with focused time, logged breaks,
  credited goal time, earned break credit, and break balance clearly separated.
  Keep other habit goals on Habits.
- Use exactly eight fixed one-hour progress sections with closed, uniform
  borders. Cap fill at 8.00 credited hours while showing actual totals and the
  uncapped goal percentage.
- Show one Sunday–Saturday week, defaulting to this week. Allow only this week
  and next week through arrows. Keep all seven columns visible without a
  Dashboard vertical scrollbar.
- Reuse Calendar colors, event ordering, completion, editing, and moving.
  Measure wrapped event heights and use available day-box space. Expand only
  when more complete entries cannot fit; recalculate on resize.
- Widgets menu controls visibility of Study Time and Week calendar. An
  arrangement dialog provides Up/Down ordering. Persist both settings.
  Keep the menu and clock accessible even if every widget is hidden.

## Calendar

- Start empty on first use; retain saved entries across restarts and updates.
- Open in Week with Month available. Weeks run Sunday–Saturday. Provide
  previous/next navigation, Today, Reload, and All/School/Life filtering.
- Clicking a date opens a new entry with that date preselected. A Month marker
  or View date opens the day's list, which includes an Add/New entry control.
- Allow optional times with 12-hour display. If no time is selected, show only
  the title and omit an “all day” label.
- Show separate colored Week labels and separate colored Month markers.
  Keep crowded Calendar lists/markers accessible through scrolling as needed.
- Click labels to edit. Completion checkboxes in Week and day lists remove
  regular entries or only the selected recurring occurrence from the active calendar.
- Drag labels/markers to move entries; date fields also support movement.
  Recurring moves affect one occurrence. Multi-day moves shift the entire
  range and preserve its duration.

### Event types and dates

| Group | Type | Color | Dates shown |
|---|---|---|---|
| School | Homework | Blue | Due date |
| School | Exams & projects | Red | One selected date per entry; create independent opening/closing/due entries |
| School | Planned work | Orange | Planned work day |
| School | Organization | Yellow | Selected date |
| Life | One-time event | White | Selected date |
| Life | Weekly event | Green | Every seven days from start |
| Life | Biweekly event | Pink | Every fourteen days from start |
| Life | Monthly event | Purple | Start day number each month; skip months lacking that day |
| Life | Multi-day event | Gray | Every date in the inclusive range |
| Life | Scheduled to-do | Brown | Planned work day |

Only gray multi-day entries use a range. Red entries never fill intervening
exam dates. Event-type dropdown options use their category colors with readable
text on the dark menu.

### Day ordering

- Offer these School dropdown choices exactly: `1 - Before Midnight`,
  `2 - At Midnight`, `3 - In Class`. Place Life events in the bottom group
  automatically, without a Life dropdown option.
- Sort groups in that order, followed by category order: blue, red, orange,
  yellow, white, green, pink, purple, gray, brown. Within a category, timed
  entries sort by time before untimed entries. Use title and stable IDs to
  break ties. Month markers and day lists use the same ordering.
- Preserve an older School entry's saved bottom-group value until explicitly
  reassigned. Keep stored keys stable when adjusting presentation order in
  [calendar_policy.py](../src/life_dashboard/calendar_policy.py).

### Recurring edits

- Keep category/color fixed for an existing recurring series.
- A title edit applies to the whole series, including moved occurrences.
- A time edit offers one occurrence or the entire series. Series-wide time
  changes clear earlier time overrides while retaining moved dates/exclusions.
- Delete one occurrence or the entire series, with confirmation for deletion.
- Identify occurrences by series ID and original scheduled date. Store
  exceptions rather than an unlimited set of future occurrence rows.

## Habits

- Start with Study Time and Scripture Study. Show the used-slot count and Add
  Habit. Enforce 20 total for new additions; reject empty/duplicate names.
- Show one row per habit and one column per day of the selected month, all at
  once without scrolling. Support 31 days and 20 rows at the minimum
  1180 × 760 window size. Retain compact readable cells, names, headers, and
  tooltips with full dates, units, and applicable targets.
- Default to the current month, offer previous/current/next navigation, and
  follow the new current month on local month rollover.
- Track daily from creation. Earlier cells are blank, non-editable, and excluded
  from missed counts. Past tracked dates remain editable; future dates are read-only.
- Distinguish goal met, missed past goal, pending today, and future dates by
  symbols/colors. Do not display textual habit-type labels inside cells.
- Clicking a check-in toggles done/undone. Double-clicking a numeric cell edits
  its absolute daily amount and shows its value plus completion status.
- Add/Edit Habit controls name, tracking type, numeric target, unit, and
  long-term/short-term classification. Show long-term names in white above
  short-term names in blue. Drag names to reorder within each group; persist order.
- Target/type/unit changes apply from the selected effective date forward,
  replacing later planned targets. Support future effective dates. Preserve
  earlier applicable targets, completion outcomes, and raw amounts. Editing an
  earlier amount uses that date's target; name/group edits alone preserve schedules.
- Keep IDs, creation dates, and history on definition edits. Confirm deletion
  before removing the definition and its logs/target history. Study Time remains
  required, with its linked numeric type, unit, and eight-hour target fixed.
- Clicking a habit name selects its management controls even when all displayed
  cells precede creation. There is no active archiving feature.

### Study Time accounting

- Use manual controls; do not run a study/break session timer.
- Each focus log adds 50.00 focused minutes and earns 10.00 break minutes.
  Each break log adds 10.00 logged break minutes.
- Credited goal time equals focused minutes plus logged break minutes. Earned
  but unused credit does not count. Goal: 480 minutes / 8.00 hours.
- Balance equals earned credit minus logged breaks for that date. Permit
  negative balances; do not carry credits or deficits into another date.
- Undo removes one existing focus or break period. Removing focus also removes
  its earned credit. Recalculate totals, balance, and goal progress, and refuse
  subtraction when a full period was not logged.
- Dashboard always uses today. Study Time cells open the same combined logger
  for the selected tracked day. Both views derive values from the same raw
  integer counters; do not store an independent credited total.
- Scripture Study initially uses a done/not-done check-in for a 10-minute
  daily goal on Habits.

## Local storage and recovery

### Location and ownership

Use the stable per-user LifeDashboard directory outside the repository:

| OS | Directory |
|---|---|
| Windows | `%LOCALAPPDATA%\LifeDashboard`; fallback `~/AppData/Local/LifeDashboard` |
| macOS | `~/Library/Application Support/LifeDashboard` |
| Linux | Absolute `$XDG_DATA_HOME/LifeDashboard`; otherwise `~/.local/share/LifeDashboard` |

- Calendar owns `calendar.sqlite3`; Habits owns `habits.sqlite3`; global UI
  preferences own `settings.sqlite3`. Dashboard reads these owners and has no
  separate database. Paths do not depend on branch, checkout, or virtual environment.
- Each data tab's Database location button displays its file path only. No
  folder-opening action or global/sidebar location button is provided.
  `python -m life_dashboard --print-db-path` prints all paths without opening files.
- Commit successful changes immediately. Preserve unrelated records and raw
  precision. Use revisions to refuse stale calendar/definition changes and
  atomic integer increments/corrections for study periods. Report failures visibly.

### Current schemas

Each file has its own `PRAGMA user_version`.

| File/version | Tables and purpose |
|---|---|
| Calendar 7 | `calendar_events`: IDs, titles, category, dates, optional time, urgency, revisions/timestamps. `calendar_exclusions` and `calendar_overrides`: removed/moved/time-adjusted occurrences. `calendar_legacy_entries`: retained migration recovery snapshots. |
| Habits 2 | `habit_definitions`: identity, name, configuration, creation date, classification/order, revisions/timestamps. `habit_daily_logs`: raw focus/break counters and stored Scripture check-in field. `habit_logs`: dated amounts and recorded metadata. `habit_targets`: effective dates/types/targets/units. `legacy_habit_metadata`: retained recovery names/flags. |
| Settings 1 | `preferences`: JSON values for tab order, hidden tabs, and Dashboard widget order/visibility. |

Enforce foreign keys. Calendar children refer to stable event IDs; recurring
override time NULL inherits, empty clears time, and `HH:MM` sets a time. Habit
deletion removes its history only after confirmation.

Canonical code: [Calendar storage](../src/life_dashboard/calendar_store.py),
[Habits schema](../src/life_dashboard/habit_schema.py),
[Habits storage](../src/life_dashboard/habit_store.py), and
[preferences](../src/life_dashboard/preferences.py).

### Compatibility and migrations

- Refuse unsupported/newer/incomplete schemas rather than substituting empty data.
  Back up existing data before upgrades and use transactional migrations.
- Older combined Calendar/Habits files migrate through a verified original
  backup and staged separate files. Compare records and check integrity/foreign
  keys before switching; retain the original backup. `storage-split.json`
  records interrupted installation for startup recovery.
- Habits version 1 upgrades by adding the effective target timeline, seeded
  from existing definitions and recorded metadata. Back up first; leave the
  original definition/log tables unchanged and roll back failures.
- Recover formerly archived habits with their history. Preserve original names
  in metadata when duplicate recovered names need suffixes. Retain an over-limit
  recovered collection intact and block adding until its total is below 20.
- Keep populated files, sidecars, backups, and manifests out of Git. Tests use
  temporary databases rather than personal records.

### Full backup and restore

- Keep Backup/restore accessible in the sidebar. Create one `.ldbackup` ZIP
  archive covering all three databases and all saved preferences.
- Pause writers for coherent SQLite snapshots. Include a manifest, SHA-256
  checksums, and record fingerprints; verify before replacing a selected backup.
- Validate complete archive contents, supported owner schemas, records,
  integrity/foreign keys, and preferences before restore confirmation/replacement.
  Validation uses an empty temporary directory, never a live profile directory.
- Make and retain a verified full backup of current data before replacement.
  Stage restored files, close live handles, install each file atomically, verify
  the result, then reopen owners and reload layout/data.
- Use `storage-restore.json` to complete interrupted installation before normal
  startup access. Retain safety backups/staging on errors. Refuse changed current
  data or ambiguous/missing candidates instead of overwriting newer edits.
- Keep older/other instances closed during updates and restore. A blocked
  replacement reports an error; closing those instances allows recovery on reopen.
