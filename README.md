# LifeDashboard

A Python-based laptop dashboard for keeping habits, calendar events, and important personal information easy to see and update.

**Project status:** Runnable interface prototype (temporary in-memory data).

## Planned first version

- Main page with the current date and a live 12-hour clock.
- Calendar for school and personal events, following the existing color key.
- Upcoming-events view.
- Habit tracking for study time and scripture study.
- Undated to-do list with an option to schedule items on the calendar.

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

Python 3.10 or newer is required. From the repository directory:

```sh
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell (use this instead of the line above)
# .venv\Scripts\Activate.ps1
python -m pip install -e .
python -m life_dashboard
```

You can also launch with `life-dashboard` after installation. Run on a desktop
with a graphical display. On Linux, Qt may require your distribution's XCB
libraries (including `libxcb-cursor0` on Debian/Ubuntu).

### What works

- Five sidebar sections, a live local 12-hour clock, and a dark terminal theme.
- An empty Week calendar, Month view, date navigation, School/Life filters,
  and event entry by clicking a date. Calendar week start follows the system
  locale while the final product choice remains TBD.
- Date-only or timed events, test open/close windows, multi-day events, and
  weekly, biweekly, and monthly Life recurrence. Monthly events skip months
  without their start day. Events are labeled by type; the first event's color
  accents each calendar cell. Upcoming events use each event's color.
- Dashboard upcoming events for today plus the next six days.
- Focus logging (+50 minutes and +10 minutes break credit), break logging
  (+10 minutes taken), an eight-hour progress bar, and scripture check-in.
  Dashboard and Habits stay in sync. Each local day has a fresh habit log;
  earlier logs remain available in this session's statistics.
- Add undated to-dos, assign or remove a planned date, and mark them done.
  Scheduled tasks appear on the calendar in brown; completion removes them.
- Week (Sunday–Saturday), Month, and Year statistics with a daily study graph,
  eight-hour goal line, averages, and completion percentages. Denominators
  include all calendar days in the selected period, including future days.

**All entries are temporary.** Closing the app clears every event, task, and
habit log. There is no database, backup, CSV export, or device sync. Event
editing/deletion and arbitrary habit creation are not part of this prototype.

### Verification

```sh
python -m unittest discover -s tests -v
```

For a headless Linux environment:

```sh
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
```
