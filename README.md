# LifeDashboard

A Python-based laptop dashboard for keeping habits, calendar events, and important personal information easy to see and update.

**Project status:** Runnable interface prototype (temporary in-memory data).

## Planned first version

- Main page with the current date and a live 12-hour clock.
- Calendar for school and personal events, following the existing color key.
- Current-week / next-week calendar on the Dashboard.
- Habit tracking for study time and scripture study.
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

1. **Dashboard:** log +50 minutes of focus and +10 minutes of break. Review the
   break balance and eight-hour progress bar. Switch Current week / Next week.
   The calendar is empty initially; there is no undated task list here.
2. **Calendar / Week:** click a date, then Add Event. Add two events of different
   types on the same date to see separate colored labels. Check one to complete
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
8. **Statistics:** compare Week (Sunday–Saturday), Month, and Year. Averages and
   completion include every day in the selected period, including future days
   as zero. Newly added habits count only days from their addition date.

**All data is temporary.** Closing the app clears events, tasks, added habits,
and logs. No database, persistent storage, sync, backup, or export is included.
The legacy automated UI tests describe the older interface and have not been
updated for this revision. Use the manual walkthrough above for these refinements.
