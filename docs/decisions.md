# Project Decisions

Implemented choices for the Dashboard, Calendar, and Habits app on `main`.
[Requirements](requirements.md) describe the current behavior; [README](../README.md)
contains launch and usage instructions.

## Interface

| Area | Decision |
|---|---|
| Platform | Local desktop application using Python 3.10+, PySide6, and Qt Widgets |
| Appearance | Black background, white text, green accents, readable monospaced styling, and concise labels |
| Tab headings | Exactly Dashboard, Calendar, and Habits, matching their sidebar labels |
| Sidebar | Dashboard remains visible and first; Calendar/Habits can be hidden and drag-reordered; Manage tabs remains accessible |
| Dashboard header | Local date and live 12-hour AM/PM clock, independent of widget visibility |
| Dashboard widgets | Combined Study Time and Week calendar; Widgets menu controls visibility and an arrangement dialog provides Up/Down ordering |
| Saved layout | Tab visibility/order and widget visibility/order persist in application settings |
| Number presentation | Measurements, numeric targets/totals, and percentages display two decimals; dates and structural counts retain normal formatting; stored precision is preserved |

## Calendar

| Area | Decision |
|---|---|
| First use | Empty calendar; reopen the same saved records on later runs |
| Views | Default Week, Sunday–Saturday; Month and previous/next/today navigation available |
| Dashboard schedule | One week at a time, this week by default, with current/next-week arrows only |
| Event presentation | Colored Week labels with completion checkboxes; separate colored Month markers; titles alone when untimed |
| Available height | Dashboard measures wrapped event heights and expands only for actual overflow; crowded Calendar views keep their entries accessible |
| Event types | School and Life together by default, with filters; category colors and date rules are listed in [requirements](requirements.md#event-types-and-dates) |
| Red entries | One combined Exams & projects category; separate single-date entries for opening, closing, or due dates |
| Gray entries | Multi-day Life events appear on every date in their inclusive range |
| Brown entries | Scheduled to-do date means the planned work day; the entry is stored in Calendar |
| Day ordering | Three School choices: `1 - Before Midnight`, `2 - At Midnight`, `3 - In Class`; Life is placed last automatically |
| Within-group ordering | Category order, then timed entries by time, then untimed entries; stable title/ID tie breakers |
| Completion | Remove a regular entry or just the completed recurring occurrence from the active calendar |
| Recurring identity | Series ID plus original date identifies an occurrence; category/color stay fixed for an existing series |
| Recurring edits | Title applies to the series; time can apply to one occurrence or the series; deletion offers occurrence/series choices |
| Movement | Drag or edit dates; recurring movement affects one occurrence, multi-day movement preserves duration |
| Sorting configuration | `DAY_GROUPS` and `EVENT_TYPE_ORDER` in [calendar_policy.py](../src/life_dashboard/calendar_policy.py); stored keys remain stable |

## Habits and study

| Area | Decision |
|---|---|
| Defaults and limit | Study Time and Scripture Study initially; maximum 20 total habits for new additions |
| Tracking | Daily from creation; before-creation cells blank/non-editable, prior tracked dates editable, future dates read-only |
| Grid | Full selected month and up to 20 rows visible without either scrollbar at supported sizes, including 31 days at 1180 × 760 |
| Types | Done/not-done toggles and numeric absolute daily amounts with positive targets and optional units |
| Groups | Long-term white above short-term blue; drag ordering within each group persists; classification changes through editing |
| Effective targets | Target/type/unit changes apply from their selected effective date forward and replace later planned targets; earlier outcomes and dated amounts remain intact |
| Definition edits | Retain habit IDs and history; name/group edits alone preserve target schedules |
| Deletion | Confirm before deleting the definition and its logs/target history; Study Time remains required |
| Study accounting | Each manual focus log adds 50.00 focused minutes and earns 10.00 break minutes; each logged break adds 10.00 break minutes |
| Goal credit | Focus plus logged breaks count toward 8.00 hours; earned but unused credit does not |
| Break balance | Derived separately for each date; negative balances allowed; no carryover |
| Corrections | Undo one logged period at a time; removing focus removes its earned credit; guard against subtracting unlogged periods |
| Progress bar | Eight fixed one-hour sections with a closed border; visual fill saturates at eight hours, actual totals/percentage remain uncapped |
| Shared study value | Dashboard and the selected Habits day use the same saved raw focus/break counters; no separate stored credited total |
| Scripture Study | Initially a done/not-done check-in for a 10-minute daily goal, logged on Habits |

## Storage and recovery

| Area | Decision |
|---|---|
| Ownership | Calendar owns `calendar.sqlite3`; Habits owns `habits.sqlite3`; global preferences own `settings.sqlite3`; Dashboard reads existing owners |
| Location | Stable per-user LifeDashboard application-data directory outside the repository, independent of branch, source folder, and virtual environment |
| Current schemas | Independent `PRAGMA user_version`: Calendar 7, Habits 2, settings 1 |
| Save behavior | Commit successful edits immediately; preserve unrelated records, timestamps, IDs, and numeric precision; guard study increments/corrections atomically |
| Conflicts | Revisions reject stale calendar/definition edits; errors never substitute empty data or claim a failed write succeeded |
| Database-location controls | Per-data-tab button displays only its file path; CLI prints all paths; no global location button |
| Compatibility | Backed-up, verified migrations retain older records and recorded habit outcomes; unknown/newer/incomplete formats are refused |
| Recovered definitions | Preserve formerly archived habits and history; resolve duplicate recovered names while retaining original metadata; keep over-limit recovered collections and block adding until below 20 |
| Full backup | One validated `.ldbackup` archive contains all three owner files, preferences, checksums, and record fingerprints |
| Restore | Validate before confirmation/replacement, create a full current-data safety backup, stage verified files, close handles, install and verify, then reload the app |
| Interrupted work | Durable split/restore manifests allow startup recovery before normal access; changed/ambiguous files are refused rather than overwritten |
| Privacy | Populated databases, sidecars, backup archives, and recovery state stay outside Git; verification uses temporary databases |
