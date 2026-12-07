# Project Decisions

Implemented choices for the Dashboard, Calendar, Habits, Macro Tracker, Statistics, Scripture Study, Wishlists, To-Do, Grades, Quotes, Book Reviews, Movie Reviews, Pokemon, and Animals app
on `feature/animals`.
[Requirements](requirements.md) describe the current behavior; [README](../README.md)
contains launch and usage instructions.

## Interface

| Area | Decision |
|---|---|
| Platform | Local desktop application using Python 3.10+, PySide6, and Qt Widgets |
| Appearance | Black background, white text, green accents, readable monospaced styling, and concise labels |
| Tab headings | Exactly Dashboard, Calendar, Habits, Macro Tracker, Statistics, Scripture Study, Wishlists, To-Do, Grades, Quotes, Book Reviews, Movie Reviews, Pokemon, and Animals, matching their sidebar labels |
| Sidebar | No LIFE DASHBOARD logo; Dashboard remains visible and first; other tabs can be hidden and drag-reordered; Manage tabs remains accessible |
| Dashboard header | Local date and live 12-hour AM/PM clock, independent of widget visibility |
| Dashboard quote | Always above the configurable widgets; random saved quote stable for the local day/restart; empty state and Open Quotes |
| Dashboard widgets | Combined Study Time, Week calendar, and bordered To-Do card (first five tasks); Widgets menu controls visibility and an arrangement dialog provides Up/Down ordering |
| Sidebar groups | One level of named expandable groups; Dashboard fixed above; unassigned tabs appear outside groups without a heading or indentation; create/rename/delete/assign/reorder in Manage groups; deleting a group leaves its tabs standalone and preserves data/visibility |
| Group ordering | Drag sidebar group headers or Manage groups rows to reorder whole groups; ↑/↓ remains available; preserve contents, hidden membership, and collapse state |
| Group assignment | Checklist shows the selected group's members for removal and only unassigned tabs for adding; remove from the current group before adding elsewhere; individual tab dragging only reorders within its existing group or standalone tabs |
| Saved layout | Tab visibility/order/grouping, group expansion, review sorts, and widget visibility/order persist in application settings |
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
| Defaults and limit | Study Time, Scripture Study, and linked macro-goal habits; maximum 20 total habits for new additions |
| Tracking | Daily from creation; before-creation cells blank/non-editable; only today and yesterday editable; incomplete today/yesterday cells remain pending, explicit Failed selections remain visible, older blank cells become unfulfilled when locked; future dates unavailable until they enter the two-day window |
| Grid | Full selected month and up to 20 rows visible without either scrollbar at supported sizes, including 31 days at 1180 × 760 |
| Types | Binary cells explicitly select Completed or Failed; numeric cells accept daily amounts and use minimum, maximum, or range targets |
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
| Ownership | Calendar owns `calendar.sqlite3`; Habits owns `habits.sqlite3`; Macro Tracker owns `macro_tracker.sqlite3`; Statistics owns `statistics.sqlite3`; Scripture Study owns `scripture_study.sqlite3`; Wishlists owns `wishlists.sqlite3`; To-Do owns `todos.sqlite3`; Grades owns `grades.sqlite3`; Quotes owns `quotes.sqlite3`; Book Reviews owns `book_reviews.sqlite3`; Movie Reviews owns `movie_reviews.sqlite3`; Pokemon owns `pokemon.sqlite3`; Animals owns `animals.sqlite3`; global preferences own `settings.sqlite3`; Dashboard reads existing owners |
| Location | Stable per-user LifeDashboard application-data directory outside the repository, independent of branch, source folder, and virtual environment |
| Current schemas | Independent `PRAGMA user_version`: Calendar 7, Habits 3, Macro Tracker 1, Statistics 1, Scripture Study 1, Wishlists 2, To-Do 2, Grades 2, Quotes 1, Book Reviews 1, Movie Reviews 1, Pokemon 1, Animals 1, settings 1 |
| Save behavior | Commit successful edits immediately; preserve unrelated records, timestamps, IDs, and numeric precision; guard study increments/corrections atomically |
| Conflicts | Revisions reject stale calendar/definition edits; errors never substitute empty data or claim a failed write succeeded |
| Database-location controls | Per-data-tab button displays only its file path; CLI prints all paths; no global location button |
| Compatibility | Backed-up, verified migrations retain older records and recorded habit outcomes; unknown/newer/incomplete formats are refused |
| Habits upgrade | Seed missing target history for schema 1 only; preserve schema 2 timelines. Explicit target-column lists support both fresh and altered files; verify original records and integrity before committing |
| Recovered definitions | Preserve formerly archived habits and history; resolve duplicate recovered names while retaining original metadata; keep over-limit recovered collections and block adding until below 20 |
| Full backup | One validated `.ldbackup` archive contains Calendar, Habits, Macro Tracker, Statistics, Scripture Study, Wishlists, To-Do, Grades, Quotes, Book Reviews, Movie Reviews, Pokemon, Animals, settings/preferences, checksums, and record fingerprints; archive format 10 includes fourteen database files; older three-/four-/five-/six-/seven-/eight-/ten-/twelve-/thirteen-file archives initialize missing owners without discarding source data |
| Restore | Validate before confirmation/replacement, create a full current-data safety backup, stage verified files, close handles, install and verify, then reload the app |
| Interrupted work | Durable split/restore manifests allow startup recovery before normal access; changed/ambiguous files are refused rather than overwritten |
| Privacy | Populated databases, sidecars, backup archives, and recovery state stay outside Git; verification uses temporary databases |

## Macro Tracker

| Area | Decision |
|---|---|
| Initial database | Import the workbook's Macro Database rows into `macro_tracker.sqlite3`; each row is one serving with calories, protein, and added sugar |
| Daily entries | Search saved foods and log a serving multiplier for today or yesterday only; older and future dates are locked |
| One-off entries | Add a named nutrient snapshot and serving multiplier directly to the selected day, with `food_id` NULL; no saved-food/search entry; normal totals, habit updates, amount edits, deletion, and backup inclusion; schema stays at version 1 |
| Food library | Foods can be added, edited, or deleted. Existing entries retain their nutrient snapshots when a food definition changes or is removed |
| Starting goals | 1,900–2,100 calories, at least 152 g protein, and at most 20 g added sugar |
| Habit connection | Update the existing Calorie Goal, Protein Goal, and Sugar Goal habits by stable IDs; never create duplicates when present |
| Creation boundary | Retain existing habit creation dates; yesterday's food can be logged even when a linked habit starts today, leaving its earlier cells blank |
| Target history | Goal changes start today. Prior habit outcomes and prior goal targets remain intact |
| Midnight rollover | Automatically select the new local date and its food list/totals; retain all saved food history and yesterday editing |
| Empty days | No entry differs from a logged zero-nutrient food. A locked day with no entries is unfulfilled for each macro goal |

## Statistics

| Area | Decision |
|---|---|
| Scope | Summary table: Weekly, Monthly, Yearly; Plots: Weekly/Monthly completion; current local calendar year only |
| Plot selections | Each habit or All habits combined; fixed 0.00–100.00% axis, full January–December date range, partial current periods, hover dates/counts/percentages |
| Combined plots | Sum completed habit-days / sum tracked habit-days; exclude untracked periods, pre-creation and future dates; true tracked zero is 0.00% |
| Plot start | First point clipped to creation date inside its initial week/month; full-year axis retained; combined starts at earliest tracked date |
| Deleted habits | Atomically remove all cached Statistics rows when deleting a habit/history; omit it from selectors and combined totals |
| Plot ownership | Read-only Qt Charts view of existing Statistics schema-1 summaries; refresh after corrections/year rollover; no new dependencies or schema changes |
| Periods | Sunday–Saturday weeks clipped at January 1; select previous weeks/months this year; Yearly means January 1 through today |
| Completion | Completed / tracked elapsed days from creation, using recorded targets; include zero/missing and pending dates in the denominator; exclude future and pre-creation dates |
| Averages | Mean of nonzero logged values in the selected period; exclude zero/missing samples; show — for no samples; use credited study hours and separate historical units |
| Presentation | Compact Summary footer with tooltip details; fit up to 20 rows at 1180×760 without vertical scrolling; at 20 fill the entire viewport; one row per habit in saved group/order; completion percentages and averages use two decimals; average-column heading matches the period |
| Rankings | All highest completion cells green and all lowest red; habits without tracked days are unranked; split green/red when the same value is both |
| Storage | Separate `statistics.sqlite3`, schema 1; save derived period summaries and calculation year/date; refresh on source changes and restart |
| Retention | On January 1 or next launch, replace the prior year's summaries and reclaim pages; retain original Habits history and all other tab data |
| UI fixes | Failed and missed habit cells share a red outlined box/X; food-name column stretches while numeric food columns fit contents |

## Scripture Study

| Area | Decision |
|---|---|
| Scope | Book of Mormon Verse is implemented; General Conference Talk is a Coming Soon label |
| Source | Repository PDF; bundled validated catalog of 6,604 verses / 239 chapters / 15 books, including source pages and PDF checksum; PDF parsing is a developer-only build step |
| Reading sequence | First verse initially; advance after successful completion only; wrap after the final verse and increment the reading cycle |
| Timer | Full 600 seconds using monotonic time and heartbeat checks; sleep/prolonged gaps interrupt rather than finish; one active session across instances |
| Notes | One plain-text entry per completed session; preserve earlier entries on later reading cycles; group history by verse |
| Restart | Same verse, blank notes, new ten-minute timer; unfinished text is discarded |
| Habit credit | Existing Scripture Study check-in, linked by ID; completion applies to the local date the window opened, including after midnight |
| Missing/changed habit | Preserve history/renames; explain how to restore a missing check-in or correct its type rather than creating duplicate definitions |
| Atomic save | Attached SQLite transaction saves reflection, Habits record, and reading progress together; retries are idempotent; retain text on failure |
| History navigation | Book/chapter/verse selectors stay; text/history hidden initially and after selection changes until Display verse is pressed; browsing does not change progress; timed study text stays immediate |
| Ownership | `scripture_study.sqlite3`, schema 1; retain completed reflections and progress across years and include them in full backups |

## Wishlists

| Area | Decision |
|---|---|
| Profiles | Named gift recipients, with create/switch/delete controls; start empty |
| View layout | Separate Gift ideas and Budget views; Profile notes removed for all people; retain existing text in SQLite/backups without an editor |
| Gift ideas | Category tabs with separate tables; every item belongs to one person's category; General initially; item names/prices/category editable; gift deletion confirmed |
| Category order | Drag or left/right arrows; save per profile using existing positions; preserve selected category and other profiles |
| Categories | Add/rename; delete only empty non-default categories; retain one renameable default category |
| Prices | Optional nonnegative exact integer cents; display two decimals; distinguish blank and zero |
| Budgets | Independent saved amount and gift selections per person; checkbox selections across categories populate a separate live budget table; removing a selection keeps the gift |
| Budget totals | Sum known prices; display remaining funds and unpriced count; allow highlighted negative balance; blank budget is unset |
| Purchased | Confirm, atomically delete only selected gifts and reset that person's budget amount; keep other gifts/people/categories; reject stale confirmations |
| Saving | Save item/category/selection changes immediately; budget on editing-finished or Save budget; remember selected person; retain drafts on errors |
| Legacy notes | Back up schema 1; copy nonblank lines to General items once, including duplicates; preserve exact original text in storage/backups without a UI editor; notes are separate from items |
| Deletion | Confirm removal of one person and their list; preserve every other person/tab; restore empty guidance after the last deletion |
| Conflicts | Revision checks protect other-instance edits/deletes; failed drafts block switching/closing/restore until saved or explicitly reloaded |
| Ownership | `wishlists.sqlite3`, schema 2; profiles, categories, items/prices, budgets, notes, revisions/timestamps, selection; full backup format 10 contains fourteen files and accepts both Wishlists schemas |

## To-Do

| Area | Decision |
|---|---|
| Scope | Simple active list; empty initially; sidebar/page heading To-Do |
| Priority | Manual highest-first order; drag and Higher/Lower; persist immediately; new tasks last |
| Completion | Delete immediately, with no completed-task history; linked completion from either side atomically deletes both records |
| Dashboard | Bordered widget titled To-Do, showing first five tasks; scheduled tasks remain until completed |
| Scheduling | Chosen planned work date; retain task with unique Calendar link to one brown untimed event; rescheduling reuses it |
| Edits | Titles synchronize both ways; Calendar moves/times allowed; linked type remains single-date Scheduled to-do |
| Explicit deletion | To-Do deletion confirms and deletes both; Calendar deletion unlinks and keeps task unscheduled |
| Atomicity | Attached SQLite transactions and rollback journals for scheduling, edits, and completion; failures/stale operations preserve data |
| Ownership | `todos.sqlite3`, schema 2; active tasks/positions/revisions/timestamps/Calendar links; fourteen-file archive format 10 accepts schemas 1 and 2 |
| Migration | Backup schema 1, preserve/verify all active records, purge completed rows, retain original; old unlinked Calendar transfers remain unchanged |
| Recovery | Validate cross-file links; upgrade older archives in staging; keep source archives and pre-restore safety copies |

## Grades

| Area | Decision |
|---|---|
| Ownership | Separate Grades tab and `grades.sqlite3`, schema 2; no connection to habit goals |
| Classes | Permanent within semester; name plus per-class A/A− thresholds; editable without losing weekly values; no individual delete |
| Weekly entry | Manual current/maximum percentage inputs; local Sunday reset shows blank fields; prior weeks retained; classes do not reset at New Year |
| Comparison | Immediately preceding week's current grade only; signed percentage-point change; green positive/red negative/white equal; — if either value absent |
| Letter display | Both current and maximum percentages show A at/above the class's A cutoff, A− at/above its A− cutoff, otherwise Below A−; form previews both; no “possible” suffix |
| Precision | Non-negative weekly percentages may exceed 100% for extra credit; exact integer hundredths within SQLite capacity, two-decimal display; blank distinct from zero; class cutoffs stay 0–100% |
| Upgrade/recovery | Back up and verify schema 1 before removing the weekly 100% cap; verify all saved rows, IDs, revisions, and ordering, with transactional rollback; retain the original copy; archives support Grades 1 and 2 with isolated staging upgrades |
| Semester reset | Confirm New Semester; archive former classes/weekly values in storage/backups; start empty; no historical semester UI yet |
| Conflicts | Revisions and active-week/semester guards; keep form input when saving fails |

## Quotes

| Area | Decision |
|---|---|
| Ownership | Separate Quotes tab and `quotes.sqlite3`, schema 1; text, optional attribution, revisions, daily selection |
| Management | Create/edit/read full text; confirmed deletion; stale changes rejected and failed form drafts retained |
| Daily quote | Random saved quote selected once per local day, persisted across restarts; can repeat on different days |
| Collection changes | Adding preserves today's choice; editing updates its text; deleting selected quote chooses a replacement or empty state |
| Dashboard | Quote of the day always at top, above configurable widgets; full text with line breaks, room for eight lines, scroll for longer quotes, Open Quotes |
| Recovery | Full backup format 10 contains fourteen files; older formats 1–9 initialize absent owners in staging, preserving source/safety copies |

## Book Reviews and Movie Reviews

| Area | Decision |
|---|---|
| Scope | Separate tabs/page headings, initially empty; no shared personal collection |
| Fields | Title and score; author required for books, absent for movies; repeated titles allowed |
| Rating | 0–5 in half-point increments; store integer steps 0–10 and display two decimals |
| Sorting | Title A–Z (case-insensitive), score high-to-low, score low-to-high; deterministic title/author/ID ties; per-tab saved sort; fully enclosed dropdown border with inset arrow on both pages |
| Edits | Immediate saves, revision guards, failed draft retention, confirmed deletion |
| Ownership | `book_reviews.sqlite3` and `movie_reviews.sqlite3`, independent schema 1; Settings owns grouping/sort UI preferences |
| Recovery | Archive format 10 contains fourteen files; formats 1–9 accepted; validate both review owners and group/sort settings before restore |

## Pokemon

| Area | Decision |
|---|---|
| Scope | Pokemon Unbound nickname notebook; sidebar and heading both Pokemon; initially empty personal data |
| Types | All 18 standard Pokemon types, each with an independent multiline nickname theme |
| Records | Free-text Pokemon/species and used nickname, assigned to one chosen theme type; user chooses for dual types; repeated names are separate records |
| Management | Save/Cancel theme editor; add/edit records, change their type, and confirm deletion; table columns Used nickname then Pokemon / species; retain sorting by case-insensitive species/nickname and stable ID |
| Data safety | Immediate saves, stable record IDs, revision conflict protection, retained failed form drafts; deleting a record leaves all themes intact |
| Ownership | `pokemon.sqlite3`, independent schema 1; no changes to existing owner schemas; append tab to saved orders while preserving visibility/groups |
| Recovery | Fourteen-file archive format 10 includes Pokemon; formats 1–9 supported with empty missing owners in staging and a verified full pre-restore safety copy |

## Animals

| Area | Decision |
|---|---|
| Scope | Recreate PRP as an Animals Qt Widgets tab; leave the eight reference Python files unchanged; no pandas dependency and no seeded personal animal data |
| Hierarchy | Groups → types → animals, with stable IDs, scoped casefolded unique names, renaming, confirmed cascading deletion, and full profiles |
| Profile | Preserve the original 15 identity/description fields and all 20 ratings; descriptive ranges/costs/units remain free text; ratings are finite 1–5 |
| Scoring | Original equal-per-tier 50% / 35% / 15% weights and five-point guides, including Corey/Kathryn; exact rational calculation, half-even four-decimal ranking totals; two-decimal UI with precise-score tooltips |
| Views | Descending type ranking, combined group ranking, and global Top 64; deterministic common-name/group/type/ID tie order; view/edit full profiles |
| Moves | Atomic single-animal moves, whole-type moves, and confirmed merge-all/delete-source; refuse duplicate names and stale snapshots instead of overwriting or partially moving data |
| Compatibility | Explicit all-or-nothing UTF-8 PRP folder import; preserve source files and empty categories; ignore generated summaries and cached totals; export the displayed ranking with full profiles and source labels |
| Ownership | Separate schema-1 `animals.sqlite3` in the stable per-user directory; existing owner schemas and source files unchanged; preserve saved sidebar order/groups/visibility |
| Recovery | Fourteen-database archive format 10, with formats 1–9 supported through isolated staging; validate profile data and recomputed scores before replacement; full pre-restore safety backup |

## Restarting habit history

Use the local date as the new tracking start for existing habits. Keep the original creation timestamp and target schedules. Earlier dates appear blank and do not count as misses. Cancel is the default.

## Dashboard, To-Do, and Animals refinements

Dashboard content scrolls vertically and the week schedule reserves 360 pixels of height. Subtasks belong to their parent in To-Do schema v3 and use cascading deletion. Only the parent is scheduled in Calendar and shown in Dashboard priorities. Animals ranking dropdown arrows sit inside the control border.
