# LifeDashboard Requirements

Working specification for a standalone Python desktop dashboard. The current
phase is a runnable PySide6 / Qt Widgets UI prototype with in-memory data only.

## Interface and navigation

- Keep Dashboard, Calendar, Habits, To-dos, and Statistics in the sidebar.
- Use a black background, white text, green accents, and a readable monospaced,
  retro-computer style. Prefer clear labels, generous spacing, and few borders
  over dense terminal decorations.
- Show the live local date and a 12-hour clock with AM/PM.
- Calendar and to-do state starts empty. Begin with Study Time and Scripture
  Study as the only added habits. Reset all data on exit.

## Dashboard

- Place today's Study Time logger first: numeric focused time, progress toward
  eight hours, focus/break buttons, and separate break balance.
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
- Date-only events are the default; allow an optional time.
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
  and links back to the Dashboard logger.
- Other habits are logged on Habits. Support daily done/not-done habits and
  daily quantity totals with a positive goal and an optional unit.
- New habit names, goals, and daily logs are in-memory only. Added habits are
  scheduled daily from their addition date; management of arbitrary schedules
  and habit removal are deferred.

### Study Time and breaks

- Daily goal: eight hours of focused study, excluding breaks.
- Manual +50 minute focus button: add 50 focused minutes and earn 10 minutes
  of break credit. No built-in session timer; timing happens on the watch.
- Manual +10 minute break button: record 10 break minutes; repeat for longer
  breaks. Breaks may be logged before earning credit, so balance may be negative.
- Reset daily break credit/balance and today's counters at local midnight.
  Keep prior daily logs only while this app session remains open.
- Monthly study averages use all calendar days, including unlogged days as zero.

### Scripture Study

Daily 10-minute goal, tracked as done/not done on Habits.

## Statistics

- Offer Week, Month, and Year; weeks mean Sunday–Saturday.
- Show a daily focused-hours graph, an eight-hour goal line, and an
  average-hours summary. Show completion measures for each added habit and
  average quantities for quantity habits.
- Use each habit's scheduled days as the completion denominator; missed days
  count as incomplete. Both defaults are daily. For this prototype, selected
  periods include future days as zero; added habits count only days on or
  after addition. State this in the interface.

## Data scope and later work

- No database, persistent storage, sync, backup, or export in this prototype.
- Do not seed the calendar or to-do list with sample or personal data.
- Keep private records, populated databases, and secrets out of Git.
- Future full app: personal data local to each laptop, no automatic device
  sync, a fresh empty database on installation, and deliberate manual full
  backup/restore plus CSV export. These remain deferred product decisions.
