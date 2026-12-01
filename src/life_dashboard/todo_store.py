"""Prioritized to-dos with atomic, one-way transfer to Calendar."""
from dataclasses import dataclass
from datetime import date,datetime
from uuid import uuid4

from .calendar_store import CalendarEntry,CalendarStore,ConflictError,StoreError,database_path
from .sqlite_store import SQLiteStore


@dataclass(frozen=True)
class Todo:
    id: str
    title: str
    position: int
    completed: bool
    revision: int


class TodoStore(SQLiteStore):
    def __init__(self,path=None):super().__init__(path or database_path().with_name('todos.sqlite3'))

    def _migrate(self):
        version=self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables={row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0,1) or (version==0 and tables):raise StoreError('Unsupported To-Do database; existing data was not reset.')
        if version==1:
            if not {'id','title','position','completed','revision','created_at','updated_at'}<={row[1] for row in self.connection.execute('PRAGMA table_info(todos)')}:
                raise StoreError('Incomplete To-Do database; existing data was not reset.')
            return
        with self.transaction():
            self.connection.execute('''CREATE TABLE todos (
                id TEXT PRIMARY KEY,title TEXT NOT NULL CHECK(trim(title)!=''),
                position INTEGER NOT NULL CHECK(position>=0),completed INTEGER NOT NULL DEFAULT 0 CHECK(completed IN (0,1)),
                revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')))''')
            self.connection.execute('PRAGMA user_version=1')

    @staticmethod
    def _todo(row):return Todo(row['id'],row['title'],row['position'],bool(row['completed']),row['revision']) if row else None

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
        title=task.title if title is None else self._title(title)
        done=task.completed if completed is None else bool(completed)
        with self.transaction():
            changed=self.connection.execute("""UPDATE todos SET title=?,completed=?,revision=revision+1,
                updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND revision=?""",(title,int(done),task.id,task.revision))
            if changed.rowcount!=1:raise ConflictError('This task changed elsewhere. Reload the list before editing it.')
        return self.get(task.id)

    def delete(self,task):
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
        if task.completed:raise ValueError('Restore the completed task before transferring it.')
        if calendar.path.parent.resolve()!=self.path.parent.resolve():raise ValueError('Calendar and To-Do must use the same application-data directory.')
        entry=CalendarEntry(task.title,day,day,'To-do',id=task.id)
        CalendarStore.validate(entry)
        # Both owners must use rollback journals for SQLite's cross-file atomic commit.
        for owner in (self,calendar):
            if owner.connection.execute('PRAGMA journal_mode').fetchone()[0] not in ('delete','truncate','persist'):
                raise StoreError('Close other app instances and reopen before transferring. No task was moved.')
        self.connection.execute('ATTACH DATABASE ? AS calendar_db',(str(calendar.path),))
        try:
            with self.transaction():
                if self.get(task.id)!=task:raise ConflictError('This task changed elsewhere. Reload before transferring it.')
                self.connection.execute('''INSERT INTO calendar_db.calendar_events
                    (id,title,category,start_date,end_date,time,urgency) VALUES(?,?,'To-do',?,?,'','life')''',
                    (entry.id,entry.title,day.isoformat(),day.isoformat()))
                self.connection.execute('DELETE FROM todos WHERE id=? AND revision=?',(task.id,task.revision))
        finally:self.connection.execute('DETACH DATABASE calendar_db')
        return entry.id

    def validate(self):
        for row in self.connection.execute('SELECT * FROM todos'):
            if (not isinstance(row['id'],str) or not row['id'] or not isinstance(row['title'],str)
                    or not row['title'].strip() or row['title']!=row['title'].strip()
                    or type(row['position']) is not int or row['position']<0
                    or row['completed'] not in (0,1) or type(row['revision']) is not int or row['revision']<1):
                raise StoreError('Invalid To-Do record in backup.')
            for field in ('created_at','updated_at'):
                if not isinstance(row[field],str):raise StoreError('Invalid To-Do timestamp in backup.')
                datetime.fromisoformat(row[field].replace('Z','+00:00'))
