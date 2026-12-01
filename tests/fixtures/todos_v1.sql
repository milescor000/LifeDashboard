CREATE TABLE todos (
    id TEXT PRIMARY KEY,title TEXT NOT NULL CHECK(trim(title)!=''),
    position INTEGER NOT NULL CHECK(position>=0),completed INTEGER NOT NULL DEFAULT 0 CHECK(completed IN (0,1)),
    revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));
PRAGMA user_version=1;
