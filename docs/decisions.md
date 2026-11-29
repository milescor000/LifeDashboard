# Project Decisions

Confirmed implementation choices for LifeDashboard.

| Area | Decision |
|---|---|
| App type | Standalone desktop application |
| GUI framework | PySide6 with Qt Widgets |
| Visual theme | Black background, white text, green accents; readable monospaced retro-computer styling with less decoration and fewer borders |
| Navigation | Dashboard, Calendar, Habits, To-dos, Statistics |
| Prototype data | In-memory only; no database, persistent storage, sync, backup, or export; reset everything on exit |
| Calendar ownership | Dashboard is the primary calendar; start empty rather than migrate Goodnotes entries |
| Calendar default | Week view; toggle to Month view; Sunday through Saturday |
| Dashboard | Study Time logger first, then the shared week calendar; Current week / Next week only; no undated to-do list or other habit logging |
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
| Study and breaks | +50 focus minutes earns 10 break minutes; +10-minute break log; 8-hour daily focus goal; negative break balances allowed; reset balance daily |
| Statistics week | Sunday through Saturday |
| Prototype statistics | All days in selected period, including future days as zero; added habits use days on/after addition; explain denominators in the UI |
| Future data scope | Local to each laptop; no automatic device sync |
| Future new installation | Starts with an empty personal database |
| Future data portability | Manual full backup/restore and CSV export; importing a backup is an explicit action; deferred beyond prototype |
| Repository privacy | Do not commit populated databases, backups, or personal exports |

Update this file if a confirmed implementation choice changes.
