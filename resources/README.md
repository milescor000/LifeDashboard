# Reference resources

## PRP source code

`prp source code/` contains the eight uploaded terminal-program modules used as
the reference for Animals. They remain unchanged and are not imported/executed
by LifeDashboard. The Animals tab implements their group/type/profile workflow,
20 rating scales, 50/35/15 weighting, ranked views, moves, merges, and CSV
compatibility using Qt Widgets and its own per-user `animals.sqlite3` file.
Existing PRP CSV data can be selected through Animals → Import PRP folder.

## Scripture source

`Book of Mormon.pdf` is the user-provided source for the Scripture Study tab.
The file is retained unchanged. The app runs offline using the compressed verse
catalog in `src/life_dashboard/data/book_of_mormon.json.gz`.

- Source SHA-256: `b587c6a3c9623d3ea422879c1a04d8ecb29ca068c8088bdacd243e8e05cc9473`.
- Extracted content: 15 books, 239 chapters, 6,604 verses, in reading order.
- Each verse retains its reference, sequential ordinal, and starting PDF page.
- The extractor reads the two columns within full-width book-heading boundaries,
  separates body text by font/size, removes footnote markers, joins wrapped words,
  and validates consecutive verse numbers, chapter counts, and book totals.
- The catalog excludes chapter summaries, page headers, footnotes, and the
  pronunciation guide. Import validation also checks the first and final verse.

## Rebuild the catalog (developers only)

Use the source edition already in this directory. Install `PyMuPDF==1.26.7` into
an appropriate development environment, then run from the repository root:

```sh
python tools/build_scripture_catalog.py
```

The output is deterministic for the source PDF and parser version. Review any
text changes and run the Scripture catalog/session checks before publishing.
PyMuPDF is unnecessary for ordinary installation or use of LifeDashboard.

Completed reflections and reading progress live in the per-user
`scripture_study.sqlite3` file, never in this directory or in Git. They are not
subject to the Statistics annual-summary reset.
