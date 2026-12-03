"""Semester classes and exact, Sunday-based weekly grade snapshots."""
from dataclasses import dataclass
from contextlib import closing
from datetime import date,timedelta
from decimal import Decimal
import re
import sqlite3
from uuid import uuid4

from .calendar_store import ConflictError,StoreError,database_path
from .sqlite_store import SQLiteStore,backup_database,data_write_lock

MAX_GRADE=2**63-1  # Exact integer hundredths supported by SQLite.


def week_start(day):return day-timedelta(days=(day.weekday()+1)%7)


def parse_percent(text,required=False):
    text=text.strip().removesuffix('%').strip()
    if not text and not required:return None
    if not re.fullmatch(r'(?:[0-9]+(?:\.[0-9]{0,2})?|\.[0-9]{1,2})',text):
        raise ValueError('Enter a non-negative percentage with at most two decimal places.')
    value=Decimal(text)
    if value>Decimal(MAX_GRADE)/100:raise ValueError('This percentage is too large to save.')
    return int(value*100)


def percent(value):return f'{Decimal(value)/100:.2f}%' if value is not None else '—'


@dataclass(frozen=True)
class Course:
    id: str
    semester_id: str
    name: str
    a_threshold: int
    a_minus_threshold: int
    revision: int


class GradesStore(SQLiteStore):
    def __init__(self,path=None,*,today=date.today):
        self.today=today
        super().__init__(path or database_path().with_name('grades.sqlite3'))

    def _migrate(self):
        version=self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables={row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0,1,2) or (version==0 and tables):raise StoreError('Unsupported Grades database; existing data was not reset.')
        if version in (1,2):
            for table,columns in {'grade_semesters':{'id','started_on','active'},
                    'grade_classes':{'id','semester_id','name','a_threshold','a_minus_threshold','revision'},
                    'grade_weeks':{'class_id','week_start','current_grade','maximum_grade','revision'}}.items():
                if not columns<={row[1] for row in self.connection.execute(f'PRAGMA table_info({table})')}:
                    raise StoreError('Incomplete Grades database; existing data was not reset.')
            if self.connection.execute('SELECT count(*) FROM grade_semesters WHERE active=1').fetchone()[0]!=1:
                raise StoreError('Missing active Grades semester; existing data was not reset.')
            if version==1:self._upgrade_extra_credit()
            return
        with self.transaction():
            self.connection.execute('CREATE TABLE grade_semesters(id TEXT PRIMARY KEY,started_on TEXT NOT NULL,active INTEGER NOT NULL CHECK(active IN (0,1)))')
            self.connection.execute('CREATE UNIQUE INDEX one_active_grade_semester ON grade_semesters(active) WHERE active=1')
            self.connection.execute('''CREATE TABLE grade_classes (
                id TEXT PRIMARY KEY,semester_id TEXT NOT NULL REFERENCES grade_semesters(id),name TEXT NOT NULL CHECK(trim(name)!=''),
                a_threshold INTEGER NOT NULL CHECK(a_threshold BETWEEN 1 AND 10000),
                a_minus_threshold INTEGER NOT NULL CHECK(a_minus_threshold>=0 AND a_minus_threshold<a_threshold),
                revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),UNIQUE(semester_id,name COLLATE NOCASE))''')
            self._create_weeks()
            self.connection.execute('INSERT INTO grade_semesters VALUES(?,?,1)',(uuid4().hex,self.today().isoformat()))
            self.connection.execute('PRAGMA user_version=2')

    def _create_weeks(self):
        self.connection.execute('''CREATE TABLE grade_weeks (
            class_id TEXT NOT NULL REFERENCES grade_classes(id),week_start TEXT NOT NULL,
            current_grade INTEGER CHECK(current_grade IS NULL OR (typeof(current_grade)='integer' AND current_grade>=0)),
            maximum_grade INTEGER CHECK(maximum_grade IS NULL OR (typeof(maximum_grade)='integer' AND maximum_grade>=0)),
            revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),PRIMARY KEY(class_id,week_start))''')

    @staticmethod
    def _snapshot(connection):
        return {table:[tuple(row) for row in connection.execute(f'SELECT rowid,* FROM {table} ORDER BY rowid')]
                for table in ('grade_semesters','grade_classes','grade_weeks')}

    def _upgrade_extra_credit(self):
        # Back up before the write transaction (SQLite backup on a connection's
        # own write transaction can hang). The app-wide lock excludes writers.
        with data_write_lock(self.path):
            if self.connection.execute('PRAGMA user_version').fetchone()[0]==2:return
            self.validate()
            backup=backup_database(self.connection,self.path,'before-v1-to-v2')
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                originals=self._snapshot(self.connection)
                with closing(sqlite3.connect(backup)) as saved:
                    if (self._snapshot(saved)!=originals or saved.execute('PRAGMA user_version').fetchone()[0]!=1
                            or saved.execute('PRAGMA integrity_check').fetchone()[0]!='ok'
                            or saved.execute('PRAGMA foreign_key_check').fetchall()):
                        raise StoreError('Grades backup verification failed; existing data was not changed.')
                self.connection.execute('ALTER TABLE grade_weeks RENAME TO grade_weeks_v1')
                self._create_weeks()
                self.connection.execute('''INSERT INTO grade_weeks(rowid,class_id,week_start,current_grade,maximum_grade,revision)
                    SELECT rowid,class_id,week_start,current_grade,maximum_grade,revision FROM grade_weeks_v1 ORDER BY rowid''')
                self.connection.execute('DROP TABLE grade_weeks_v1')
                if self._snapshot(self.connection)!=originals:
                    raise StoreError('Grades migration verification failed; existing data was preserved.')
                self.connection.execute('PRAGMA user_version=2');self.validate()
                if self.connection.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                    raise StoreError('Grades migration integrity check failed; existing data was preserved.')
                self.connection.execute('COMMIT')
            except Exception:
                if self.connection.in_transaction:self.connection.execute('ROLLBACK')
                raise

    def semester_id(self):return self.connection.execute('SELECT id FROM grade_semesters WHERE active=1').fetchone()[0]

    def list_classes(self):
        return [Course(*tuple(row)) for row in self.connection.execute('SELECT id,semester_id,name,a_threshold,a_minus_threshold,revision FROM grade_classes WHERE semester_id=? ORDER BY rowid',(self.semester_id(),))]

    @staticmethod
    def validate_class(name,a_threshold,a_minus):
        if not name.strip():raise ValueError('Enter a class name.')
        if type(a_threshold) is not int or type(a_minus) is not int or not 0<=a_minus<a_threshold<=10000:
            raise ValueError('The A threshold must be above the A− threshold; both must be from 0 through 100%.')

    def save_class(self,name,a_threshold,a_minus,course=None,semester=None):
        name=name.strip();self.validate_class(name,a_threshold,a_minus)
        ident=course.id if course else uuid4().hex;semester=semester or self.semester_id()
        with self.transaction():
            if semester!=self.semester_id() or (course and course.semester_id!=semester):raise ConflictError('The semester changed. Reopen the class form.')
            if any(c.name.casefold()==name.casefold() and c.id!=ident for c in self.list_classes()):raise ValueError('A class with that name already exists this semester.')
            if course:
                if self.connection.execute('UPDATE grade_classes SET name=?,a_threshold=?,a_minus_threshold=?,revision=revision+1 WHERE id=? AND revision=?',
                        (name,a_threshold,a_minus,ident,course.revision)).rowcount!=1:raise ConflictError('This class changed elsewhere. Reload before editing.')
            else:self.connection.execute('INSERT INTO grade_classes(id,semester_id,name,a_threshold,a_minus_threshold) VALUES(?,?,?,?,?)',(ident,semester,name,a_threshold,a_minus))
        return next(c for c in self.list_classes() if c.id==ident)

    def week(self,class_id,day):
        row=self.connection.execute('SELECT * FROM grade_weeks WHERE class_id=? AND week_start=?',(class_id,week_start(day).isoformat())).fetchone()
        return dict(row) if row else {'class_id':class_id,'week_start':week_start(day).isoformat(),'current_grade':None,'maximum_grade':None,'revision':0}

    def save_week(self,course,day,current,maximum,revision):
        for value in (current,maximum):
            if value is not None and (type(value) is not int or not 0<=value<=MAX_GRADE):raise ValueError('Enter a non-negative percentage within the supported storage range.')
        with self.transaction():
            if week_start(day)!=week_start(self.today()):raise ConflictError('A new week has started. Reopen this week’s grade form; no previous week was changed.')
            if course not in self.list_classes():raise ConflictError('The class or semester changed. Reload before saving grades.')
            saved=self.week(course.id,day)
            if saved['revision']!=revision:raise ConflictError('This week’s grades changed elsewhere. Reopen before editing.')
            self.connection.execute('''INSERT INTO grade_weeks(class_id,week_start,current_grade,maximum_grade) VALUES(?,?,?,?)
                ON CONFLICT(class_id,week_start) DO UPDATE SET current_grade=excluded.current_grade,maximum_grade=excluded.maximum_grade,revision=grade_weeks.revision+1''',
                (course.id,week_start(day).isoformat(),current,maximum))

    def change(self,course,day):
        current=self.week(course.id,day)['current_grade'];previous=self.week(course.id,day-timedelta(days=7))['current_grade']
        return current-previous if current is not None and previous is not None else None

    @staticmethod
    def potential(course,maximum):
        if maximum is None:return '—'
        return 'A' if maximum>=course.a_threshold else 'A−' if maximum>=course.a_minus_threshold else 'Below A−'

    def new_semester(self,expected_id):
        with self.transaction():
            if expected_id!=self.semester_id():raise ConflictError('The semester already changed. Reload Grades.')
            self.connection.execute('UPDATE grade_semesters SET active=0 WHERE active=1')
            self.connection.execute('INSERT INTO grade_semesters VALUES(?,?,1)',(uuid4().hex,self.today().isoformat()))

    def validate(self):
        semesters=self.connection.execute('SELECT * FROM grade_semesters').fetchall()
        if sum(row['active']==1 for row in semesters)!=1:raise StoreError('Invalid Grades semester state.')
        for row in semesters:date.fromisoformat(row['started_on'])
        seen=set()
        for row in self.connection.execute('SELECT * FROM grade_classes'):
            self.validate_class(row['name'],row['a_threshold'],row['a_minus_threshold'])
            key=(row['semester_id'],row['name'].casefold())
            if key in seen or row['name']!=row['name'].strip() or not row['id'] or type(row['revision']) is not int or row['revision']<1:raise StoreError('Invalid Grades class.')
            seen.add(key)
        for row in self.connection.execute('SELECT * FROM grade_weeks'):
            day=date.fromisoformat(row['week_start'])
            if day!=week_start(day) or type(row['revision']) is not int or row['revision']<1:raise StoreError('Invalid Grades week.')
            for key in ('current_grade','maximum_grade'):
                value=row[key]
                if value is not None and (type(value) is not int or not 0<=value<=MAX_GRADE):raise StoreError('Invalid grade percentage.')
        if self.connection.execute('PRAGMA foreign_key_check').fetchall():raise StoreError('Invalid Grades references.')
