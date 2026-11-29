# Project Decisions

Confirmed implementation choices for LifeDashboard.

| Area | Decision |
|---|---|
| App type | Standalone desktop application |
| GUI framework | PySide6 with Qt Widgets |
| Visual theme | Black background, white text, green accents; readable monospaced retro-computer styling with less decoration and fewer borders |
| Navigation | Dashboard, Calendar, Habits, To-dos, Statistics, Quotes, Projects |
| Prototype data | In-memory only; no database, persistent storage, sync, backup, or export; reset everything on exit |
| Calendar ownership | Dashboard is the primary calendar; start empty rather than migrate Goodnotes entries |
| Calendar default | Week view; toggle to Month view; Sunday through Saturday |
| Dashboard | Quote of the day at the top, then Study Time logger and shared week calendar; Current week / Next week only; no undated to-do list or other habit logging |
| Week events | Separate colored labels with completion checkboxes; multiple colors visible on the same date |
| Month events | Separate colored marker for each event; click a date/marker for the day's event list and Add Event |
| Event completion | Remove from active calendar; for recurring events remove only that occurrence; scheduled-task completion also removes its to-do |
| Tests | Show opening and closing dates only, not the intervening dates |
| Multi-day Life events | Gray; show every date in the inclusive range |
| Event movement | Drag to another date or use the editor's date picker; recurring moves affect one occurrence; multi-day moves shift the full range and preserve duration; test moves shift both endpoints |
| Recurring deletion | Delete one occurrence or the entire series; confirm entire-series deletion |
| Recurring title | A title edit updates the whole series, including moved occurrences |
| Recurring time | Choose one occurrence or the entire series; a series-wide change replaces prior time overrides but preserves moved dates and excluded occurrences |
| Recurring identity | Type and corresponding color stay fixed as defining properties of the series |
| Recurrence schedule | Weekly / biweekly from start date; monthly on the start day number, skipping months without that date |
| To-dos | One list on To-dos; task-level date picker; brown when scheduled; manual up/down priority ordering; completion checkbox removes task and calendar entry |
| Habits | Only added habits; start with Study Time and Scripture Study; Add Habit and visible count; maximum 20 total including both defaults |
| Habit logging | Study Time on Dashboard; other daily done/not-done or quantity habits on Habits; added habits count from their addition date |
| Study and breaks | +50 focus minutes earns 10 break minutes; logged focus + logged breaks count toward the 8-hour goal; unused break credit does not; show raw focus, logged breaks, earned credit, credited goal time, and balance separately; negative balances allowed; reset daily |
| Statistics week | Sunday through Saturday |
| Prototype statistics | Credited-hours graph and averages; averages use all days as before; completion percentages use scheduled days through today; added habits use days on/after addition |
| Habit grid | Week and Month: one row per habit, one cell per day; completed, missed scheduled past day, not scheduled, and pending today/future each have a symbol, color, and tooltip |
| Untimed events | Show only the title; no “all day” label in calendar labels, tooltips, or selected-day event lists |
| Quotes | View/add/delete quotes with optional author; empty by default; plain text; quote of the day stable within the local day/session unless explicitly deleted; deletion replaces it or restores empty state |
| Projects | Add/delete projects; active/inactive toggle; add/edit/delete/complete/reopen next steps; only active projects’ unfinished steps appear on Dashboard below its week calendar |
| Project data | Separate from School Project calendar events; no implicit calendar entries; inactivity preserves steps; confirm deletion with its steps |
| Data preservation | Keep existing focus/break fields and collections; compute new goal total without rewriting logged values; no persistent store/schema exists to migrate; quotes/projects remain in memory until local saving is added |
| Future data scope | Local to each laptop; no automatic device sync |
| Future new installation | Starts with an empty personal database |
| Future data portability | Manual full backup/restore and CSV export; importing a backup is an explicit action; deferred beyond prototype |
| Repository privacy | Do not commit populated databases, backups, or personal exports |

Update this file if a confirmed implementation choice changes.
