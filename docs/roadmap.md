# Roadmap

This roadmap tracks the `feature/animals` prototype: Dashboard, Calendar,
Habits, Macro Tracker, Statistics, Scripture Study, Wishlists, To-Do, Grades, Quotes, Book Reviews, Movie Reviews, Pokemon, and Animals. It records implemented milestones and the next review.
Detailed behavior is in [requirements](requirements.md); setup and manual
review steps are in [README](../README.md).

## Implemented interface

- [x] Runnable Python/PySide6 Qt Widgets app with black/white/green monospaced
  styling and tab headings matching their sidebar labels.
- [x] Dashboard pinned first; saved visibility and drag ordering for Calendar,
  Habits, Macro Tracker, and Statistics, with a persistent Manage tabs control.
- [x] Live local date and 12-hour AM/PM clock on Dashboard.
- [x] Combined study/break widget and one current/next Sunday–Saturday week.
- [x] Saved widget visibility and Up/Down arrangement, with Widgets accessible
  even when every widget is hidden.
- [x] Eight fixed, closed-border progress sections; uncapped actual totals and
  goal percentage; two-decimal measurement display without rounding saved values.

## Implemented Calendar

- [x] Empty first-use calendar with saved entries on subsequent launches.
- [x] Week/Month views, date navigation, School/Life filters, colored categories,
  optional times, and configurable group/category/time ordering.
- [x] Entry creation/editing/deletion/completion, recurring occurrence/series
  choices, drag moves, and duration-preserving multi-day movement.
- [x] Dashboard event rows use available height and expand only for overflow.
- [x] Database location control displays the Calendar file path.

## Implemented Habits

- [x] Study Time, Scripture Study, three linked macro-goal habits, custom
  check-in/numeric habits, and a visible 20-habit limit.
- [x] Full monthly grid fitting 31 dates and 20 rows without scrolling at
  supported sizes; month navigation and automatic local month rollover.
- [x] Creation-date blanks, today/yesterday editing, locked older dates counted
  as unfulfilled, unavailable future days, and visible completion status.
- [x] Effective-dated targets/types/units that preserve earlier outcomes and
  correctly govern edits to prior amounts.
- [x] Saved white long-term / blue short-term groups and within-group drag order.
- [x] Definition edits preserve history; confirmed deletion removes it.
- [x] Today/yesterday-only editing; locked empty days count as unfulfilled and
  future days remain unavailable until they enter the editable window.
- [x] Binary habit cells explicitly record Completed or Failed; numeric habits
  retain amount entry and target-based completion.
- [x] Shared manual focus/break logging and guarded Undo, daily balances, and
  credited time derived from raw logs.
- [x] Database location control displays the Habits file path.

## Implemented Macro Tracker

- [x] Macro Tracker sidebar tab and matching page heading.
- [x] Searchable food database seeded from the workbook, with add/edit/delete.
- [x] Today/yesterday food logging with serving amounts and nutrient totals;
  older and future dates are locked.
- [x] One-off food logging without adding to the reusable food library; saved
  day entries still update totals/habits and support amount edits and deletion.
- [x] Starting goals of 1,900–2,100 calories, at least 152 g protein, and at
  most 20 g added sugar, adjustable from the tab.
- [x] Existing Calorie Goal, Protein Goal, and Sugar Goal habit rows stay
  linked by ID and update from food logs and effective goal changes.
- [x] Midnight automatically selects a fresh current-day food view without
  deleting earlier logs; yesterday stays editable.
- [x] Database location control displays only the Macro Tracker file path.

## Implemented Statistics and prototype fixes

- [x] Statistics sidebar tab, matching heading, and preserved tab preferences.
- [x] Saved weekly/monthly/yearly habit completion percentages and
  numeric period averages, with date selection for this year's weeks/months.
- [x] Creation dates, recorded target/type/unit history, unfulfilled missing
  entries, nonzero period-specific numeric averages, and linked Study Time accounting.
- [x] Current-year-only summaries and automatic January 1 reset, retaining
  original habit history; separate Statistics database with reclaimed pages.
- [x] Immediate refresh after corrections, restart persistence, and rollover.
- [x] Incomplete today/yesterday cells stay pending until locked; explicit Failed
  selections remain visible. Failed and locked missed days share a red box/X.
- [x] Highest/lowest completion highlights across all periods, all ties, and
  split highlighting when both rankings apply. Average headings match periods.
- [x] Macro Tracker food names receive the widest column.
- [x] Five-database backups, validation of Statistics contents, and support for
  earlier three-/four-file backups and interrupted restores.

## Implemented Scripture Study

- [x] Scripture Study tab and matching heading; preserved saved sidebar settings.
- [x] Offline PDF-derived catalog with 6,604 verses, complete references/order,
  source checksum/page provenance, and a reproducible developer extraction tool.
- [x] Verse/ten-minute timer/notes window; blank restart on interruption and
  no progress advance or habit completion for unfinished sessions.
- [x] Automatic atomic reflection save, start-date habit credit across midnight,
  one-verse advancement, safe Retry, and duplicate-callback protection.
- [x] Single active session across app instances; sleep/prolonged gaps interrupt.
- [x] Book/chapter/verse history navigation with explicit Display verse; browsing
  text/history starts hidden and clears on selection changes; retained entries over multiple
  reading cycles and wraparound at the end of the book.
- [x] General Conference Talk displays Coming Soon.
- [x] Separate persistent Scripture database, full-backup validation, and
  restoration compatibility with previous archives.

## Implemented Wishlists

- [x] Wishlists sidebar tab, matching heading, and compatible saved tab settings.
- [x] Named profiles for people, switching, per-person category tabs and gift tables,
  immediate local saves, and selected-person persistence across restart.
- [x] Default General category; category create/rename/safe empty deletion; gift
  create/edit/move/delete with optional exact prices.
- [x] Separate saved budgets and selected gifts per person, live priced totals,
  unpriced indicators, remaining funds, and reversible selection changes.
- [x] Confirmed, atomic Purchased action deletes only planned gifts and resets
  that person's budget; rollback and revision checks protect failed/stale actions.
- [x] Backed-up, verified schema-1 to schema-2 migration copies gift lines once
  and retains exact original notes, profile records, and selected person.
- [x] Empty-state guidance; blank/duplicate-name validation; confirmed deletion
  removes only that person's profile/list and preserves all others.
- [x] Revisions protect conflicting edits; failed saves retain drafts and prevent
  silent loss on switching, closing, or backup/restore.
- [x] Separate versioned Wishlists database and fourteen-database backup format,
  including safe restoration of older three-/four-/five-/six-/seven-/eight-/ten-/twelve-/thirteen-file archives.
- [x] Statistics uses only Weekly, Monthly, and Yearly; legacy summaries remain
  restorable and current summaries regenerate without changing habit history.

## Implemented To-Do and Wishlists refinement

- [x] To-Do tab, empty starting state, title creation/editing, confirmed deletion,
  destructive completion, and immediate persistence in a separate schema-2 file.
- [x] Drag priority ordering and Higher/Lower controls, retained across restart.
- [x] Bordered Dashboard widget titled To-Do, showing the first five active tasks with empty state, navigation, and
  saved visibility/order compatible with existing layouts.
- [x] Atomic chosen-date scheduling to one brown untimed Calendar entry; retained
  linked task, no duplicate on rescheduling, synchronized completion from either
  side, title edits, and safe unlinking on Calendar deletion.
- [x] Backed-up schema-2 upgrade verifies active tasks and purges old completed
  history; source backup retained, old unlinked Calendar entries preserved.
- [x] Full fourteen-database backup format 10, compatibility with earlier archive
  formats, safe staging, and pre-restore safety backups.
- [x] Wishlists uses only Gift ideas and Budget views with more space; Profile
  notes UI removed, original text retained in storage/backups, all profiles,
  gifts, categories, budgets, and safeguards retained.

## Implemented latest refinements

- [x] Dashboard widget title To-Do and removed sidebar logo.
- [x] Compact Statistics footer/tooltips and fitted rows for all 20 habits.
- [x] Habit deletion removes cached Statistics atomically; plots begin at creation.
- [x] Bidirectional linked task completion, no completed history, protected schema
  upgrade, cross-file backup validation, and old archive compatibility.

## Implemented Statistics plots

- [x] Summary/Plots views, per-habit and combined weekly/monthly completion plots
  across the current year, with hover details and two-decimal percentages.
- [x] Combined percentages weighted by tracked habit-days; creation dates,
  missing/failed days, historical goals, and partial periods match saved summaries.
- [x] Full January–December axes; future/untracked periods blank; local date
  boundaries, leap years, and annual reset preserve original habit history.
- [x] Qt Charts from existing PySide6 installation; no new dependencies, data
  owner, or schema migration. Corrections update plots from existing summaries.

## Implemented Grades and Quotes

- [x] Separate Grades and Quotes tabs, headings, independent versioned databases,
  preserved sidebar preferences, and fourteen-file backup format 10.
- [x] Permanent semester classes, per-class A/A− thresholds, manual weekly grade
  inputs, Sunday blank resets, and signed/colored previous-week comparisons.
- [x] Current and maximum A/A−/Below A− labels without a “possible” suffix,
  live form previews, and extra-credit percentages above 100 with exact hundredths.
- [x] Backed-up, verified Grades schema-2 upgrade preserves active/archived
  history, IDs, revisions, blanks/zeros, and order; older archives upgrade in
  staging while retaining source archives and current-data safety backups.
- [x] Stale/week-boundary protection and confirmed New Semester with archived
  records retained.
- [x] Quote create/edit/delete/full-text reading, optional attribution, and stable
  random daily Dashboard selection that survives restart and midnight rollover.
- [x] Quote card fixed above existing widgets with empty state, full wrapped text, and scrolling for long passages.
- [x] Statistics rows fill the full available height when all 20 slots are used.
- [x] Older three- through eight-file archives initialize missing owners safely;
  complete recovery includes Grades, Quotes, and saved daily selection.

## Implemented Book/Movie Reviews and organization

- [x] Separate Book Reviews and Movie Reviews tabs and schema-1 files; titles,
  required book authors, and exact half-point ratings from zero through five.
- [x] Saved title/high-score/low-score sorting, editing, confirmed deletion,
  stale-change protection, empty states, and failed-save draft retention.
- [x] Consistent, fully bordered sorting dropdowns with inset arrows on both
  review pages.
- [x] Named, editable/deletable, expandable sidebar groups with tab assignment,
  group ordering, persistent collapse state, and standalone unassigned tabs
  without a heading. Deleting a group keeps its tabs outside remaining groups,
  preserving saved records and visibility.
- [x] Drag whole groups in the sidebar and Manage groups, keeping memberships,
  hidden tabs, and collapse states intact; retain ↑/↓ ordering as an alternative.
- [x] Checklists omit tabs belonging to other groups; moving tabs requires
  removing from their current group before adding to the destination. Individual
  tab dragging reorders only within the same group or among standalone tabs.
  Dashboard stays fixed and navigation controls remain accessible when scrolling.
- [x] Per-person Wishlists category drag/arrow reordering, persistent positions,
  preserved selection, and rollback of failed moves without losing budget drafts.
- [x] Fourteen-file backup format 10, older-format compatibility, and validation of
  review records and grouping/sort preferences before restoration.

## Implemented Pokemon

- [x] Separate Pokemon tab for an Unbound playthrough, with all 18 standard
  types, independent multiline themes, and empty personal collections.
- [x] Used nickname records include Pokemon/species and one selected theme type;
  add/edit/move records, confirm deletion, and retain separate repeated names.
- [x] Show nickname first and Pokemon/species second in the table, preserving
  saved records, edit/delete selection, and existing sort order.
- [x] Immediate saves to independent schema-1 `pokemon.sqlite3`, revision guards,
  failed-save draft retention, and saved sidebar compatibility.
- [x] Fourteen-file backup format 10; older formats 1–9 initialize an empty
  Pokemon owner in staging and retain a full safety copy of current data.

## Implemented Animals

- [x] Separate Animals tab with PRP group/type/profile management and no new
  dependencies; preserve the original reference source files.
- [x] Original 20 rating guides, 50/35/15 weighting, precise ranked scores,
  Top 64 global, combined group, individual type views, and full profile cards.
- [x] Add/edit/delete/rename, whole-type and single-animal moves, atomic merge
  with source removal, duplicate protection, revision guards, and saved drafts.
- [x] Non-destructive PRP CSV folder import and complete ranked-view CSV export.
- [x] Independent versioned Animals storage, compatible sidebar settings, and
  fourteen-file backup format 10 with older archive support and safety copies.

## Implemented storage and recovery

- [x] Stable per-user files outside Git: Calendar schema 7, Habits schema 3,
  Macro Tracker schema 1, Statistics schema 1, Scripture Study schema 1, Wishlists schema 2, To-Do schema 2, Grades schema 2, Quotes schema 1, Book Reviews schema 1, Movie Reviews schema 1, Pokemon schema 1, Animals schema 1, and application preferences schema 1.
- [x] Immediate transactional saves, revision conflict checks, and retained
  precision, identifiers, timestamps, and history.
- [x] Backed-up, verified compatibility migrations, including separate-file
  migration and effective target history. Recover older saved definitions
  without silently discarding their logs.
- [x] One validated full-backup/restore flow covering Calendar, Habits, Macro
  Tracker, Statistics, Scripture Study, Wishlists, To-Do, Grades, Quotes, Book Reviews, Movie Reviews, Pokemon, Animals, and settings/preferences, with pre-restore safety backups and startup recovery of
  interrupted installations.
- [x] Automated checks for Calendar behavior, study accounting, habit history,
  layout persistence, migration/rollback, backup validation, interrupted
  recovery, and restart behavior using disposable data.
- [x] Regression checks using the actual pre-Macro Habits schema: preserve
  target timelines and history, support new writes after upgrading, and reopen
  linked food logs without duplicate habits. Startup failures identify the
  owner being opened and show one error dialog.

## Ongoing review of the current app

- Review the existing flows on the laptop: grid readability at display scaling,
  Calendar entry layout, habit/target edits, drag ordering, and hidden controls.
- Recheck save/restart, upgrade, and full backup/restore when changing storage
  or the interface. Preserve existing records throughout.
- Keep these documents aligned with implemented behavior on this branch; revise
  scope only when a new change is agreed and implemented.

## Refinement

- [x] Restart habit tracking with a confirmed history reset and retain today’s entries and existing habits.

## Dashboard, To-Do, and Animals refinements

- [x] Scroll the Dashboard vertically, manage per-task checklists, and close the right edge of the Animals ranking selectors.
