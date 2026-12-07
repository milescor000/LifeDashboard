"""Active to-dos with atomic Calendar links and destructive completion."""
from contextlib import closing,contextmanager
from dataclasses import dataclass
from datetime import date,datetime
from uuid import uuid4

from .calendar_store import CalendarEntry,CalendarStore,ConflictError,StoreError,database_path
from .sqlite_store import SQLiteStore,backup_database


@dataclass(frozen=True)
class Todo:
    id: str
    title: str
    position: int
    # Retained for callers of the old API; live records are always incomplete.
    completed: bool
    revision: int
    calendar_event_id: str | None = None


class TodoStore(SQLiteStore):
    def __init__(self,path=None):super().__init__(path or database_path().with_name('todos.sqlite3'))

    def _migrate(self):
        version=self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables={row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0,1,2,3) or (version==0 and tables):raise StoreError('Unsupported To-Do database; existing data was not reset.')
        if version in (1,2,3):
            required={'id','title','position','completed','revision','created_at','updated_at'}
            if version>=2:required.add('calendar_event_id')
            if not required<={row[1] for row in self.connection.execute('PRAGMA table_info(todos)')}:
                raise StoreError('Incomplete To-Do database; existing data was not reset.')
            if version==1:self._upgrade_links()
            if version < 3:self._upgrade_subtasks()
            elif 'todo_subtasks' not in tables:raise StoreError('Missing subtask table.')
            return
        with self.transaction():
            self.connection.execute('''CREATE TABLE todos (
                id TEXT PRIMARY KEY,title TEXT NOT NULL CHECK(trim(title)!=''),
                position INTEGER NOT NULL CHECK(position>=0),completed INTEGER NOT NULL DEFAULT 0 CHECK(completed IN (0,1)),
                revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')))''')
            self.connection.execute('PRAGMA user_version=1')
        self._upgrade_links(backup=False)
        self._upgrade_subtasks(backup=False)

    def _upgrade_subtasks(self, backup=True):
        if backup:backup_database(self.connection, self.path, 'before-v2-to-v3')
        with self.transaction():
            self.connection.execute("""CREATE TABLE todo_subtasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL REFERENCES todos(id) ON DELETE CASCADE,
                title TEXT NOT NULL CHECK(trim(title)!=''),
                completed INTEGER NOT NULL DEFAULT 0 CHECK(completed IN (0,1)),
                revision INTEGER NOT NULL DEFAULT 1)""")
            self.connection.execute('CREATE INDEX subtasks_by_parent ON todo_subtasks(task_id,id)')
            self.connection.execute('PRAGMA user_version=3')
            self.validate()

    def subtasks(self, task_id):
        return self.connection.execute(
            'SELECT * FROM todo_subtasks WHERE task_id=? ORDER BY id', (task_id,)).fetchall()

    def add_subtask(self, task_id, title):
        with self.transaction():
            if self.get(task_id) is None:raise ConflictError('The parent task was removed.')
            self.connection.execute('INSERT INTO todo_subtasks(task_id,title) VALUES(?,?)',
                                    (task_id, self._title(title)))

    def change_subtask(self, row, *, title=None, completed=None, delete=False):
        with self.transaction():
            key = (row['id'], row['revision'])
            if delete:
                changed = self.connection.execute('DELETE FROM todo_subtasks WHERE id=? AND revision=?', key)
            else:
                changed = self.connection.execute(
                    'UPDATE todo_subtasks SET title=?, completed=?, revision=revision+1 WHERE id=? AND revision=?',
                    (self._title(title) if title is not None else row['title'],
                     int(completed) if completed is not None else row['completed'], *key))
            if changed.rowcount != 1:raise ConflictError('This subtask changed. Reload and try again.')

    def _upgrade_links(self,backup=True):
        columns=[row[1] for row in self.connection.execute('PRAGMA table_info(todos)')]
        originals={row['id']:tuple(row) for row in self.connection.execute('SELECT * FROM todos WHERE completed=0')}
        if backup:backup_database(self.connection,self.path,'before-v1-to-v2')
        with self.transaction():
            self.connection.execute('ALTER TABLE todos ADD COLUMN calendar_event_id TEXT')
            self.connection.execute('CREATE UNIQUE INDEX todo_calendar_link ON todos(calendar_event_id) WHERE calendar_event_id IS NOT NULL')
            self.connection.execute('DELETE FROM todos WHERE completed=1')
            actual={row['id']:tuple(row) for row in self.connection.execute(f"SELECT {','.join(columns)} FROM todos")}
            if actual!=originals:raise StoreError('To-Do migration verification failed; original active tasks preserved.')
            self.connection.execute('PRAGMA user_version=2');self.validate()

    @staticmethod
    def _todo(row):return Todo(row['id'],row['title'],row['position'],False,row['revision'],row['calendar_event_id']) if row else None

    def list_tasks(self,include_completed=False):
        return [self._todo(row) for row in self.connection.execute('SELECT * FROM todos'+('' if include_completed else ' WHERE completed=0')+' ORDER BY position,id')]

    def get(self,ident):return self._todo(self.connection.execute('SELECT * FROM todos WHERE id=?',(ident,)).fetchone())

    @staticmethod
    def _title(title):
        title=title.strip()
        if not title:raise ValueError('Enter a task name.')
        return title

    def add(self,title):
        title=self._title(title);ident=uuid4().hex
        with self.transaction():
            position=self.connection.execute('SELECT coalesce(max(position),-1)+1 FROM todos').fetchone()[0]
            self.connection.execute('INSERT INTO todos(id,title,position) VALUES(?,?,?)',(ident,title,position))
        return self.get(ident)

    def update(self,task,title=None,completed=None):
        if completed:
            self.delete(task);return None
        title=task.title if title is None else self._title(title)
        if task.calendar_event_id:
            with self._calendar() as connection:
                self._check(task)
                changed=connection.execute("UPDATE calendar_db.calendar_events SET title=?,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?",(title,task.calendar_event_id))
                if changed.rowcount!=1:raise ConflictError('Linked Calendar entry is missing. Reload before editing.')
                self._update_title(task,title)
            return self.get(task.id)
        with self.transaction():
            self._check(task);self._update_title(task,title)
        return self.get(task.id)

    def _update_title(self,task,title):
        self.connection.execute("UPDATE todos SET title=?,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?",(title,task.id))

    def _check(self,task):
        if self.get(task.id)!=task:raise ConflictError('This task changed elsewhere. Reload the list before changing it.')

    def delete(self,task):
        if task.calendar_event_id:
            with self._calendar() as connection:
                self._check(task)
                connection.execute('DELETE FROM calendar_db.calendar_events WHERE id=?',(task.calendar_event_id,))
                connection.execute('DELETE FROM todos WHERE id=?',(task.id,))
            return
        with self.transaction():
            if self.connection.execute('DELETE FROM todos WHERE id=? AND revision=?',(task.id,task.revision)).rowcount!=1:
                raise ConflictError('This task changed elsewhere. Reload before deleting it.')

    def reorder(self,snapshot,ordered_ids):
        if len(ordered_ids)!=len(snapshot) or set(ordered_ids)!={task.id for task in snapshot}:raise ValueError('Reorder every active task exactly once.')
        with self.transaction():
            current=self.list_tasks()
            if current!=snapshot:raise ConflictError('The task list changed elsewhere. Reload before reordering it.')
            for position,ident in enumerate(ordered_ids):
                self.connection.execute("UPDATE todos SET position=?,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?",(position,ident))

    def transfer(self,task,day,calendar):
        if type(day) is not date:raise ValueError('Choose a calendar date.')
        entry=CalendarEntry(task.title,day,day,'To-do',id=task.calendar_event_id or task.id)
        CalendarStore.validate(entry)
        with self._calendar(calendar) as connection:
            self._check(task)
            if task.calendar_event_id:
                changed=connection.execute("""UPDATE calendar_db.calendar_events SET start_date=?,end_date=?,revision=revision+1,
                    updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?""",(day.isoformat(),day.isoformat(),entry.id))
                if changed.rowcount!=1:raise ConflictError('Linked Calendar entry is missing. Reload before scheduling.')
            else:
                connection.execute('''INSERT INTO calendar_db.calendar_events
                    (id,title,category,start_date,end_date,time,urgency) VALUES(?,?,'To-do',?,?,'','life')''',
                    (entry.id,entry.title,day.isoformat(),day.isoformat()))
            connection.execute("UPDATE todos SET calendar_event_id=?,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?",(entry.id,task.id))
        return entry.id

    @contextmanager
    def _calendar(self,calendar=None):
        if calendar is None:
            path=self.path.with_name('calendar.sqlite3')
            if not path.is_file():raise StoreError('The linked Calendar database is missing. No task was removed.')
            with closing(CalendarStore(path)) as opened:
                with self._calendar(opened) as connection:yield connection
            return
        if calendar.path.parent.resolve()!=self.path.parent.resolve():raise ValueError('Calendar and To-Do must use the same application-data directory.')
        # Both owners must use rollback journals for SQLite's cross-file atomic commit.
        for owner in (self,calendar):
            if owner.connection.execute('PRAGMA journal_mode').fetchone()[0] not in ('delete','truncate','persist'):
                raise StoreError('Close other app instances and reopen before changing linked tasks. No changes were saved.')
        self.connection.execute('ATTACH DATABASE ? AS calendar_db',(str(calendar.path),))
        try:
            with self.transaction():yield self.connection
        finally:self.connection.execute('DETACH DATABASE calendar_db')

    def calendar_change(self,entry,calendar,action):
        """Return False for unlinked events; otherwise change both owners together."""
        row=self.connection.execute('SELECT * FROM todos WHERE calendar_event_id=?',(entry.id,)).fetchone()
        if row is None:return False
        with self._calendar(calendar) as connection:
            if action=='save':
                if entry.kind!='To-do':raise ValueError('A linked task must remain a single-date Scheduled to-do. Delete its Calendar entry to unlink it first.')
                changed=connection.execute("""UPDATE calendar_db.calendar_events SET title=?,start_date=?,end_date=?,time=?,urgency=?,
                    revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND revision=?""",
                    (entry.title.strip(),entry.start.isoformat(),entry.end.isoformat(),entry.time,entry.urgency,entry.id,entry.revision))
            else:changed=connection.execute('DELETE FROM calendar_db.calendar_events WHERE id=? AND revision=?',(entry.id,entry.revision))
            if changed.rowcount!=1:raise ConflictError('This Calendar entry changed elsewhere. Reload before changing it.')
            if action=='complete':connection.execute('DELETE FROM todos WHERE calendar_event_id=?',(entry.id,))
            elif action=='delete':connection.execute("UPDATE todos SET calendar_event_id=NULL,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE calendar_event_id=?",(entry.id,))
            else:connection.execute("UPDATE todos SET title=?,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE calendar_event_id=?",(entry.title.strip(),entry.id))
        return True

    def validate(self):
        if self.connection.execute('PRAGMA user_version').fetchone()[0] >= 3:
            for row in self.connection.execute('SELECT * FROM todo_subtasks'):
                if (not isinstance(row['title'],str) or not row['title'].strip() or row['completed'] not in (0,1)
                        or row['revision'] < 1 or self.get(row['task_id']) is None):
                    raise StoreError('Invalid subtask in backup.')
        for row in self.connection.execute('SELECT * FROM todos'):
            if (not isinstance(row['id'],str) or not row['id'] or not isinstance(row['title'],str)
                    or not row['title'].strip() or row['title']!=row['title'].strip()
                    or type(row['position']) is not int or row['position']<0
                    or row['completed']!=0 or type(row['revision']) is not int or row['revision']<1
                    or (row['calendar_event_id'] is not None and (not isinstance(row['calendar_event_id'],str) or not row['calendar_event_id']))):
                raise StoreError('Invalid To-Do record in backup.')
            for field in ('created_at','updated_at'):
                if not isinstance(row[field],str):raise StoreError('Invalid To-Do timestamp in backup.')
                datetime.fromisoformat(row[field].replace('Z','+00:00'))
