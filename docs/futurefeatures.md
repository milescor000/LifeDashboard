# Future Features
Requested bug fixes and future features identified during testing, organized by
tab. Use the items below as requirements when implementing each feature.

## General

## Habits

- Keep incomplete habit cells pending while their dates are editable: today and
  yesterday. Automatically show unfilled cells as failed only when their date
  becomes locked, beginning with the day before yesterday. Preserve explicit
  Failed selections and allow corrections during the editable window.

## Macro Tracker

- At local midnight, automatically select the new current day and refresh its
  food-entry list and totals. An unlogged new day starts empty. Preserve all
  saved entries for earlier dates and keep yesterday available for editing.

## Statistics

- In Weekly, Monthly, Yearly, and Up to date views, highlight the highest habit
  completion percentage in green and the lowest in red. Include every tied
  habit; exclude habits without tracked days. If the same value is both highest
  and lowest, indicate both distinctions.
- Calculate numeric averages using only entries within the selected period.
  Label the column for the selected period, such as Weekly average or Monthly
  average. Each average is the mean of the applicable daily numeric values.
- Exclude zero values and missing entries from numeric averages. Continue to
  include those dates and any logged zeros in completion-percentage calculations
  under the existing tracking and goal rules. Show no average when no nonzero
  numeric values exist. Preserve historical units and calculation precision.

## Scripture Study

- Keep the existing book/chapter/verse navigation, but leave the browsing panel's
  verse text and reflection history hidden on first opening and whenever the
  selection changes. Add a Display button that reveals the selected verse and
  its saved entries. Keep the timed study window's verse display unchanged.
