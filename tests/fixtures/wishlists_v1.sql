CREATE TABLE wishlist_profiles (
    id TEXT PRIMARY KEY,name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(trim(name)!=''),
    notes TEXT NOT NULL DEFAULT '',revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));
CREATE TABLE wishlist_state (
    id INTEGER PRIMARY KEY CHECK(id=1),
    selected_profile_id TEXT REFERENCES wishlist_profiles(id) ON DELETE SET NULL);
INSERT INTO wishlist_state VALUES(1,NULL);
PRAGMA user_version=1;
