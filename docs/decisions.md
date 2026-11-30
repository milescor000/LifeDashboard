# Project Decisions

Confirmed implementation choices for LifeDashboard.

The active persistent prototype has Dashboard, Calendar, and Habits. Other
sections below are future product decisions; their legacy in-memory UI remains
available separately. [README.md](../README.md) describes the active launcher.

| Area | Decision |
|---|---|
| App type | Standalone desktop application |
| GUI framework | PySide6 with Qt Widgets |
| Visual theme | Black background, white text, green accents; readable monospaced retro-computer styling with less decoration and fewer borders |
| Navigation | Active prototype: Dashboard fixed at the top; Calendar and Habits draggable below it with locally saved order. Future sections remain To-dos, Statistics, Quotes, and Projects. |
| Prototype data | Each data-owning tab uses its own local SQLite file; Dashboard reads those owners. No sync or user-facing backup/export yet. |
| Calendar storage location | Stable per-user application-data directory outside Git; Calendar owns `calendar.sqlite3`, Habits owns `habits.sqlite3`; application navigation preferences use `settings.sqlite3`. |
| SQLite schema | Independent `PRAGMA user_version` per file: Calendar v7, Habits v1, settings v1. Legacy combined Calendar schemas 4–6 are split through verified staging and a retained original backup; [schema details](requirements.md#tables-and-schema-versions). |
| Saved event identity | Stable event/series IDs and category keys; original scheduled dates identify recurring occurrences; foreign-key child rows cascade only when their parent entry is deleted |
| Recurring storage | Store exclusions and moved-date/time overrides rather than all future instances; override time `NULL` inherits, empty string removes a time, and `HH:MM` sets one |
| Atomic edits and conflicts | Save an entry and its exceptions together; preserve unrelated rows; per-entry revisions reject stale updates/deletes; retain creation timestamps and update modified timestamps |
| Schema evolution | Ordered non-destructive migrations in a transaction; back up every existing versioned database before upgrading; abort on backup failure and roll back migration failures |
| Migration backups | SQLite-consistent backups beside the source; legacy split retains `calendar.before-split-<timestamp>-<suffix>.sqlite3` and a resumable `storage-split.json` manifest. Never overwrite an unrecognized existing destination. |
| Storage errors | Refuse unsupported newer, unrecognized unversioned, or incomplete schemas; never reset an existing database to recover from a failure; show errors and preserve unsaved editor input |
| Calendar ownership | Dashboard is the primary calendar; start empty rather than migrate Goodnotes entries |
| Calendar default | Week view; toggle to Month view; Sunday through Saturday |
| Dashboard | Live local date and 12-hour AM/PM clock at top; combined study/break widget; one Sunday–Saturday week at a time, current/next only. Calendar entries use measured available height; expand only for actual overflow. Other habit goals stay on Habits; Quotes and Projects await integration. |
| Week events | Separate colored labels with completion checkboxes; multiple colors visible on the same date |
| Month events | Separate colored marker for each event; click a date/marker for the day's event list and Add Event |
| Event completion | Remove from active calendar; for recurring events remove only that occurrence; scheduled-task completion also removes its to-do |
| Tests | One combined red Exams & projects category; create independent single-date opening/closing/due events. No range or intervening dates. |
| Multi-day Life events | Gray; show every date in the inclusive range |
| Event movement | Drag to another date or use the editor date picker; recurring moves affect one occurrence; gray multi-day moves preserve full duration; red entries move as independent single-date entries. |
| Recurring deletion | Delete one occurrence or the entire series; confirm entire-series deletion |
| Recurring title | A title edit updates the whole series, including moved occurrences |
| Recurring time | Choose one occurrence or the entire series; a series-wide change replaces prior time overrides but preserves moved dates and excluded occurrences |
| Recurring identity | Type and corresponding color stay fixed as defining properties of the series |
| Recurrence schedule | Weekly / biweekly from start date; monthly on the start day number, skipping months without that date |
| To-dos | One list on To-dos; task-level date picker; brown when scheduled; manual up/down priority ordering; completion checkbox removes task and calendar entry |
| Habits | Start with Study Time and Scripture Study; up to 20 total habits; creation-date tracking, editable definitions and history, confirmed permanent deletion. Study remains required and tied to the fixed 8.00-hour goal. |
| Habit logging | Study manual focus/break controls on Dashboard and linked historical day editor; other habits on Habits. Daily check-ins toggle; numeric cells edit absolute totals, goal and unit configurable. Editing a definition retains raw values and recorded type/goal/unit metadata. |
| Study and breaks | +50 focus minutes earns 10 break minutes; logged focus + logged breaks count toward the 8-hour goal; unused break credit does not; show raw focus, logged breaks, earned credit, credited goal time, and balance separately; negative balances allowed; reset daily |
| Statistics week | Sunday through Saturday |
| Prototype statistics | Credited-hours graph and averages; averages use all days as before; completion percentages use scheduled days through today; added habits use days on/after addition |
| Habit grid | Full selected month, every date and up to 20 habit rows visible together without either scrollbar; compact cells, normal date/day formatting, month navigation and automatic local month rollover. Before creation is blank/non-editable; prior tracked dates remain editable; future dates are read-only. |
| Untimed events | Show only the title; no “all day” label in calendar labels, tooltips, or selected-day event lists |
| Quotes | View/add/delete quotes with optional author; empty by default; plain text; quote of the day stable within the local day/session unless explicitly deleted; deletion replaces it or restores empty state |
| Projects | Add/delete projects; active/inactive toggle; add/edit/delete/complete/reopen next steps; only active projects’ unfinished steps appear on Dashboard below its week calendar |
| Project data | Separate from School Project calendar events; no implicit calendar entries; inactivity preserves steps; confirm deletion with its steps |
| Data preservation | Split legacy combined data only after backup and row/integrity verification. Preserve calendar IDs/exceptions, all habit values and precision, timestamps, revisions, and historical metadata. Resume an interrupted install before any normal owner opens. Never reset data on errors. |
| Future data scope | Local to each laptop; no automatic device sync |
| New calendar installation | Empty on first use only; reopen the same compatible local database on subsequent launches; do not seed sample events |
| Future data portability | User-facing manual full backup/restore and CSV export remain deferred; importing a backup will be explicit; automatic migration backups are upgrade protection |
| Repository privacy | Do not commit populated databases, backups, or personal exports |
| Number presentation | Exactly two decimal places for measurements, numeric values/goals/totals, and progress percentages. Format only for display; keep raw integer focus/break minutes and full stored numeric precision. Opening an editor without changing its displayed value does not round the saved value. |
| Study progress bar | Eight fixed one-hour sections. Fill saturates at 8.00 credited hours; width and section count stay fixed. Actual focused/credited totals and goal percentage remain uncapped. |
| Habit groups | Long-term (white) above short-term (blue); classify in Add/Edit Habit; drag names to reorder within the same group. Persist group and order in Habits; cross-group moves use classification editing. |
| Habit archiving removal | No archive/restore behavior. Restore all formerly archived definitions and logs; distinguish duplicate recovered names while retaining original names in migration metadata. If recovered total exceeds 20, retain all and block adding until below 20. |
| Global preferences | `settings.sqlite3` holds app-wide tab order; Dashboard has no database. Future data-owning tabs get separate named SQLite files and independent versioned migrations. |

Update this file if a confirmed implementation choice changes.
