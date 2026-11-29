# Requirements

This is the working product specification for LifeDashboard. It can change as the project develops.

## Purpose

Create a Python-based laptop dashboard that makes habits, calendar events, and other important personal information easy to view and reference. The initial feature set should be useful on its own and allow more habits and sections to be added later.

## Main page

- Show the current date and a live clock in 12-hour format with AM/PM.
- Show upcoming events.
- Show today's habit check-ins.
- Show an undated to-do list.
- Let the user open sections for more detailed views.

## Calendar

The calendar includes both school and life events. Event colors identify event type and follow the existing Goodnotes key.

### School event colors

| Color | Meaning |
|---|---|
| Blue | Homework |
| Red | Tests and projects |
| Orange | Work planned for that day; it is not necessarily due that day |
| Yellow | Organizational tasks |

- Homework and project entries use their due dates.
- Tests have an open date and a close date. Initially, show each test across the open-to-close date range.
- Orange entries show a day planned for working on something.
- Homework titles should support formats such as `HT - HW 293031`.

### Life event colors

| Color | Meaning |
|---|---|
| Black | One-time event |
| Green | Weekly recurring event |
| Pink | Biweekly recurring event |
| Purple | Monthly recurring event |
| Gray | Multi-day event |
| Brown | To-do item assigned to a calendar day |

- Show upcoming events on the main page.
- Exact color values can be selected during implementation.

## To-do list

- Keep unscheduled items in an undated list on the dashboard.
- Provide an easy way to assign an item to a calendar day.
- Show a scheduled to-do on that day in brown.

## Habits

Habit types should support both done/not-done tracking and quantity tracking.

### Time studied

- Record study hours for each day.
- Daily goal: 8 hours.
- Indicate whether the daily goal was met.
- Calculate a monthly average across all calendar days, counting no-study days as zero.

### Scripture study

- Daily goal: 10 minutes.
- Track as done or not done.

Allow more habits to be added later.

## Data handling

- Keep the populated personal database on the user's laptop.
- Store database schema and safe, non-personal sample data in the repository when useful.
- Do not commit real calendar, habit, or other private personal records.

## Open questions

- For a brown to-do assigned to a date, does the date mean the planned work day, the due date, or either?
- Should the dashboard replace Goodnotes or work alongside it? Is handwriting or calendar sync needed?
- Which calendar views and event details belong in the initial version?
