# Future Features

Requested bug fixes and future features identified during testing, organized by
tab. Use the items below as requirements when implementing each feature.

## General

## Habits

## Macro Tracker

## Statistics

## Scripture Study

### Tab layout and scope

- Add a tab titled **Scripture Study** with two options:
  - **Book of Mormon Verse:** implement this option first, with a button to start
    a study session.
  - **General Conference Talk:** display **Coming Soon** without a start button.

### Scripture source

- Use [resources/Book of Mormon.pdf](../resources/Book%20of%20Mormon.pdf) as the
  source for the verse database.
- Separate the scripture text into individual verses, identified by book,
  chapter, and verse number, in reading order.
- Validate extracted text and verse boundaries. Keep page headers, chapter
  summaries, footnotes, and pronunciation-guide text out of the verse text.

### Study sessions

- Initially, select the first verse of the Book of Mormon.
- Clicking **Book of Mormon Verse** opens a study window showing the selected
  verse's reference and text, a ten-minute countdown, and one text box for
  thoughts, impressions, and lessons learned.
- Allow one saved text entry per completed session. The contents of the text box
  form that session's entry.
- Record the computer's local date when the study window opens as the session's
  habit-credit date.
- When the full ten-minute timer finishes, automatically save the entry, mark
  the existing Scripture Study habit completed for the session's habit-credit
  date, and close the study window after saving successfully.
- If the session crosses midnight, credit the date on which the window opened,
  rather than the date on which the timer finishes.

### Interrupted sessions

- If a session ends before its timer completes, do not advance to the next verse
  or mark the habit completed for that unfinished session.
- Starting again must open the same verse, reset the timer to ten minutes, and
  show a blank text box. Do not restore unfinished text from the earlier session.

### Reading progress and saved history

- Advance to the next verse only after a session completes and its entry is
  saved successfully. The next session opens that next verse.
- After completing the final verse, restart the sequence at the first verse.
- Save reading progress and completed entries locally so they survive app
  restarts.
- Organize saved history by verse: show the verse text together with the
  separate entries from each completed reading of that verse. Preserve earlier
  entries when a verse is studied again on a later pass through the book.
- Provide navigation by book, chapter, and verse so the user can find a verse
  and review all of its saved entries.
