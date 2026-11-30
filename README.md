# LifeDashboard

LifeDashboard is a local desktop app built with Python, PySide6, and Qt Widgets.
The version on `main` has three tabs: **Dashboard**, **Calendar**, and **Habits**.
It saves calendar entries, habit history, and interface preferences on the device.
The interface uses a black background, white text, green accents, and monospaced
text.

## Run the app

Use Python 3.10 or newer and a graphical desktop. Open the folder containing
`pyproject.toml` in VS Code. Close older app instances before installing an update.

### Windows PowerShell

Run each line separately. The short environment path avoids Windows path-length
problems:

```powershell
py -m venv "$env:USERPROFILE\ld-venv"
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m pip install -e .
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m life_dashboard
```

If the environment already exists, reuse it and run the last two commands.
After replacing or moving the source folder, repeat the install command from
that folder. Keep the application-data directory described below.

### macOS / Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m life_dashboard
```

On Linux, Qt may also need the distribution's XCB libraries, including
`libxcb-cursor0` on Debian/Ubuntu.

With the environment activated, `life-dashboard` opens the same app. The
standalone Calendar launcher is also available as
`python -m life_dashboard.calendar_app` or `life-calendar`; it uses the same
Calendar data file.

## Use the app

### Dashboard

- The local date and live 12-hour AM/PM clock stay at the top.
- **Study Time** combines focused time, logged breaks, credited time, earned
  break credit, and break balance. Log a 50.00-minute focus period or a
  10.00-minute break; Undo removes one logged period.
- Focus and logged breaks count toward the 8.00-hour goal. Unused earned credit
  does not. Each focus period earns 10.00 break minutes. Balances are separate
  for each date and may be negative.
- The progress bar has eight fixed one-hour sections. Fill stops at the goal;
  actual totals and percentages can exceed it.
- The week calendar defaults to this Sunday–Saturday week. Arrows switch
  between this week and next week. Events use the available day-box height;
  `+N more…` opens the full list when entries overflow.
- **Widgets** shows/hides Study Time and Week calendar. **Arrange widgets…**
  provides Up/Down ordering. Visibility and order persist, and the menu remains
  available when both widgets are hidden.

### Calendar

- A new installation starts empty; later launches reopen saved entries.
- Week opens by default, with Month available. Use Previous/Today/Next and the
  All/School/Life filter.
- Click a date to create an entry with that date preselected. Click an event
  label to edit it. Month markers and **View date…** open a day's entry list.
- Optional times use 12-hour display. Untimed events show only their title.
- Week labels and day lists have completion checkboxes. Completing an entry
  removes it from the active calendar; recurring completion affects one date.
- Drag an entry to move it. Recurring edits support occurrence/series choices;
  multi-day moves retain the full duration.
- Event colors, date rules, and day-group ordering are specified in
  [requirements](docs/requirements.md#calendar).

### Habits

- The monthly grid shows every date and up to 20 habit rows without scrolling,
  including 31-day months at the minimum 1180 × 760 window size. Navigate months
  to review history; the display follows the new month at local rollover.
- Click a done/not-done cell to toggle it. Double-click a numeric cell to enter
  its absolute daily amount. Values show completion status and two decimals.
- Tracking starts on creation. Earlier cells are blank and disabled; past
  tracked dates remain editable. Future dates are read-only.
- Click a Study Time cell to open the combined focus/break logger for that date.
  Its credited total comes from the same saved logs as Dashboard.
- Add/Edit Habit controls name, type, numeric target/unit, and group. **Effective
  from** applies target/type/unit changes from that date forward, preserving
  earlier outcomes. Past amount edits use the target applicable to that day.
  Name/group edits alone preserve planned targets.
- Long-term names are white; short-term names are blue. Drag names within a
  group to reorder; edit classification to change groups. Ordering persists.
- Click a habit name for Edit/Delete. Deletion requires confirmation and removes
  its history. Study Time remains required with the fixed eight-hour goal.
  The 20-habit limit includes the default Study Time and Scripture Study habits.
  Scripture Study starts as a check-in for its 10-minute daily goal.

### Sidebar and saved preferences

Dashboard stays visible and first. Drag visible Calendar/Habits tabs below it
to reorder. **Manage tabs** shows/hides them and remains accessible when both
are hidden. Hiding a tab preserves its data; Dashboard links can still open its
section. Tab visibility/order and Dashboard layout survive restart.

## Local data

| OS | Application-data directory |
|---|---|
| Windows | `%LOCALAPPDATA%\LifeDashboard` |
| macOS | `~/Library/Application Support/LifeDashboard` |
| Linux | `$XDG_DATA_HOME/LifeDashboard` when absolute; otherwise `~/.local/share/LifeDashboard` |

| File | Owner | Schema version |
|---|---|---|
| `calendar.sqlite3` | Calendar entries and recurring exceptions | 7 |
| `habits.sqlite3` | Habit definitions, logs, groups/order, and effective targets | 2 |
| `settings.sqlite3` | Tab visibility/order and Dashboard layout | 1 |

Calendar and Habits each have a **Database location** button that displays only
their file path. Dashboard reads those databases and has no separate database.
Print all locations without opening or creating files:

```powershell
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m life_dashboard --print-db-path
```

Paths are independent of the source folder, virtual environment, and application version.
Compatible existing data is retained through updates. Automatic upgrades back up
older databases before migration, verify migrated data, and preserve history.
See [storage and recovery requirements](docs/requirements.md#local-storage-and-recovery)
for schemas and compatibility details.

## Full backup and restore

Use **Backup/restore** in the sidebar:

1. **Create full backup…** saves one `.ldbackup` file covering all three databases
   and saved preferences. The completed archive is verified before it replaces
   an existing selected backup file.
2. **Restore full backup…** validates the selected archive and asks for
   confirmation. Close other LifeDashboard instances first. The app creates a
   verified full safety backup of current data before replacing files.
3. After a successful restore, the app reloads data and layout. Interrupted
   installation is recorded for recovery before normal database access on the
   next launch. If another instance blocks replacement, close it and reopen.

Pre-restore safety backups are retained beside the databases as
`LifeDashboard-before-restore-<timestamp>-<id>.ldbackup`. Keep databases, backups,
and recovery manifests private and out of Git.

## Verification

The repository uses unittest checks with disposable databases:

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q src/life_dashboard tests
git diff --check
```

On Windows/a graphical desktop, omit the `QT_QPA_PLATFORM=offscreen` prefix and
use the installed environment's Python. For a manual check, log and undo study
periods, edit a prior habit date, change a target's effective date, reorder/hide
widgets and tabs, then restart. Create and restore a full backup to review the
recovery flow.

See [requirements](docs/requirements.md), [decisions](docs/decisions.md), and
[roadmap](docs/roadmap.md) for the current behavior, implementation choices, and
maintenance scope.
