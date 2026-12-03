CREATE TABLE grade_semesters(id TEXT PRIMARY KEY,started_on TEXT NOT NULL,active INTEGER NOT NULL CHECK(active IN (0,1)));
CREATE UNIQUE INDEX one_active_grade_semester ON grade_semesters(active) WHERE active=1;
CREATE TABLE grade_classes (
    id TEXT PRIMARY KEY,semester_id TEXT NOT NULL REFERENCES grade_semesters(id),name TEXT NOT NULL CHECK(trim(name)!=''),
    a_threshold INTEGER NOT NULL CHECK(a_threshold BETWEEN 1 AND 10000),
    a_minus_threshold INTEGER NOT NULL CHECK(a_minus_threshold>=0 AND a_minus_threshold<a_threshold),
    revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),UNIQUE(semester_id,name COLLATE NOCASE));
CREATE TABLE grade_weeks (
    class_id TEXT NOT NULL REFERENCES grade_classes(id),week_start TEXT NOT NULL,
    current_grade INTEGER CHECK(current_grade BETWEEN 0 AND 10000),maximum_grade INTEGER CHECK(maximum_grade BETWEEN 0 AND 10000),
    revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),PRIMARY KEY(class_id,week_start));
PRAGMA user_version=1;
