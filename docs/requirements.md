# LifeDashboard Requirements

This is the working product specification for the first version of LifeDashboard. It records decisions made during planning and can be extended later.

## Purpose

Build a Python-based personal dashboard for a laptop. It will be the user's primary calendar and a convenient place to track study time, scripture study, to-dos, and other goals added later.

## Application and visual direction

- Run as a standalone desktop window.
- Use Python with PySide6 and Qt Widgets.
- Use a dark retro-computer, ASCII-inspired visual style.
- Use a black background and white text, with green accents for study progress and active controls.
- Use a monospaced, terminal-inspired appearance while keeping text easy to read.

## Navigation

Use a sidebar so the main page stays focused as new sections are added. Initial sections:

- Dashboard
- Calendar
- Habits
- To-dos
- Statistics

Dashboard cards should open their corresponding detailed sections. Additional sections can be added later without adding everything to the main page.

## Main page

- Show the current date and a live 12-hour clock with AM/PM.
- Show upcoming events for the next seven days.
- Show today's habit information: study progress, break balance, and scripture-study check-in.
- Show the undated to-do list.
- Keep the layout uncluttered; detailed information lives in the sidebar sections.

## Calendar

The dashboard will be the user's main calendar. Start with an empty calendar rather than migrating entries from Goodnotes.

### Calendar views and behavior

- Open in Week view by default; allow toggling to Month view.
- The calendar week start day is still to be chosen.
- Show School and Life events together by default, with a filter for either group.
- Date-only events are the default; allow an optional time.
- Clicking a calendar date opens a new event entry with that date preselected.
- Do not use separate desktop notifications for calendar events; the upcoming-events list and calendar views are sufficient.

### School event colors

| Display color | Event type | Date behavior |
|---|---|---|
| Blue | Homework | Due date |
| Red | Tests and projects | Tests span their open-to-close window; projects use their due date |
| Orange | Work to do on a planned day | The date is a planned work day, not necessarily a due date |
| Yellow | Organizational tasks | Calendar date |

- Tests have both an open date and a close date and appear across that date range.
- Homework titles should support formats such as `HT - HW 293031`.

### Life event colors

| Display color | Event type |
|---|---|
| White | One-time event (the Goodnotes key used black; show it as white on the dark interface) |
| Green | Weekly recurring event |
| Pink | Biweekly recurring event |
| Purple | Monthly recurring event |
| Gray | Multi-day event |
| Brown | To-do assigned to a calendar day |

Use high-contrast labels so every event type remains readable on the black background.

## To-dos

- Keep unscheduled to-dos in an undated list on the Dashboard and To-dos section.
- Allow an undated to-do to be assigned to a calendar day.
- For a brown to-do, the assigned date means the planned day to do it; it does not imply a due date.
- Show scheduled to-dos in brown on the calendar.
- When a task is marked done, remove it from the active to-do list and calendar. Do not show a completed-task history.

## Habits

Support both done/not-done habits and quantity-based habits. More habits can be added later.

### Study time and breaks

- The daily study goal is 8 hours of focused study time; breaks do not count toward it.
- Use manual log buttons because study sessions are timed on the user's watch; do not require a built-in timer.
- Each focus-period button press adds 50 minutes of focused study time and earns 10 minutes of break credit.
- Each break button press logs 10 minutes of break time; press it multiple times for longer breaks.
- Breaks may be logged before or after the focus periods that earn them. The break balance may therefore be negative during the day.
- Reset the break balance each day; do not carry credits or deficits into the next day.
- On the Dashboard, show focused study time as a numeric total and a progress bar toward the 8-hour goal. Show break balance separately.
- Calculate the monthly study average across all calendar days, counting no-study days as zero.

### Scripture study

- Daily goal: 10 minutes.
- Track as done or not done.

## Statistics

Provide a Statistics section with **Week**, **Month**, and **Year** ranges.

- Week means Sunday through Saturday.
- For study time, show a graph of daily focused hours with an 8-hour goal line and an average-hours summary.
- For each tracked goal, show relevant measures such as completion percentage or average quantity.
- Calculate completion percentage using the days the habit was scheduled; missed scheduled days count as incomplete.

## Personal data and portability

- Store personal calendar, to-do, and habit data locally on the laptop; do not sync automatically across devices.
- Keep application files separate from the populated personal database.
- Installing the app on another laptop should create a fresh, empty database. Data moves only if the user deliberately imports a backup.
- Provide a manual full backup/restore option and spreadsheet-friendly CSV exports.
- Keep populated databases, backups, and personal exports out of the GitHub repository. Version application code, database schema, and safe sample data instead.

## Later implementation details

- Choose exact color values and available monospaced fonts while implementing the theme.
- Decide the backup-file format and the CSV export layout.
