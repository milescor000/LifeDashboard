# LifeDashboard Requirements

Current behavior of the Python/PySide6 Qt Widgets application on
`feature/animals`. Its tabs are Dashboard, Calendar, Habits, Macro Tracker, Statistics, Scripture Study, Wishlists, To-Do, Grades, Quotes, Book Reviews, Movie Reviews, Pokemon, and Animals. Launch instructions are
in [README](../README.md); implementation choices are in [decisions](decisions.md).

## Interface and navigation

- Use a black background, white text, green accents, and readable monospaced
  styling. Keep headings identical to sidebar labels and instructions concise.
- Remove the LIFE DASHBOARD sidebar logo; keep navigation accessible.
- Keep Dashboard visible and pinned first. Allow Calendar/Habits/Macro Tracker/Statistics/Scripture Study/Wishlists/To-Do/Grades/Quotes/Book Reviews/Movie Reviews/Pokemon/Animals to be hidden
  and visible tabs to be drag-reordered below Dashboard.
- Support one level of named, expandable sidebar groups. Manage tabs → Manage
  groups adds/renames/deletes groups, assigns tabs, and changes group order.
  Reorder whole groups by dragging sidebar headers or rows in Manage groups;
  retain the ↑/↓ alternative. Save the order, preserving each group's members,
  hidden tabs, and expanded/collapsed state; Dashboard stays fixed above groups.
  Deleting a group moves its tabs outside the remaining groups without deleting
  records or changing their visibility.
- Each non-Dashboard tab belongs to at most one group. Keep Dashboard fixed
  above all groups. Show unassigned/new tabs as unindented standalone rows after
  the groups, with no heading or labeled block.
- The selected group's checklist contains its checked members for removal and
  unchecked unassigned tabs for addition. Omit Dashboard and tabs assigned to
  other groups. To move a tab between groups, remove it from the source first,
  then add it to the destination. Reject stale attempts to take another group's
  tab instead of silently reassigning it.
- Drag tabs to reorder within their own group or among standalone tabs;
  do not change membership by dragging across groups. Preserve hidden-tab
  positions, group names/order/expanded state, and existing flat order. Opening
  a grouped tab from Dashboard expands its group without unhiding hidden tabs.
- Scroll the sidebar when needed while keeping Manage tabs/Backup accessible.
- Keep Manage tabs accessible so hidden tabs can be restored. Save visibility
  and complete ordering immediately and restore them after restart.
- Hiding a tab does not delete data or prevent Dashboard from reading it.
  Dashboard links can open a hidden section without changing its visibility setting.
- Display measurements, numeric values/targets/totals, and percentages with
  exactly two decimals. Preserve calculation/storage precision, including an
  unchanged amount opened in an editor. Dates, times, and day numbers keep
  their normal formats.

## Dashboard

- Show the live local date and 12-hour AM/PM clock at the top, updating each second.
- Pin a Quote of the day card above the configurable widgets. Use a saved random
  quote stable for each local day/restart, Open Quotes navigation, a useful empty
  state, and a card that grows to fit wrapped quotes and scrolls for longer text.
- Provide a combined Study Time widget with focused time, logged breaks,
  credited goal time, earned break credit, and break balance clearly separated.
  Keep other habit goals on Habits.
- Use exactly eight fixed one-hour progress sections with closed, uniform
  borders. Cap fill at 8.00 credited hours while showing actual totals and the
  uncapped goal percentage.
- Show one Sunday–Saturday week, defaulting to this week. Allow only this week
  and next week through arrows. Keep all seven columns visible. Scroll the Dashboard vertically when its widgets need more room.
- Reuse Calendar colors, event ordering, completion, editing, and moving.
  Measure wrapped event heights and use available day-box space. Expand only
  when more complete entries cannot fit; recalculate on resize.
- Widgets menu controls visibility of Study Time, Week calendar, and To-Do. An
  arrangement dialog provides Up/Down ordering. Persist both settings.
  Keep the menu and clock accessible even if every widget is hidden.

- Add a bordered widget titled exactly To-Do, showing only the first five active tasks in saved priority
  order, with an Open To-Do control and a useful empty state. Refresh after
  creation, editing, completion, priority changes, scheduling, linked completion, and restoration.
  Include this widget in saved visibility/order without resetting older layouts.

## Calendar

- Start empty on first use; retain saved entries across restarts and updates.
- Open in Week with Month available. Weeks run Sunday–Saturday. Provide
  previous/next navigation, Today, Reload, and All/School/Life filtering.
- Clicking a date opens a new entry with that date preselected. A Month marker
  or View date opens the day's list, which includes an Add/New entry control.
- Allow optional times with 12-hour display. If no time is selected, show only
  the title and omit an “all day” label.
- Show separate colored Week labels and separate colored Month markers.
  Keep crowded Calendar lists/markers accessible through scrolling as needed.
- Click labels to edit. Completion checkboxes in Week and day lists remove
  regular entries or only the selected recurring occurrence from the active calendar.
- Drag labels/markers to move entries; date fields also support movement.
  Recurring moves affect one occurrence. Multi-day moves shift the entire
  range and preserve its duration.

### Event types and dates

| Group | Type | Color | Dates shown |
|---|---|---|---|
| School | Homework | Blue | Due date |
| School | Exams & projects | Red | One selected date per entry; create independent opening/closing/due entries |
| School | Planned work | Orange | Planned work day |
| School | Organization | Yellow | Selected date |
| Life | One-time event | White | Selected date |
| Life | Weekly event | Green | Every seven days from start |
| Life | Biweekly event | Pink | Every fourteen days from start |
| Life | Monthly event | Purple | Start day number each month; skip months lacking that day |
| Life | Multi-day event | Gray | Every date in the inclusive range |
| Life | Scheduled to-do | Brown | Planned work day |

Only gray multi-day entries use a range. Red entries never fill intervening
exam dates. Event-type dropdown options use their category colors with readable
text on the dark menu.

### Day ordering

- Offer these School dropdown choices exactly: `1 - Before Midnight`,
  `2 - At Midnight`, `3 - In Class`. Place Life events in the bottom group
  automatically, without a Life dropdown option.
- Sort groups in that order, followed by category order: blue, red, orange,
  yellow, white, green, pink, purple, gray, brown. Within a category, timed
  entries sort by time before untimed entries. Use title and stable IDs to
  break ties. Month markers and day lists use the same ordering.
- Preserve an older School entry's saved bottom-group value until explicitly
  reassigned. Keep stored keys stable when adjusting presentation order in
  [calendar_policy.py](../src/life_dashboard/calendar_policy.py).

### Recurring edits

- Keep category/color fixed for an existing recurring series.
- A title edit applies to the whole series, including moved occurrences.
- A time edit offers one occurrence or the entire series. Series-wide time
  changes clear earlier time overrides while retaining moved dates/exclusions.
- Delete one occurrence or the entire series, with confirmation for deletion.
- Identify occurrences by series ID and original scheduled date. Store
  exceptions rather than an unlimited set of future occurrence rows.

## Habits

- Start with Study Time and Scripture Study; Macro Tracker links three macro goal
  rows into Habits. Show the used-slot count and Add Habit. Enforce 20 total for
  new additions; reject empty/duplicate names.
- Show one row per habit and one column per day of the selected month, all at
  once without scrolling. Support 31 days and 20 rows at the minimum
  1180 × 760 window size. Retain compact readable cells, names, headers, and
  tooltips with full dates, units, and applicable targets.
- Default to the current month, offer previous/current/next navigation, and
  follow the new current month on local month rollover.
- Track daily from creation. Earlier cells are blank, non-editable, and excluded
  from missed counts. Only today and yesterday are editable. Older dates are locked;
  an empty habit cell on a locked date counts as unfulfilled. Future dates remain
  unavailable until they enter the editable window.
- Show both explicit Failed entries (including today) and missed past days
  with a red outlined box and red X. Incomplete cells stay pending for both
  today and yesterday; only locked unfilled dates become failed automatically.
- Distinguish goal met, missed locked goal, pending editable dates, and future dates by
  symbols/colors. Do not display textual habit-type labels inside cells.
- A check-in cell lets the user explicitly choose Completed or Failed. Editable
  check-ins can be corrected or cleared. Numeric cells accept an amount only for
  today or yesterday and determine completion from that date’s target.
- Add/Edit Habit controls name, tracking type, numeric target, unit, and
  long-term/short-term classification. Show long-term names in white above
  short-term names in blue. Drag names to reorder within each group; persist order.
- Target/type/unit changes apply from the selected effective date forward,
  replacing later planned targets. Support future effective dates. Preserve
  earlier applicable targets, completion outcomes, and raw amounts. Name/group
  edits alone preserve schedules.
- Keep IDs, creation dates, and history on definition edits. Confirm deletion
  before removing the definition and its logs/target history. Study Time remains
  required, with its linked numeric type, unit, and eight-hour target fixed.
- Clicking a habit name selects its management controls even when all displayed
  cells precede creation. There is no active archiving feature.

### Macro Tracker

- Display a tab titled “Macro Tracker,” with the page heading identical to the sidebar text.
- Search the saved food database, select a food, enter serving amount (1.00 is the listed serving), and scale its calories, protein, and added sugar.
- Seed the initial saved-food database from the workbook’s Macro Database sheet. Allow adding, editing, and deleting reusable foods; existing logs preserve their food/nutrient snapshots.
- Offer Add one-off to log a name, per-serving calories/protein/added sugar,
  and serving multiplier to the selected editable day without inserting a
  reusable food. Persist the entry with no food-library link; include it in
  totals, linked habits, and backups, with normal amount editing/deletion.
  Keep the form's original date across midnight and retain drafts on save errors.
- Permit food logging, correction, and deletion for today and yesterday only. Older and future dates are locked. A dated food entry with zero nutrient values remains distinct from an empty food log.
- Start with 1,900–2,100 calories, at least 152 g protein, and at most 20 g added sugar. Goals are adjustable in this tab. Goal changes take effect from the change date forward; earlier goal history and completion outcomes stay unchanged.
- Link to the existing Calorie Goal, Protein Goal, and Sugar Goal Habits by stable IDs. Do not create duplicates when those definitions already exist. Update their numeric values and completion statuses when food entries or goals change.
- Make the food-name column widest; size numeric columns to their contents.
- At local midnight, automatically select the new current date and refresh its
  entry list/totals. An unlogged new day starts empty. Retain all older entries;
  yesterday remains selectable and editable. Rollover must not delete food logs.
  An edit/delete dialog crossing midnight must target its original entry date
  and continue to enforce the normal two-day editing window.
- Show daily totals and goal progress for all three measures. Save Macro Tracker data in `macro_tracker.sqlite3`.

### Study Time accounting

- Use manual controls; do not run a study/break session timer.
- Each focus log adds 50.00 focused minutes and earns 10.00 break minutes.
  Each break log adds 10.00 logged break minutes.
- Credited goal time equals focused minutes plus logged break minutes. Earned
  but unused credit does not count. Goal: 480 minutes / 8.00 hours.
- Balance equals earned credit minus logged breaks for that date. Permit
  negative balances; do not carry credits or deficits into another date.
- Undo removes one existing focus or break period. Removing focus also removes
  its earned credit. Recalculate totals, balance, and goal progress, and refuse
  subtraction when a full period was not logged.
- Dashboard always uses today. Study Time cells open the same combined logger
  for the selected tracked day. Both views derive values from the same raw
  integer counters; do not store an independent credited total.
- Scripture Study initially uses a done/not-done check-in for a 10-minute
  daily goal on Habits.

## Statistics

- Add a Statistics sidebar tab with the identical page heading. Preserve saved
  tab order/visibility; append the new tab to older valid saved orders.
- In Summary, offer only Weekly, Monthly, and Yearly periods; remove the redundant Up to date
  selector. Accept legacy cached summaries in older backups and regenerate current
  summaries without touching raw habit history.
- Keep the Summary footer concise, with explanations in tooltips. Fit all rows
  for up to 20 habits without vertical scrolling at 1180×760; at 20, distribute
  row heights across the entire viewport, leaving no blank bottom space. Elide long text
  rather than growing rows and retain full details in tooltips.
- Delete every cached Statistics row for a habit in the same transaction as
  deleting that habit/history. Remove it from plot choices and combined totals.
- Calculate and persist weekly, monthly, and yearly summaries for
  every existing habit. Show completed/tracked days, percentage, and averages
  for numeric habits. Display percentages and measurements with two decimals
  while retaining calculation precision.
- Limit all three Summary periods to the current local calendar year. Weeks run Sunday
  through Saturday, clipped at January 1. Allow reviewing earlier weeks/months
  this year. Yearly covers January 1 through today; future
  dates never count as failures.
- Track every elapsed day starting at habit creation. Completion requires a
  saved record that meets the applicable recorded target, including minimum,
  maximum, range, and check-in targets. A missing entry is unfulfilled even when
  a zero value would meet a maximum target.
- Numeric averages use only nonzero logged values within the selected period,
  with a period-specific average column label. Exclude missing and zero values
  from the average numerator and sample count; show no average when none remain.
  Preserve zero/missing dates in completion-percentage calculations under the
  existing goal rules, including pending dates in the tracked-day denominator.
  Use raw focus plus logged breaks for Study Time, presented in hours. Keep incompatible
  historical units in separate averages instead of combining them. Preserve
  the meaning of recorded historical types and targets.
- In all three Summary periods, highlight the highest completion percentage green and
  lowest red, including all ties. Exclude habits without tracked days. When the
  same value qualifies for both, use a split green/red highlight and explain it.
- Refresh summaries after habit or Macro Tracker changes, at local day/year
  rollover, on review, and after restart. Habit edits/deletions update summaries.
- Store only current-year derived summaries in `statistics.sqlite3`, versioned
  separately. Reset those summaries on January 1 or the first subsequent launch;
  reclaim freed pages. Preserve all original habit logs, definitions, target
  history, calendar records, food logs, and saved preferences.

- Keep Summary and Plots views within Statistics. Plots offers each existing
  habit and All habits combined, with Weekly completion / Monthly completion.
- Plot all elapsed weekly/monthly periods across the current local calendar
  year. Use Sunday–Saturday weeks clipped at January 1, partial current periods,
  and recorded targets/outcomes from the same saved summaries as the table.
- Anchor the first individual plot point to the habit creation date if it falls
  inside the first tracked period. Keep the full-year axis, but no line/point
  may start before creation. Combined plots start at the earliest tracked date.
- Use completed/tracked habit-days for individual percentages. For combined
  percentages, sum completed and tracked counts across habits before dividing;
  do not average per-habit percentages with unequal tracking spans.
- Show a fixed 0.00–100.00% vertical axis and January–December date axis. Hover
  details show dates, counts, and two-decimal percentages. Omit periods with zero
  tracked days; show true 0.00% for tracked but unfulfilled days. Do not plot future
  dates or dates before creation as failures.
- Refresh plots after corrections and day/year rollover. Start fresh each January
  1 while preserving all original habit history. Reuse Statistics schema 1;
  plotting is read-only and requires no new data-owning database or dependencies.

## Scripture Study

- Add a Scripture Study tab and matching heading. Append it to existing valid
  tab orders, preserve visibility/order, and support the same Manage tabs controls.
- Implement Book of Mormon Verse; show General Conference Talk as Coming Soon
  without a start button.
- Use the repository's `resources/Book of Mormon.pdf` as the verse source.
  Bundle the extracted offline catalog: 15 books, 239 chapters, 6,604 sequential
  verses, with book/chapter/verse references and source-page provenance. Exclude
  headers, summaries, footnotes/markers, and pronunciation-guide text. Verify
  book/chapter totals, consecutive verse numbers, and the source PDF checksum.
- Start at 1 Nephi 1:1. A session displays the current verse, a full ten-minute
  countdown, and one notes box. Store one text entry per completed session.
- Record the computer's local date/time when the window opens. On full timer
  completion, save the reflection, mark the existing linked Scripture Study
  habit completed for the start date, and advance exactly once. Close the window
  only after saving succeeds. Credit the start date across midnight/year rollover.
- Closing or interrupting a session before completion discards unfinished text,
  does not credit the habit, and does not advance. Restart the same verse with
  blank text and a fresh ten-minute timer. Detect prolonged heartbeat gaps or
  clock interruptions (including sleep) and require restarting the session.
- Allow one active session across app instances. Protect against repeated timer
  callbacks and stale progress. Save reflections, the habit record, and progress
  atomically across the Scripture/Habits databases; roll back failures. Keep
  notes in the open window and offer Retry when completion cannot be saved.
- Link the existing Scripture Study habit by ID, retaining renames. Require its
  applicable type to be Done / not done. If missing, let the user add a check-in
  named Scripture Study and link it; never silently replace a definition/history.
- Keep book/chapter/verse navigation and add Display verse. On opening the
  tab or changing a selector, clear/hide the browsing verse text and reflections
  until Display is pressed. Explicitly displayed content can refresh after saves;
  selecting another verse requires Display again. Timed sessions show their verse
  immediately. Display reveals scripture text and all completed reflections.
  Browsing does not move reading progress. Preserve
  distinct entries across rereadings. After Moroni 10:34, wrap to 1 Nephi 1:1.
- Persist verses, progress, and completed reflections in `scripture_study.sqlite3`
  outside the repository. Keep Scripture history across years; the Statistics
  annual reset only affects derived Statistics summaries.

## Wishlists

- Reduce visual density using separate Gift ideas and Budget views with generous
  spacing. Remove Profile notes from every profile, but retain its saved text
  in SQLite and full backups. Preserve category tabs and all saved data; view
  switching must not discard draft budget values.

- Add a Wishlists sidebar tab with a matching page heading. Preserve existing
  saved tab order/visibility and append Wishlists to older valid orders.
- Create named profiles for gift recipients and switch between profiles.
- Allow drag and left/right-arrow reordering of category tabs per person; save
  positions immediately, preserve selection, reject stale changes, and revert
  failed moves without losing an invalid/unsaved budget draft.
- Give every profile a General category initially. Display a separate gift table
  in each category tab. Allow adding/renaming categories and deleting empty
  non-default categories. Preserve one default category, which may be renamed.
- Require a nonblank gift name and a category belonging to its person. Support
  adding, editing, moving between categories, and confirmed deletion of gifts.
  Prices are optional nonnegative amounts with at most two decimals, stored as
  integer cents. Preserve the difference between unpriced and a zero price.
- Save a separate budget amount and selected gifts for every person. Save the
  amount when editing finishes or Save budget is pressed; checkboxes in category
  tables add/remove gifts from a separate budget table. Removing a selection must
  keep the gift. Selected item edits/deletions update the budget immediately.
- Show the priced subtotal and remaining budget with two decimals, permit and
  highlight over-budget plans, and count unpriced selected gifts explicitly.
  Exclude unknown prices from totals rather than presenting the plan as fully priced.
- Purchased confirms the destructive action, then atomically deletes selected
  gifts for that person only and resets their budget amount to blank. Preserve
  unselected gifts, categories, other people, and other tabs. Failure rolls back
  both deletion and budget reset; stale confirmations cannot purchase changed lists.
- Start empty and show useful Add person guidance when no profiles exist.
  Reject blank or duplicate names, including case-insensitive duplicates.
- Save gift/category/selection changes immediately and remember the selected
  profile across restarts. Refreshes must not erase budget drafts.
- Confirm before deleting a profile and its gift list. Delete only that person;
  retain other profiles and all other tab data. Deleting the final person restores
  the empty state.
- Use revisions to reject stale edits/deletes from another app instance. On save
  failure, retain the text, explain the failure, and offer Retry or confirmed
  Reload. Block profile/tab switching, closing, and backup/restore while a dirty
  draft cannot be saved. Never report a failed write as saved.
- Preserve original freeform text in storage/backups without a notes editor. During the backed-up
  schema-1 upgrade, copy each nonblank line to an unpriced General item exactly
  once. Keep repeated lines, original profiles/revisions/timestamps/selection,
  and exact original notes. Verify conversion and integrity before committing.
- Persist profiles, categories, gifts/prices, budgets, revisions/timestamps, notes, and selected-person state
  in `wishlists.sqlite3`, with an independent versioned schema outside Git.
  Include Wishlists in the existing full-backup/restore flow.

## To-Do

- Provide a simple To-Do list with an identical sidebar/page heading; start empty.
- Add/edit titles, confirm explicit deletion, and use manual priority order,
  highest first, with dragging and Higher/Lower controls. Save immediately.
- Completing a task deletes it; do not retain completed records or display a
  completed-history control. Delete its linked Calendar entry in the same commit.
- Schedule a task on a chosen planned work day as a brown untimed single-date
  Scheduled to-do entry. Retain the task and link in To-Do. Scheduling an already
  linked task updates its event rather than creating duplicates.
- Calendar, its selected-day list, and Dashboard calendar completion delete both
  linked records atomically. Preserve both on failure; reject stale changes.
- Synchronize titles in either direction; Calendar moves/time edits stay supported.
  Linked entries must retain the single-date To-do category. Explicit Calendar
  deletion unlinks and preserves the task; explicit To-Do deletion deletes both.
- Save links, active tasks, priorities, revisions, and timestamps in `todos.sqlite3`,
  schema 2. Back up schema 1, verify active records unchanged, and purge its old
  completed history. Keep the original backup. Do not reconstruct source tasks
  removed by older one-way transfers or modify those unlinked Calendar entries.
- Include both owners in full backup/restore. Accept schema-1 archives through
  isolated upgrade, retain the source archive/safety copy, and validate cross-file
  links before restore. Preserve saved tab/widget order and visibility.

## Grades

- Add a separate Grades tab and matching heading. Start with no classes.
- Define each class's name and exact A/A− percentage thresholds; enforce a
  nonblank unique name per semester and 0≤A−<A≤100. Allow editing definitions
  without deleting saved values; classes cannot be individually removed.
- Show four table columns: Class, Current grade, Change since last week, Maximum
  possible grade. Manually enter current/maximum values in a form opened by
  Enter grades or double-clicking a grade. Blank and zero must remain distinct.
- Use local Sunday–Saturday weeks. New weeks show blank current/maximum inputs
  without deleting prior values/classes. Preserve classes across January 1.
  Compare against the immediately preceding week only; missing values show —.
- Show the signed change in percentage points, green positive/red negative/white
  unchanged. Show a letter beside both current and maximum percentages and
  preview both in the entry form: A at/above the class's A cutoff, A− at/above
  its A− cutoff, otherwise Below A−. Do not append “possible” to letter labels.
- Accept non-negative weekly percentages above 100 for extra credit. Store
  integer hundredths within SQLite's signed-integer capacity and display two
  decimals; keep class threshold rules unchanged.
  Reject stale forms and forms crossing into a different week/semester while
  retaining their input for correction. Save valid changes immediately.
- New Semester requires confirmation, archives the previous semester/classes/
  weekly records, and creates an empty active class list. Retain archived data
  in the database and backups; historical-semester UI is outside this prototype.
- Own `grades.sqlite3`, version 2: semesters, classes/thresholds, weekly values.
  Before upgrading version 1, make and verify a retained database backup. Rebuild
  only the weekly table to remove the 100% constraint, verifying every record,
  ID, revision, row order, blank, and zero across active and archived semesters.
  Roll back on failure. Validate both schema versions in full backups; upgrade
  older versions in staging, preserving the source archive and safety copy.

## Quotes

- Add a separate Quotes tab and matching heading. Support saved quote creation,
  editing, full-text viewing, optional attribution, and confirmed deletion.
- Use one random daily Dashboard selection, persisted across restarts and stable
  while navigating/adding quotes. Refresh on local midnight or next launch.
  Consecutive days may select the same quote. Editing today's quote updates its
  text; deleting it chooses a replacement or returns to a useful empty state.
- Own `quotes.sqlite3`, version 1: quote records/revisions and daily selection.
  Reject stale edits/deletes; keep failed form drafts available for retry.
- Include both new owner databases in full backup/restore and append tabs to
  older valid saved sidebar orders while preserving existing order/visibility.

## Book Reviews and Movie Reviews

- Provide separate tabs/headings and separate databases, initially empty.
- Add/edit a title, required author for books only, and score from 0 to 5 in
  exact 0.5 steps. Movie forms/tables have no author field. Require nonblank
  titles; allow repeated titles for rereads/rewatches.
- Store scores as integer half-point units (0–10), displaying two decimals.
  Reject invalid values without rounding them to an allowed score.
- Sort by case-insensitive title A–Z, score descending, or score ascending.
  Break ties consistently by title/author/stable ID. Persist each tab's sort
  choice in Settings; selection follows a review when sorting changes.
- Enclose the sort dropdown and its arrow in a complete border on both review
  pages, keeping the same options and keyboard/mouse selection behavior.
- Confirm deletion; revisions protect stale edits/deletes; keep failed form
  input available for retry. Save changes immediately.
- Own `book_reviews.sqlite3` and `movie_reviews.sqlite3`, both schema 1.
  Include records and UI preferences in full backup/restore. Initialize absent
  owners in staging for older backups, retaining source and safety copies.

## Pokemon

- Provide a sidebar tab and matching heading named Pokemon for a Pokemon Unbound
  playthrough. Keep themes and nickname records local and initially empty.
- Let the user choose any of the 18 standard types: Normal, Fire, Water,
  Electric, Grass, Ice, Fighting, Poison, Ground, Flying, Psychic, Bug, Rock,
  Ghost, Dragon, Dark, Steel, and Fairy.
- Maintain a separate overarching, multiline nickname theme for each type.
  Edit with Save/Cancel; saving blank text clears only that type's theme.
- Add, view, edit, and confirm deletion of used nickname records. Each record
  contains a required Pokemon/species, required nickname, and one theme type.
  Show Used nickname as the first table column, Pokemon / species as the second.
  For dual-type Pokemon the user chooses the theme type; changing that type
  moves only the record. Do not alter themes or other records.
- Accept free-text species/names without requiring an online Pokedex. Allow
  repeated names as distinct records. Sort by case-insensitive Pokemon/species,
  then nickname and stable ID; show empty states per type.
- Commit saves immediately; retain failed form input and reject stale
  theme/nickname edits or deletions using revisions.
- Own `pokemon.sqlite3`, schema 1. Include themes/records in full recovery;
  older archives initialize an empty Pokemon owner in staging. Preserve other
  tab data and append Pokemon to older saved sidebar orders without changing
  their order, hidden tabs, or groups.

## Animals

- Provide an Animals sidebar tab and matching heading, based on the unchanged
  eight reference modules in `resources/prp source code/`. Run on the existing
  Qt Widgets/Python stack without importing the terminal app or adding pandas.
- Begin with no groups, types, or personal animal records. Groups contain types;
  types contain animal profiles. Add/rename/delete groups and types. Confirm
  cascading deletions and preserve unrelated categories/data.
- Retain all 15 identity/profile columns and 20 scored traits from PRP. Require
  a common name and all ratings (finite 1–5); other profile fields may be blank
  free text. Preserve user-entered case, ranges, units, and multiline pros/cons.
  Compare names by Unicode casefold: group names unique globally, type names
  unique per group, animal common names unique per type.
- Preserve the original scales and weights, equal within each tier:
  priority 50% (Availability, Expense, Activity, Coolness, Corey, Kathryn),
  secondary 35% (Environmental Control, Time Commitment, Hardiness, Handling,
  Bonding, Danger, Destructiveness, Odor), other 15% (Required Space, Dietary
  Complexity, Vet Availability, Intelligence, Noise, Cleanliness).
- Calculate scores using exact weights and half-even rounding to four decimal
  places for ranking. Retain imported rating precision. Display numeric values
  with two decimals and expose the four-decimal ranking value in tooltips.
- Offer descending Top 64 global, combined group, and individual type rankings,
  breaking ties by casefolded common name/group/type and stable ID. Show each
  animal's source group/type. Provide full profile viewing and editing with
  recalculated rankings, inline errors, and retained failed-save drafts.
- Move a type with its complete contents to another group, move one animal to
  another type, or merge all source animals into a destination and delete the
  source type after confirmation. Use atomic transactions and stable IDs;
  duplicate destination names abort the entire move/merge. Revisions reject
  stale changes, including category deletions after contents have changed.
- Import old PRP group-folder/type-CSV data explicitly. Read UTF-8/BOM files;
  validate all rows and expected columns, preserve empty categories, and skip
  generated combined_summary.csv/top_64_global.csv reports. Recompute scores
  instead of trusting cached totals. Import all or nothing, without editing
  source files or overwriting existing animals. No automatic source scanning.
- Export the displayed view to a user-selected CSV with all profile/rating
  columns, four-decimal totals, and source group/type. Replace output atomically;
  do not automatically generate reports merely when viewing data.
- Own `animals.sqlite3`, schema 1, outside the repository. Add Animals to older
  sidebar orders while preserving order, hidden tabs, and groups. Backup format
  10 includes all fourteen owners; older formats initialize Animals empty in
  staging and preserve their source archives plus current-data safety copies.

## Local storage and recovery

### Location and ownership

Use the stable per-user LifeDashboard directory outside the repository:

| OS | Directory |
|---|---|
| Windows | `%LOCALAPPDATA%\LifeDashboard`; fallback `~/AppData/Local/LifeDashboard` |
| macOS | `~/Library/Application Support/LifeDashboard` |
| Linux | Absolute `$XDG_DATA_HOME/LifeDashboard`; otherwise `~/.local/share/LifeDashboard` |

- Calendar owns `calendar.sqlite3`; Habits owns `habits.sqlite3`; Macro Tracker
  owns `macro_tracker.sqlite3`; Statistics owns `statistics.sqlite3`; Scripture Study owns `scripture_study.sqlite3`; Wishlists owns `wishlists.sqlite3`; To-Do owns `todos.sqlite3`; Grades owns `grades.sqlite3`; Quotes owns `quotes.sqlite3`; Book Reviews owns `book_reviews.sqlite3`; Movie Reviews owns `movie_reviews.sqlite3`; Pokemon owns `pokemon.sqlite3`; Animals owns `animals.sqlite3`; global UI preferences own `settings.sqlite3`.
  Dashboard reads these owners and has no separate database. Paths do not depend on branch, checkout, or virtual environment.
- Each data tab's Database location button displays its file path only. No
  folder-opening action or global/sidebar location button is provided.
  `python -m life_dashboard --print-db-path` prints all paths without opening files.
- Commit successful changes immediately. Preserve unrelated records and raw
  precision. Use revisions to refuse stale calendar/definition changes and
  atomic integer increments/corrections for study periods. Report failures visibly.

### Current schemas

Each file has its own `PRAGMA user_version`.

| File/version | Tables and purpose |
|---|---|
| Calendar 7 | `calendar_events`: IDs, titles, category, dates, optional time, urgency, revisions/timestamps. `calendar_exclusions` and `calendar_overrides`: removed/moved/time-adjusted occurrences. `calendar_legacy_entries`: retained migration recovery snapshots. |
| Habits 3 | `habit_definitions`: identity, name, configuration, creation date, classification/order, revisions/timestamps. `habit_daily_logs`: raw focus/break counters and stored Scripture check-in field. `habit_logs`: dated amounts and recorded metadata. `habit_targets`: effective dates/types/targets/units. `legacy_habit_metadata`: retained recovery names/flags. |
| Macro Tracker 1 | `macro_foods`: reusable foods and serving nutrients. `macro_entries`: dated serving amounts and nutrient snapshots. `macro_goals`: effective-dated daily thresholds. `macro_habit_links`: stable IDs for the existing three Habits goals. |
| Statistics 1 | `statistics_state`: current calendar year/calculation date. `habit_statistics`: per-habit period dates, completion counts/percentages, and numeric averages grouped by unit. Derived only; original records stay in Habits. |
| Scripture Study 1 | `scripture_verses`: verified offline text and references. `scripture_progress`: next ordinal, reading cycle, revision. `scripture_entries`: session ID, verse/cycle, start/end timestamps, start-date habit credit, 600-second duration, notes, linked habit ID. |
| Wishlists 2 | `wishlist_profiles`: stable ID, person name, retained legacy notes (no UI editor), revision, timestamps. `wishlist_state`: selected profile ID. `wishlist_categories`: person-owned categories with one default. `wishlist_items`: person/category, gift name, nullable integer price in cents, budget selection. `wishlist_budgets`: nullable integer budget in cents per person. Composite foreign keys prevent cross-person category links. |
| To-Do 2 | `todos`: stable ID, title, priority, revision, timestamps, unique nullable Calendar event ID. Legacy completion column remains zero; completed tasks are deleted. Linked scheduling/completion and title edits use attached SQLite transactions. |
| Grades 2 | `grade_semesters`: one active semester, retained older semesters. `grade_classes`: names, A/A− thresholds, revisions, semester links. `grade_weeks`: Sunday week key, nullable non-negative current/maximum grades in integer hundredths including values above 100%, revision. |
| Quotes 1 | `quotes`: text, attribution, revision. `quote_day`: local selection date and quote ID with safe nulling on deletion. |
| Book Reviews 1 / Movie Reviews 1 | Independent `reviews` tables: stable ID, title, author (books required; movies empty), integer half-point score, and revision. |
| Pokemon 1 | `pokemon_themes`: 18 type keys, multiline theme text, revision. `pokemon_nicknames`: stable ID, type foreign key, Pokemon/species, used nickname, revision; indexed by type. |
| Animals 1 | `animal_groups`: stable IDs, names/casefold keys, revisions. `animal_types`: group foreign key, scoped names/keys, revisions. `animals`: type foreign key, name/key, profile and rating JSON, overall score as integer ten-thousandths, revision. Cascading foreign keys; unique names within scope; ranking index. |
| Settings 1 | `preferences`: JSON tab order, hidden tabs, Dashboard widget layout, named tab groups/membership/expanded state, and per-review-tab sort. |

Enforce foreign keys. Calendar children refer to stable event IDs; recurring
override time NULL inherits, empty clears time, and `HH:MM` sets a time. Habit
deletion removes its history only after confirmation.

Canonical code: [Calendar storage](../src/life_dashboard/calendar_store.py),
[Habits schema](../src/life_dashboard/habit_schema.py),
[Habits storage](../src/life_dashboard/habit_store.py),
[preferences](../src/life_dashboard/preferences.py),
[Scripture storage](../src/life_dashboard/scripture_store.py), and
[Wishlists storage](../src/life_dashboard/wishlists_store.py), and
[To-Do storage](../src/life_dashboard/todo_store.py).

### Compatibility and migrations

- Refuse unsupported/newer/incomplete schemas rather than substituting empty data.
  Back up existing data before upgrades and use transactional migrations.
- Older combined Calendar/Habits files migrate through a verified original
  backup and staged separate files. Compare records and check integrity/foreign
  keys before switching; retain the original backup. `storage-split.json`
  records interrupted installation for startup recovery.
- Habits versions 1 and 2 upgrade to schema 3 with a backup. Seed target history
  only for version 1; retain version 2's existing effective target timeline.
  Name target columns explicitly so upgraded and fresh SQLite files behave
  identically despite different physical column orders. Verify original records
  and integrity before committing; roll back failures without resetting data.
- Food logging before an existing linked habit's creation date must succeed
  without backdating that habit or filling its pre-creation cells.
- Recover formerly archived habits with their history. Preserve original names
  in metadata when duplicate recovered names need suffixes. Retain an over-limit
  recovered collection intact and block adding until its total is below 20.
- Keep populated files, sidecars, backups, and manifests out of Git. Tests use
  temporary databases rather than personal records.

### Full backup and restore

- Keep Backup/restore accessible in the sidebar. Create one `.ldbackup` ZIP
  archive covering Calendar, Habits, Macro Tracker, Statistics, Scripture Study, Wishlists, To-Do, Grades, Quotes, Book Reviews, Movie Reviews, Pokemon, Animals, and settings/preferences.
- Pause writers for coherent SQLite snapshots. Include a manifest, SHA-256
  checksums, and record fingerprints; verify before replacing a selected backup.
- Use full-backup archive format 10 for all fourteen databases. Accept earlier
  formats 1 (three files), 2 (four files), 3 (five files), 4 (six files), 5 (seven files), 6 (eight files), 7 (ten files), 8 (twelve files), and 9 (thirteen files); initialize missing owners in
  isolated staging, and rebuild derived Statistics after reopening. Preserve
  resumable restores started by older versions.
- Validate complete archive contents, supported owner schemas, records,
  integrity/foreign keys, and preferences before restore confirmation/replacement.
  Validation uses an empty temporary directory, never a live profile directory.
- Make and retain a verified full backup of current data before replacement.
  Stage restored files, close live handles, install each file atomically, verify
  the result, then reopen owners and reload layout/data.
- Use `storage-restore.json` to complete interrupted installation before normal
  startup access. Retain safety backups/staging on errors. Refuse changed current
  data or ambiguous/missing candidates instead of overwriting newer edits.
- Keep older/other instances closed during updates and restore. A blocked
  replacement reports an error; closing those instances allows recovery on reopen.

## Habit history reset

Offer a confirmed reset on Habits. Clear past habit entries and focus/break logs together. Preserve today’s records, habit IDs, groups, order, target schedules, and linked tabs’ source data. Exclude earlier dates from tracking and statistics.

## Dashboard, To-Do, and Animals refinements

Each To-Do task has a saved checklist with add, rename, complete, reopen, and delete actions. Completing or deleting a parent removes its subtasks, including when completed through Calendar. Draw the Animals ranking selectors with a continuous right border.
