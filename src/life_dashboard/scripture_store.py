"""Scripture-owned verses, completed reflections, and durable reading progress."""
from datetime import date, datetime

from .calendar_store import StoreError, database_path
from .scripture_catalog import catalog, Verse
from .sqlite_store import SQLiteStore


class ScriptureStore(SQLiteStore):
    def __init__(self,path=None):
        super().__init__(path or database_path().with_name('scripture_study.sqlite3'))

    def _migrate(self):
        version=self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables={row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0,1) or (version==0 and tables):
            raise StoreError('Unsupported Scripture Study database. The existing file has not been reset.')
        if version==1:
            required={
                'scripture_verses':{'ordinal','book','chapter','verse','text','source_page'},
                'scripture_progress':{'id','next_ordinal','cycle','revision'},
                'scripture_entries':{'id','verse_ordinal','cycle','started_at','completed_at','credit_date','duration_seconds','notes','habit_id'},
            }
            for table,columns in required.items():
                if not columns <= {row[1] for row in self.connection.execute(f'PRAGMA table_info({table})')}:
                    raise StoreError(f'Incomplete Scripture Study schema ({table}); no data was reset.')
            if self.connection.execute('SELECT count(*) FROM scripture_verses').fetchone()[0]!=len(catalog()):
                raise StoreError('The saved Scripture verse catalog is incomplete; no data was reset.')
            if not self.connection.execute('SELECT 1 FROM scripture_progress WHERE id=1').fetchone():
                raise StoreError('Saved Scripture reading progress is missing; no data was reset.')
            return
        with self.transaction():
            self.connection.execute('''CREATE TABLE scripture_verses (
                ordinal INTEGER PRIMARY KEY,book TEXT NOT NULL,chapter INTEGER NOT NULL CHECK(chapter>0),
                verse INTEGER NOT NULL CHECK(verse>0),text TEXT NOT NULL CHECK(trim(text)!=''),
                source_page INTEGER NOT NULL CHECK(source_page>0),UNIQUE(book,chapter,verse))''')
            self.connection.execute('''CREATE TABLE scripture_progress (
                id INTEGER PRIMARY KEY CHECK(id=1),next_ordinal INTEGER NOT NULL REFERENCES scripture_verses(ordinal),
                cycle INTEGER NOT NULL CHECK(cycle>0),revision INTEGER NOT NULL CHECK(revision>0))''')
            self.connection.execute('''CREATE TABLE scripture_entries (
                id TEXT PRIMARY KEY,verse_ordinal INTEGER NOT NULL REFERENCES scripture_verses(ordinal),
                cycle INTEGER NOT NULL CHECK(cycle>0),started_at TEXT NOT NULL,completed_at TEXT NOT NULL,
                credit_date TEXT NOT NULL,duration_seconds INTEGER NOT NULL CHECK(duration_seconds=600),
                notes TEXT NOT NULL,habit_id TEXT NOT NULL,UNIQUE(verse_ordinal,cycle))''')
            self.connection.execute('CREATE INDEX scripture_entry_verses ON scripture_entries(verse_ordinal,completed_at)')
            self.connection.executemany('INSERT INTO scripture_verses(ordinal,book,chapter,verse,text,source_page) VALUES(?,?,?,?,?,?)',
                [(v.ordinal,v.book,v.chapter,v.verse,v.text,v.source_page) for v in catalog()])
            self.connection.execute('INSERT INTO scripture_progress VALUES(1,1,1,1)')
            self.connection.execute('PRAGMA user_version=1')

    def progress(self):
        return dict(self.connection.execute('SELECT * FROM scripture_progress WHERE id=1').fetchone())

    def verse(self,ordinal):
        row=self.connection.execute('SELECT * FROM scripture_verses WHERE ordinal=?',(ordinal,)).fetchone()
        if row is None:raise ValueError('Choose a saved verse.')
        return Verse(**dict(row))

    def history(self,ordinal):
        return [dict(row) for row in self.connection.execute(
            'SELECT * FROM scripture_entries WHERE verse_ordinal=? ORDER BY cycle,completed_at,id',(ordinal,))]

    def validate(self):
        actual=[tuple(row) for row in self.connection.execute('SELECT ordinal,book,chapter,verse,text,source_page FROM scripture_verses ORDER BY ordinal')]
        expected=[(v.ordinal,v.book,v.chapter,v.verse,v.text,v.source_page) for v in catalog()]
        if actual!=expected:raise StoreError('Scripture backup verse text differs from the verified source catalog.')
        progress=self.progress()
        if progress['cycle']<1 or progress['revision']<1:raise StoreError('Invalid Scripture reading progress.')
        self.verse(progress['next_ordinal'])
        for entry in self.connection.execute('SELECT * FROM scripture_entries'):
            start=datetime.fromisoformat(entry['started_at']);end=datetime.fromisoformat(entry['completed_at'])
            day=date.fromisoformat(entry['credit_date'])
            if (start.tzinfo is None or end.tzinfo is None or end<start or day!=start.date()
                    or entry['duration_seconds']!=600 or entry['cycle']>progress['cycle']
                    or not entry['id'] or not entry['habit_id']):
                raise StoreError('Invalid Scripture study session in backup.')
