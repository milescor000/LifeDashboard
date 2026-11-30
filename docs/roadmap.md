# Roadmap

Current focus: refine the runnable Dashboard / Calendar / Habits prototype.
The earlier multi-tab in-memory prototype remains separate; Quotes, Projects,
Statistics, and To-dos integration are deferred.

## Completed prototype foundation

- [x] Integrate the persistent Calendar with Dashboard and Habits, retaining
  category colors, Week/Month views, recurrence, date/time rules, completion,
  editing, dragging, and independent single-date red Exams & projects entries.
- [x] Persist manual focus/break accounting and Scripture/custom habit history.
  Keep raw integer study logs, daily balances, atomic increments/corrections,
  historical review, and the fixed eight-hour credited-time rule.
- [x] Add a full monthly habit grid, editable check-ins/numeric totals, goals and
  units, creation-date blanks, recorded history metadata, and confirmed deletion.
- [x] Fit all dates and up to 20 habits without either scrollbar, including
  31-day months at the supported minimum 1180 × 760 window size.
- [x] Remove archiving; restore every saved archived definition and its history,
  retaining recovery metadata and all records even in a legacy over-limit set.
- [x] Add white long-term and blue short-term groups, saved classification, and
  drag ordering within each group. Enforce 20 total for new additions.
- [x] Keep Dashboard first; allow saved drag ordering of Calendar/Habits below it.
- [x] Show a live local date/12-hour AM/PM clock on Dashboard, combined study and
  break information, and exactly eight fixed progress segments with uncapped
  actual totals/percentage. Display measurements to two decimals only at the UI.
- [x] Display one current/next Dashboard week; fill day boxes using measured
  wrapped event heights and expand only when entries actually overflow.

## Tab-owned local storage

- [x] Keep the stable per-user application-data directory outside the repository.
  Calendar owns `calendar.sqlite3` (v7), Habits owns `habits.sqlite3` (v1), and
  global navigation preferences own `settings.sqlite3` (v1).
- [x] Back up the legacy combined database and migrate through verified staged
  files before switching readers/writers. Retain original backup, IDs, records,
  exceptions, timestamps, revisions, precision, and history metadata.
- [x] Use a durable manifest and fingerprints to resume interrupted installation
  before either owner opens. Refuse ambiguous existing destinations, changed
  files, unsupported/incomplete schemas, and backup/verification failures.
- [x] Verify split preservation, legacy 4/5/6 upgrades, restart behavior,
  interruption recovery, failure safety, and existing Calendar flows using only
  disposable databases. Never commit populated databases or migration manifests.
- [ ] Continue adding future schema updates as independent, versioned owner
  migrations with backups and data-retention checks; never reset user data.

## Next refinement and integration

- [ ] Review compact grid readability and drag/reorder behavior on the laptop,
  including display scaling and large numeric values; refine based on use.
- [ ] Finalize Calendar and Habits behavior before adding additional tabs.
- [ ] Integrate future To-dos, Statistics, Quotes, and Projects incrementally;
  each data-owning tab gets a separate named SQLite file. Dashboard reads from
  the relevant owners and gets storage only if it later owns unique records.
- [ ] Connect scheduled to-dos to their future list without duplicating calendar
  records or changing their existing planned-work-day meaning.
- [ ] Resolve remaining product questions in [requirements.md](requirements.md).

## Packaging and later work

- Keep run, database-location, schema, and migration documentation current.
- Prepare a convenient laptop launcher.
- Add user-facing full backup/restore and CSV export in a later phase with an
  explicit import action. Automatic migration backups remain upgrade protection.
- Keep automatic sync deferred.
