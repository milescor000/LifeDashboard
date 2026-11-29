# LifeDashboard

A Python-based laptop dashboard for keeping habits, calendar events, and important personal information easy to see and update.

**Project status:** Runnable interface prototype (temporary in-memory data).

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
.venv/bin/python -m life_dashboard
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
