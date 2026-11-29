# Project Decisions

A concise record of confirmed implementation choices for LifeDashboard.

| Area | Decision |
|---|---|
| App type | Standalone desktop application |
| GUI framework | PySide6 with Qt Widgets |
| Visual theme | Black background, white text, green accents, retro-computer / ASCII-inspired styling |
| Calendar ownership | Dashboard is the primary calendar; start empty rather than migrate Goodnotes entries |
| Calendar default | Week view; toggle to Month view; calendar week start day TBD |
| Statistics week | Sunday through Saturday |
| Data scope | Local to each laptop; no automatic device sync |
| New installation | Starts with an empty personal database |
| Data portability | Manual full backup/restore and CSV export; importing a backup is an explicit action |
| Repository privacy | Do not commit populated databases, backups, or personal exports |

Update this file if a confirmed implementation choice changes.
