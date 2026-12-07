# LifeDashboard

LifeDashboard is a local desktop app built with Python, PySide6, and Qt Widgets.
The `feature/animals` prototype has fourteen tabs: **Dashboard**, **Calendar**,
**Habits**, **Macro Tracker**, **Statistics**, **Scripture Study**, **Wishlists**, **To-Do**, **Grades**, **Quotes**, **Book Reviews**, **Movie Reviews**, **Pokemon**, and **Animals**. It saves calendar entries, habit history, food
logs, saved foods, goals, derived Statistics summaries, Scripture reflections/progress, wishlists, to-dos, weekly grades, quotes, book/movie reviews, Pokemon nickname themes/records, animal rankings/profiles, and interface preferences locally.
The interface uses a black background, white text, green accents, and monospaced
text.

## Run the app

Use Python 3.10 or newer and a graphical desktop. Open the folder containing
`pyproject.toml` in VS Code. Close older app instances before installing an update.

### Windows PowerShell

Run each line separately. The short environment path avoids Windows path-length
problems:

```powershell
py -m venv "$env:USERPROFILE\ld-venv"
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m pip install -e .
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m life_dashboard
```

If the environment already exists, reuse it and run the last two commands.
After replacing or moving the source folder, repeat the install command from
that folder. Keep the application-data directory described below.

For this prototype, download the ZIP from `feature/animals`, extract it
to a new folder, and run the install command from the folder containing
`pyproject.toml`. An editable installation points to that specific folder;
downloading a different ZIP alone does not change which copy Python runs.

If an earlier ZIP reports `NOT NULL constraint failed: habit_targets.goal_mode`,
install the updated branch and launch again. Its corrected migration backs up
and upgrades the existing Habits file; do **not** delete or reset your databases.
The failure came from differing SQLite column orders in older saved files.
Older application branches may refuse the newer schema, so continue testing
with this branch after upgrading. With all app instances closed, you can also
copy the entire application-data directory below for an extra private backup.

### macOS / Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m life_dashboard
```

On Linux, Qt may also need the distribution's XCB libraries, including
`libxcb-cursor0` on Debian/Ubuntu.

With the environment activated, `life-dashboard` opens the same app. The
standalone Calendar launcher is also available as
`python -m life_dashboard.calendar_app` or `life-calendar`; it uses the same
Calendar data file.

## Use the app

### Dashboard

- The local date and live 12-hour AM/PM clock stay at the top. A **Quote of the
  day** card follows, above the other widgets. It chooses randomly from saved
  quotes and keeps that choice for the local day, including after restarting.
  The card wraps the full quote and attribution, grows to eight lines, and scrolls
  for longer passages. **Open Quotes** opens the collection. With no quotes, the card explains how to add one.
- **Study Time** combines focused time, logged breaks, credited time, earned
  break credit, and break balance. Log a 50.00-minute focus period or a
  10.00-minute break; Undo removes one logged period.
- Focus and logged breaks count toward the 8.00-hour goal. Unused earned credit
  does not. Each focus period earns 10.00 break minutes. Balances are separate
  for each date and may be negative.
- The progress bar has eight fixed one-hour sections. Fill stops at the goal;
  actual totals and percentages can exceed it.
- The week calendar defaults to this Sunday–Saturday week. Arrows switch
  between this week and next week. Events use the available day-box height;
  `+N more…` opens the full list when entries overflow.
- **Widgets** shows/hides Study Time, Week calendar, and To-Do. **Arrange widgets…**
  provides Up/Down ordering. Visibility and order persist, and the menu remains
  available when all widgets are hidden.

- **To-Do** has its own bordered card and shows the first five active tasks in saved priority order.
  **Open To-Do** opens the full list; completed tasks are deleted and disappear
  from this preview. Scheduled tasks remain until completed. Long titles are shortened with full text in the tooltip.

The sidebar starts with navigation; the LIFE DASHBOARD logo has been removed.

### Calendar

- A new installation starts empty; later launches reopen saved entries.
- Week opens by default, with Month available. Use Previous/Today/Next and the
  All/School/Life filter.
- Click a date to create an entry with that date preselected. Click an event
  label to edit it. Month markers and **View date…** open a day's entry list.
- Optional times use 12-hour display. Untimed events show only their title.
- Week labels and day lists have completion checkboxes. Completing an entry
  removes it from the active calendar; recurring completion affects one date.
- Drag an entry to move it. Recurring edits support occurrence/series choices;
  multi-day moves retain the full duration.
- Event colors, date rules, and day-group ordering are specified in
  [requirements](docs/requirements.md#calendar).

### Habits

- The monthly grid shows every date and up to 20 habit rows without scrolling,
  including 31-day months at the minimum 1180 × 760 window size. Navigate months
  to review history; the display follows the new month at local rollover.
- For done/not-done habits, choose **Completed** or **Failed** in an editable
  cell. Failed and missed days share a red outlined box and red X, including a
  Failed selection for today. Numeric cells accept an amount and show completion
  status.
- Tracking starts on creation. Earlier cells are blank and disabled. Only today
  and yesterday can be edited. Incomplete cells stay pending during that window;
  explicit Failed selections show immediately. Unfilled dates become failed
  when locked (the day before yesterday or earlier). Future cells stay unavailable.
- Click a Study Time cell to open the combined focus/break logger for that date.
  Its credited total comes from the same saved logs as Dashboard.
- Add/Edit Habit controls name, type, numeric target/unit, and group. **Effective
  from** applies target/type/unit changes from that date forward, preserving
  earlier outcomes. Past amount edits use the target applicable to that day.
  Name/group edits alone preserve planned targets.
- Long-term names are white; short-term names are blue. Drag names within a
  group to reorder; edit classification to change groups. Ordering persists.
- Click a habit name for Edit/Delete. Deletion requires confirmation and removes
  its history. Study Time remains required with the fixed eight-hour goal.
  The 20-habit limit includes Study Time, Scripture Study, and the three linked macro goals.
  Scripture Study starts as a check-in for its 10-minute daily goal.

### Macro Tracker

- Log food for today or yesterday. Search saved foods, choose a serving amount,
  and add it to the day. Amounts scale calories, protein, and added sugar from
  each food's saved serving.
- **Add one-off…** logs a food for the selected day without adding it to saved
  foods or search results. Enter its name, macros for one serving, and serving
  amount. It stays in your saved daily log, counts toward totals and habits,
  and supports the same amount editing/deletion as other entries.
- Food names use the widest column; nutrient columns size to their contents.
- At local midnight, the page automatically switches to the new day and its
  food list/totals. An unlogged new day is empty; previous logs remain saved and
  yesterday stays editable.
- Edits or deletion confirmations opened before midnight still target the
  original entry's date when the page rolls over.
- Edit or delete recent food entries. Older dates and future dates are locked.
- **Manage foods…** lets you add, edit, and delete saved foods. The initial food
  database comes from the workbook's Macro Database sheet.
- Starting goals are 1,900–2,100 calories, at least 152 g protein, and at most
  20 g added sugar. Goal changes take effect from today forward.
- Macro totals update the existing Calorie Goal, Protein Goal, and Sugar Goal
  habits without creating duplicates. A logged zero-nutrient food is still a
  logged day; a day with no food entries becomes unfulfilled when locked.

### Statistics

- Summary has a short footer, with explanations in hover details. Its rows adapt
  to the available height so up to 20 habits fit without a vertical scrollbar at
  the supported 1180×760 window size. At 20 habits, rows fill the entire table
  height. Very long text remains available in tooltips.
- A habit's first plot point is anchored to its creation date when it was created
  partway through a week/month. Earlier parts of that period do not count.
- Deleting a habit deletes its cached Statistics rows with its history in one
  transaction; the habit also disappears from plot choices and combined totals.

- **Summary** keeps the existing Weekly, Monthly, and Yearly table. **Plots**
  displays completion trends for the current local calendar year.
- In Plots, choose a habit or **All habits combined**, then **Weekly completion**
  or **Monthly completion**. The horizontal axis covers January–December; points
  appear only for tracked periods through today. Current weeks/months are partial.
- Completion is plotted from 0.00% to 100.00%. Hover over a point for its dates,
  completed/tracked habit-days, and percentage. Before-creation/future dates are
  excluded; no tracked days is blank, while tracked but unfulfilled days are 0.00%.
- Combined completion is total completed habit-days divided by total tracked
  habit-days, not an unweighted average of habits' percentages. Plots share the
  table's recorded-goal and historical-outcome rules and update after corrections.
- On January 1 (or the next launch), plots and derived summaries start the new
  year. Original habit logs remain saved. Qt Charts is included with PySide6;
  no additional plotting package or new database schema is required.

- Choose Weekly, Monthly, or Yearly. Weekly and Monthly let you
  choose a date to review another period in the current calendar year.
- Each habit shows completed/tracked days, completion percentage, and its
  numeric average for the selected period, labeled Weekly average, Monthly
  average or Yearly average. Study Time uses credited hours.
  Values display two decimals.
- Averages use only nonzero logged numeric values within the selected period.
  Zero/missing values are excluded from averages; no eligible values displays —.
  Different historical units are averaged separately.
- Existing Statistics summaries are recalculated from saved logs after the
  update. Zero-valued records remain saved; no personal history is removed.
- Completion percentages still count every tracked day from creation through
  today, including dates with zero/missing values and pending editable days.
  Late corrections update percentages; future dates are excluded.
- Highest completion cells are green; lowest are red. Every tied habit is
  highlighted. A split green/red cell means it is both highest and lowest.
  Habits with no tracked days receive no ranking highlight.
- Weeks run Sunday–Saturday; the week crossing January 1 starts at January 1.
  Yearly summarizes January 1 through today.
- Summaries save to `statistics.sqlite3` and refresh after habit/food corrections
  or reopening. On January 1 (or the next launch), only derived Statistics
  summaries reset. Original habit history and all other tab data remain intact.

### Scripture Study

- **Book of Mormon Verse** opens the next verse in a study window with a real
  ten-minute countdown and one notes box. The first session starts at 1 Nephi
  1:1. The complete PDF-derived catalog (6,604 verses, 239 chapters, 15 books)
  ships with the app and works offline; no PDF extraction tools are needed to run.
- At ten minutes, the app saves one reflection, completes the existing Scripture
  Study habit, advances one verse, and closes the window. The habit receives the
  local date the window opened, including sessions that finish after midnight.
- Closing early discards the unfinished text. Starting again opens the same
  verse with blank notes and a fresh ten-minute timer. Sleep, suspension, or a
  prolonged interruption also ends the incomplete session; keep the app running
  and the computer awake during study. Only one session can run across instances.
- Save errors keep the window/text available with a Retry button. Notes, habit
  completion, and reading progress commit together. A failed save cannot advance.
- Choose a book/chapter/verse, then press **Display verse** to reveal the text
  and saved reflections. Opening the tab or changing the selection keeps that
  content hidden until Display is pressed. Browsing does not change progress.
  The timed study window continues to show its verse immediately. After Moroni 10:34, reading
  restarts at 1 Nephi 1:1 with earlier reflections preserved.
- General Conference Talk displays **Coming Soon**. Focus/break logging remains
  manual; the new countdown belongs only to Scripture Study.
- The existing Scripture Study habit is linked by identity, preserving renames.
  It must use Done / not done. If deleted, add a Done / not done habit named
  Scripture Study in Habits; the tab will link it without creating duplicates.
- Reading progress and completed notes use `scripture_study.sqlite3` in the same
  application-data directory as other tabs. They are retained across years.

### Wishlists

Use the separate **Gift ideas** and **Budget** views to keep only the controls
for the current activity on screen. Category tabs stay within Gift ideas, and
budgets keep their saved values as you switch views. Profile notes is removed
from every profile; existing saved text is retained in the database and full
backups but has no editor in the interface.

- **Add person** creates a named profile for a gift recipient. Choose a person
  from the dropdown to switch between their lists.
- Drag category tabs or use **‹ / ›** to reorder them. The selected category
  stays selected, and each person's order is saved independently.
- Each person starts with a **General** category. Add category tabs to organize
  their gifts, rename categories, and delete empty categories. Keep the default
  category; it can be renamed. Move gifts between categories using **Edit gift**.
- **Add gift** saves an item with a name, category, and optional price. Edit or
  delete individual gifts; deleting a gift also removes it from the budget.
- Enter a budget amount and press **Save budget** or finish editing. Check the
  **Budget** box beside gifts in any category to add them to the separate purchase
  table. Totals and remaining budget update immediately as gifts change. Each
  person's budget, selections, categories, and gifts persist independently.
- Prices use exact cents and display two decimals. A blank price means **Not
  priced**, distinct from 0.00. Unpriced selections are counted and excluded from
  the priced total; remaining budget is based on known prices. Negative remaining
  funds indicate an over-budget plan. **Remove from budget** keeps the gift.
- **Purchased** asks for confirmation, deletes only the selected gifts from that
  person's gift tables/database, clears selections, and resets their budget amount
  to blank. Other gifts, categories, people, and tabs remain unchanged.
- Existing freeform lists upgrade once: every nonblank line becomes an unpriced
  gift in General, including repeated lines. The exact original text is retained
  in the database for compatibility and full backups. It is no longer displayed
  or editable through a Profile notes tab. Gift items remain available under
  Gift ideas. The selected person reopens on restart.
- **Delete person…** asks for confirmation and deletes only that profile and its
  gift list. Other people and all other tabs keep their saved data. An empty
  collection shows Add person guidance and disabled gift/budget controls.
- Blank and duplicate names are rejected. Failed or conflicting saves retain
  your text and show Retry/Reload controls. Switching, closing, or restoring is
  blocked while unsaved text needs attention. Reloading asks before discarding
  an unsaved draft; copy any text you want to keep first.
- Profiles, categories, gifts, budgets, notes, and selection use `wishlists.sqlite3` in the
  same per-user application-data directory as the other databases. Full backup
  and restore includes them.

### To-Do

- Enter a task and press Enter or **Add task**. New tasks start at the bottom.
- Priority runs from top to bottom. Drag tasks or use **↑ Higher / ↓ Lower**;
  saved ordering also determines the Dashboard's first five tasks, in its
  bordered widget titled **To-Do**.
- Select a task to edit its title or delete it with confirmation. Checking a task
  completes it by deleting it immediately. There is no completed-task history or
  Show completed control. Explicitly deleting a linked task also deletes its event.
- **Schedule in Calendar…** chooses the planned work day and creates one brown,
  untimed, single-date Scheduled to-do event. The task stays in To-Do and on the
  Dashboard, linked to that event. Scheduling again updates the same event's date.
- Complete the task from either To-Do or Calendar to atomically delete both the
  task and its linked event. This also works from the Dashboard calendar and the
  standalone Calendar launcher. A failed write leaves both records intact.
- Titles stay synchronized when edited in either location. Move the event in
  Calendar as usual. A linked task must keep the Scheduled to-do event type.
  Deleting only the Calendar entry unlinks it and keeps the task unscheduled.
- Entries transferred by older builds remain unchanged Calendar events. Since
  the older transfer removed their source tasks, they are not reconstructed or
  automatically linked to unrelated tasks.
- `todos.sqlite3`, schema 2, saves active tasks, priority, revisions, and Calendar
  links. The schema-1 upgrade backs up the original file, verifies active records,
  and removes old completed-task history. Its original backup is retained.

### Grades

- **Add class** asks for its name and the percentages needed for A and A−.
  A must be higher than A−. Names are unique within a semester. **Edit class**
  corrects its name/thresholds without deleting weekly values.
- The table shows Class, Current grade, Change since last week, and Maximum
  possible grade. Select **Enter grades** or double-click a grade to enter the
  current week's percentages manually. Both inputs may be blank; 0.00% is a value.
- Every local Sunday starts a new blank pair of inputs for each class. Classes
  stay in place. Prior weeks remain saved; reopening after a missed Sunday also
  opens the correct blank week. A form crossing into a new week cannot overwrite
  the prior week. Year changes alone do not remove classes or weekly history.
- Change compares the current grade with the immediately preceding week, in
  percentage points: positive green, negative red, unchanged white. Missing
  either value shows —; a skipped week does not reuse an older week's grade.
- Both Current grade and Maximum possible grade show their percentage and
  **A**, **A−**, or **Below A−**, using that class's saved cutoffs, including
  equality at the cutoff. The entry form previews both letters. Percentages
  may exceed 100 for extra credit and display two decimals, stored as exact
  hundredths. Negative values are rejected; blank remains distinct from zero.
  Class A/A− cutoffs retain their existing 0–100% range.
- Classes remain until **New Semester**. After confirmation, it opens an empty
  class list. Previous semesters and weekly entries remain in storage/backups;
  there is no past-semester editing screen in this prototype.
- Grades uses `grades.sqlite3`, independent schema 2, in the same application-data
  directory as the other tabs. The upgrade retains a verified original copy at
  `grades.before-v1-to-v2-*.sqlite3` before removing the old 100% limit. All
  semesters, classes, weekly values, blank/zero entries, IDs, and revisions stay
  intact. Full backup/restore supports both Grades schemas; older archives
  upgrade in staging without changing their source archive.

### Quotes

- **Add quote**, **Edit quote**, and confirmed **Delete quote…** manage your
  saved collection. Attribution is optional. Select a row to read the complete
  quote below the list; editing opens a multiline text form.
- Dashboard's quote card is always above the configurable Study/Calendar/To-Do
  widgets. The random daily selection is saved in `quotes.sqlite3`, schema 1,
  so navigating or restarting does not choose again that day. Choices may repeat
  on different days. Day changes follow the computer's local date.
- Adding quotes keeps today's existing choice. Editing that quote updates its
  displayed text. Deleting today's quote chooses another saved quote, or shows
  the empty state if none remain. Saved quotes and selection are backed up.

### Book Reviews and Movie Reviews

These are separate sidebar tabs and independent saved collections, empty initially.

- **Add review** records a title and a score from 0.00 to 5.00 in steps of 0.50.
  Book Reviews also requires an author. Movie Reviews has no author input/column.
- Choose **Title A–Z**, **Score high to low**, or **Score low to high**. Sorting
  uses the numeric score, and each tab remembers its own choice after restart.
  Equal scores use title/author/ID as consistent tie-breakers; titles ignore case.
  Both tabs use a fully bordered sort dropdown with an inset arrow.
- Select a review to edit it or delete it with confirmation. Double-click a row
  to edit. Forms retain input if saving fails; stale edits do not overwrite data.
- Repeated titles are allowed so separate readings/viewings can be logged.
- Books use `book_reviews.sqlite3`; movies use `movie_reviews.sqlite3`. Both are
  schema 1 and included in the full backup/restore flow.

### Pokemon

Use this tab as a nickname notebook for your **Pokemon Unbound** playthrough.

- Choose one of the 18 standard **Pokemon types**. Every type starts with an
  empty theme and no personal nickname records.
- **Edit theme** opens a text box for that type's overarching naming theme.
  Save commits it immediately; Cancel leaves the saved theme unchanged.
- **Add nickname** records the Pokemon/species, its used nickname, and its
  theme type. For a dual-type Pokemon, choose the one theme type you use for it.
  Names are free text; there is no online Pokedex dependency.
- Select a record to edit or delete it with confirmation; double-click also
  edits. Editing its type moves that record, leaving both type themes intact.
  The table shows **Used nickname** first and **Pokemon / species** second.
  Records still sort by Pokemon/species and then nickname, ignoring case. Repeated
  names are allowed and keep separate records.
- Themes and nickname records survive restarting in `pokemon.sqlite3`, schema 1,
  and are included in full backup/restore. Failed saves keep the form input;
  conflicting edits never overwrite newer saved records.

### Animals

Animals recreates the uploaded **P.R.P. pet-ranking program** as a Qt Widgets
tab. The eight files in `resources/prp source code/` remain unchanged reference
source. The new tab runs without pandas or any other new dependency.

- Start empty. Open **Manage categories…**, add a group (for example Reptiles),
  then add a type inside it (for example Geckos).
- **Add animal** opens Identity, Care & costs, and three rating pages. Keep the
  common/scientific names, origin, lifespan, size, diet, active period, habitat,
  social requirements, purchase/setup/monthly costs, daily time, pros, and cons.
  Description fields are free text so ranges and units remain intact.
- Rate all 20 original traits from 1.00 through 5.00, including Corey and
  Kathryn. Hover labels for the original five-point scales or open **Scoring
  guide**. The original weighting is preserved: priority 50%, secondary 35%,
  other traits 15%, equally divided within each section.
- Switch between **Top 64 overall**, **Group rankings**, and **Type rankings**.
  Scores rank highest first. Display values use two decimals; rankings retain
  the original four-decimal overall precision. Score tooltips show that value.
  Ties use animal name, group, type, and stable ID for consistent ordering.
- Select an animal for **Profile**, **Edit**, **Move…**, or confirmed deletion.
  Double-click opens its full profile. Edits recalculate the ranking. Common
  names are unique within a type, ignoring case; different types may reuse names.
- Manage categories can rename groups/types, move a whole type to another
  group, or merge all its animals into another type and remove the source type.
  Duplicate names block moves/merges without changing either side. Deleting a
  group/type confirms that its contents will be deleted; unrelated data stays.
- **Import PRP folder…** reads the old `animals` folder containing group folders
  and type CSVs. It preserves empty categories, skips generated summaries,
  validates all profiles/ratings, and recalculates scores. The import is one
  transaction; invalid records or duplicate animal names cancel it completely.
  Original CSVs are never modified. No personal PRP CSVs were included in the
  uploaded reference files, so no animal data is seeded automatically.
- **Export CSV…** saves the displayed ranking, including complete profiles,
  original rating precision, four-decimal overall scores, and source group/type.
  Viewing rankings does not write report files automatically.
- Successful changes save immediately to `animals.sqlite3`, schema 1, in the
  existing application-data directory. Full backups now include Animals.

### Sidebar and saved preferences

Dashboard stays visible and first. Drag visible tabs below it to reorder.
**Manage tabs** shows/hides tabs and opens **Manage groups…**. Hiding a tab keeps
its data, and Dashboard links can still open it without changing its visibility.

In Manage groups, add a named group and select it. Its checked tabs are members
you can remove; unchecked tabs are unassigned and available to add. Tabs in
other groups do not appear. To move a tab, uncheck it in its current group first,
then select the destination group and check the now-available tab.
Rename groups, drag them or use ↑/↓ to reorder, or delete a group with
confirmation; its tabs remain outside the
remaining groups and all saved data remains. Unassigned tabs, including newly
added tabs, appear as standalone rows after the groups, without a heading or
indentation. Previously hidden tabs stay hidden. Dashboard cannot be assigned
to a group.

Click a sidebar group header to expand/collapse it, or drag the header above or
below another group to move the whole group. Its tabs stay attached, including
hidden tabs and collapsed contents. Drag individual tabs to reorder within their
current group, or reorder standalone tabs among themselves. Changing membership
uses the remove-then-add steps in Manage groups. Names, membership, group order, and
collapsed state persist in `settings.sqlite3`, alongside hidden tabs, flat order,
review sorting, and Dashboard layout. Opening a grouped tab from Dashboard
expands its group when needed. The sidebar scrolls if expanded groups exceed the
window height; Manage tabs and Backup/restore stay accessible.

## Local data

| OS | Application-data directory |
|---|---|
| Windows | `%LOCALAPPDATA%\LifeDashboard` |
| macOS | `~/Library/Application Support/LifeDashboard` |
| Linux | `$XDG_DATA_HOME/LifeDashboard` when absolute; otherwise `~/.local/share/LifeDashboard` |

| File | Owner | Schema version |
|---|---|---|
| `calendar.sqlite3` | Calendar entries and recurring exceptions | 7 |
| `habits.sqlite3` | Habit definitions, logs, groups/order, and effective targets | 3 |
| `macro_tracker.sqlite3` | Saved foods, daily entries, goals, and existing habit links | 1 |
| `statistics.sqlite3` | Derived habit summaries for the current calendar year | 1 |
| `scripture_study.sqlite3` | Verified verses, completed reflections, and reading progress | 1 |
| `wishlists.sqlite3` | People, categories, gifts/prices, individual purchase budgets, notes, and selection | 2 |
| `todos.sqlite3` | Active tasks, priority, revisions, and Calendar event links | 2 |
| `grades.sqlite3` | Semesters, permanent class definitions, weekly grades including extra credit, and A/A− thresholds | 2 |
| `quotes.sqlite3` | Quotes, optional attribution, and stable daily selection | 1 |
| `book_reviews.sqlite3` | Book titles, authors, half-point scores, and revisions | 1 |
| `movie_reviews.sqlite3` | Movie titles, half-point scores, and revisions | 1 |
| `pokemon.sqlite3` | Per-type nickname themes, Pokemon/species, used nicknames, and revisions | 1 |
| `animals.sqlite3` | Animal groups/types, complete profiles, 20 ratings, weighted ranking scores, and revisions | 1 |
| `settings.sqlite3` | Tab visibility/order/groups, review sorts, and Dashboard layout | 1 |

Calendar, Habits, Macro Tracker, Statistics, Scripture Study, Wishlists, To-Do, Grades, Quotes, Book Reviews, Movie Reviews, Pokemon, and Animals each have a **Database path** button that
displays only its file path. Dashboard reads the databases and has no separate database.
Print all locations without opening or creating files:

```powershell
& "$env:USERPROFILE\ld-venv\Scripts\python.exe" -m life_dashboard --print-db-path
```

Paths are independent of the source folder, virtual environment, and application version.
Compatible existing data is retained through updates. Automatic upgrades back up
older databases before migration, verify migrated data, and preserve history.
See [storage and recovery requirements](docs/requirements.md#local-storage-and-recovery)
for schemas and compatibility details.

## Full backup and restore

Use **Backup/restore** in the sidebar:

1. **Create full backup…** saves one `.ldbackup` file covering Calendar, Habits, Macro Tracker, Statistics, Scripture Study, Wishlists, To-Do, Grades, Quotes, Book Reviews, Movie Reviews, Pokemon, Animals, and settings/preferences. The completed archive is verified before it replaces
   an existing selected backup file.
2. **Restore full backup…** validates the selected archive and asks for
   confirmation. Close other LifeDashboard instances first. The app creates a
   verified full safety backup of current data before replacing files.
3. After a successful restore, the app reloads data and layout. Interrupted
   installation is recorded for recovery before normal database access on the
   next launch. If another instance blocks replacement, close it and reopen.

Pre-restore safety backups are retained beside the databases as
`LifeDashboard-before-restore-<timestamp>-<id>.ldbackup`. Keep databases, backups,
and recovery manifests private and out of Git.

## Verification

The repository uses unittest checks with disposable databases:

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q src/life_dashboard tests
git diff --check
```

On Windows/a graphical desktop, omit the `QT_QPA_PLATFORM=offscreen` prefix and
use the installed environment's Python. For a manual check, try saved-food
search, adding a food, logging/correcting today and yesterday, confirming older
and future dates are locked, adjusting a goal, and checking that the three existing
Habits rows update. Also review backup/restore and restart persistence.

To review the Statistics changes, select Failed for a habit today, confirm its
red box/X, and correct it to Completed. Log study time or food, open Statistics,
and switch all three periods; select an earlier week/month this year. Confirm the
food-name column is widest in Macro Tracker, then restart to check saved data.
The automated checks simulate the annual reset using disposable databases.

Full backups include fourteen databases (archive format 10). Older three-, four-,
five-, six-, seven-, eight-, ten-, twelve-, and thirteen-database backups remain supported; missing owners are initialized in staging.
Restoring an older backup replaces all current tab data, including Scripture
notes, wishlists, grades, quotes, reviews, Pokemon records, or Animals profiles absent from that backup, after making a full
safety backup of current data.

For Scripture Study testing, start a verse and close early after typing; reopen
and confirm the same verse, blank text, and 10:00 countdown. Complete a full
session, check the Habits checkmark and saved reflection, then restart the app
and confirm the next verse. Browse a different verse and press Display verse
to see its text/history without changing progress.

The source PDF is [resources/Book of Mormon.pdf](resources/Book%20of%20Mormon.pdf).
Catalog provenance and developer rebuild steps are in [resources/README.md](resources/README.md).
Timer/interrupt/midnight and save-failure tests use injected clocks and temporary
databases; the production timer always requires the full 600 seconds.

See [requirements](docs/requirements.md), [decisions](docs/decisions.md), and
[roadmap](docs/roadmap.md) for the current behavior, implementation choices, and
maintenance scope.

To review the latest refinements, leave yesterday's habit blank and confirm it
is pending, then inspect a locked blank day for its red X. Check the Statistics
high/low highlights in every period, compare averages using values such as
10.00, 0.00, and 20.00 (mean 15.00), and verify Scripture browsing stays hidden
until Display verse is pressed. Midnight rollover and saved-history preservation
are also covered by the automated checks.

To try Wishlists, add two people and create gifts in General and another category.
Use prices such as 0.10 and 0.20, plus a blank price. Set a budget and check gifts
across categories; confirm the priced subtotal, unknown-price count, and remaining
funds. Edit a selected gift's price, remove a selection, switch people, and restart.
Each plan should remain separate. Cancel Purchased first, then confirm and verify
only that person's selected gifts disappear and their budget resets. Test full
backup/restore with categories, prices, and both people's plans.

The Wishlists schema-1 upgrade creates a `wishlists.before-v1-to-v2-*.sqlite3`
backup, verifies the original profile records and converted gifts, and retains
profile notes exactly. Full backups from either Wishlists schema remain supported;
older schema-1 backups upgrade in isolated staging before restoration. Keep using
this build after upgrading; older builds may refuse the newer schema.

Statistics now offers only Weekly, Monthly, and Yearly; the redundant Up to date
view is removed. Earlier Statistics caches remain compatible and are refreshed
without changing saved habit history.

To review To-Do, add six tasks, move the last to the top, and check the Dashboard's
first five. Schedule a task for tomorrow; confirm it remains in To-Do and appears
once in brown on Calendar. Schedule it again and verify the event moves rather
than duplicates. Complete one linked task in Calendar and another in To-Do; both
records should disappear in either case. Restart to check saved priorities/links.
There is no completed-task history. Full backup/restore includes fourteen databases
(format 10) and supports both To-Do schema versions. Schema-1 archives upgrade in
staging and retain their source archive; restoring removes old completed history
under the current rules and retains a full safety backup of current data first.

To review these refinements, confirm Dashboard's To-Do card has a border. Open
Statistics → Plots, switch between weekly/monthly and individual/combined habits,
and hover over a point. Correct an editable habit entry and confirm the plot
updates. Wishlists should show only Gift ideas and Budget for every person; saved
gifts, categories, and purchase plans should remain intact after restart.

The To-Do schema upgrade retains `todos.before-v1-to-v2-*.sqlite3` beside the live
database. Active IDs, titles, priorities, revisions, and timestamps are verified
before commit. Backup validation also checks that each Calendar link points to a
single-date Scheduled to-do entry. Keep using this build after upgrading.

To review Grades, add a class with A=93 and A−=90, enter a current grade of 91.25
and a maximum of 92.50, and confirm both show A−. Try 105.25 and 110.50; both should
save with A beside them. Values below 90 show Below A−. Restart and verify the values/class
remain. Sunday opens a blank week; comparison appears once both this week and
last week have values. Cancel New Semester first, then confirm only when ready.
For Quotes, add two quotes, edit one, and restart to confirm today's Dashboard
selection remains stable. Delete the selected daily quote to check replacement.
Full backups now use format 10 with fourteen databases; previous formats 1–9 are accepted
through isolated staging and retain a full safety backup before restoration.

To review the review tabs, add books and movies with scores 0.00, 3.50, and 5.00;
try all three sorts, edit a score, cancel/confirm deletion, and restart. Open
Manage tabs → Manage groups to create Productivity and Goals groups, assign
Calendar/To-Do and Habits/Statistics, and test collapsing, renaming, and deletion.
Drag groups in both the sidebar and Manage groups; restart to check saved order
and unchanged membership/collapse state. Select a different group and confirm
assigned tabs are absent, then remove a tab from its original group and add it
to the destination group. Dragging a tab directly between groups should leave
its membership unchanged and explain the remove-first flow.
Leave some tabs unassigned: they should appear below the groups with no heading.
Delete one group while another remains; its visible tabs should stay available
outside that group. Reorder standalone tabs and restart to confirm their order
and group membership. Open each review sort dropdown and check the complete
border, visible arrow, all three choices, and saved selection after restarting.
In Wishlists, drag or arrow-move categories for two different people and restart.
Full backup/restore now uses format 10 with fourteen files and accepts older formats
1–9; Pokemon/review data and all grouping/category/sort preferences are included.

To review Pokemon, choose Fire and save a theme, add a Pokemon/species and used
nickname, and confirm nickname is the first column and species the second.
Switch to Water and confirm its theme and list remain separate.
Edit a nickname, move it to another type, and try canceling and confirming a
deletion. Restart to verify themes and records remain. Create a full backup,
make a change, and restore it to verify Pokemon data and other tabs together.
Restoring an older backup starts Pokemon empty; the pre-restore safety archive
retains the Pokemon data that was present before restoration.

To review Animals, add two groups and types, enter animals with different
ratings, and compare Type, Group, and Top 64 rankings. Open a profile, change a
score, move an animal/type, and merge types. Try a duplicate name to confirm the
move/merge is refused without losing records. Cancel a deletion before testing
confirmed deletion on disposable data. Restart and check saved rankings, then
try full backup/restore. If you have old PRP CSVs, select their parent `animals`
folder using Import PRP folder and verify the originals remain unchanged.

## Restarting habit tracking

On Habits, choose **Reset habit history…** and confirm to clear entries before today, including study periods. Today’s entries, habit definitions, targets, food logs, and scripture sessions are kept. Statistics count from today.

## Dashboard, To-Do, and Animals refinements

Scroll the Dashboard vertically to see widgets below the fold. In To-Do, select a task and choose **Subtasks…** to add, rename, check off, reopen, or delete checklist items. Completing all subtasks leaves the parent active until you complete it. Completing or deleting the parent also removes its checklist. The Animals ranking selectors have a continuous border around the arrow.
