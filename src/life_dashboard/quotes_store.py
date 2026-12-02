"""Saved quotes and one random selection per local day, stable across restarts."""
from dataclasses import dataclass
from datetime import date
from random import SystemRandom
from uuid import uuid4

from .calendar_store import ConflictError,StoreError,database_path
from .sqlite_store import SQLiteStore


@dataclass(frozen=True)
class Quote:
    id: str
    text: str
    author: str
    revision: int


class QuotesStore(SQLiteStore):
    def __init__(self,path=None):super().__init__(path or database_path().with_name('quotes.sqlite3'))

    def _migrate(self):
        version=self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables={row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0,1) or (version==0 and tables):raise StoreError('Unsupported Quotes database; existing data was not reset.')
        if version==1:
            for table,columns in {'quotes':{'id','text','author','revision'},'quote_day':{'id','selected_on','quote_id'}}.items():
                if not columns<={row[1] for row in self.connection.execute(f'PRAGMA table_info({table})')}:raise StoreError('Incomplete Quotes database; existing data was not reset.')
            if self.connection.execute('SELECT count(*) FROM quote_day WHERE id=1').fetchone()[0]!=1:raise StoreError('Missing quote selection state; existing data was not reset.')
            return
        with self.transaction():
            self.connection.execute("CREATE TABLE quotes(id TEXT PRIMARY KEY,text TEXT NOT NULL CHECK(trim(text)!=''),author TEXT NOT NULL DEFAULT '',revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0))")
            self.connection.execute('CREATE TABLE quote_day(id INTEGER PRIMARY KEY CHECK(id=1),selected_on TEXT,quote_id TEXT REFERENCES quotes(id) ON DELETE SET NULL)')
            self.connection.execute('INSERT INTO quote_day VALUES(1,NULL,NULL)');self.connection.execute('PRAGMA user_version=1')

    def list_quotes(self):return [Quote(*tuple(row)) for row in self.connection.execute('SELECT id,text,author,revision FROM quotes ORDER BY rowid')]

    def save(self,text,author='',quote=None):
        text=text.strip();author=author.strip()
        if not text:raise ValueError('Enter a quote.')
        ident=quote.id if quote else uuid4().hex
        with self.transaction():
            if quote:
                if self.connection.execute('UPDATE quotes SET text=?,author=?,revision=revision+1 WHERE id=? AND revision=?',(text,author,ident,quote.revision)).rowcount!=1:
                    raise ConflictError('This quote changed elsewhere. Reload before editing.')
            else:self.connection.execute('INSERT INTO quotes(id,text,author) VALUES(?,?,?)',(ident,text,author))
        return next(q for q in self.list_quotes() if q.id==ident)

    def delete(self,quote):
        with self.transaction():
            if self.connection.execute('DELETE FROM quotes WHERE id=? AND revision=?',(quote.id,quote.revision)).rowcount!=1:
                raise ConflictError('This quote changed elsewhere. Reload before deleting.')

    def quote_of_day(self,day=None):
        day=day or date.today()
        state=self.connection.execute('SELECT * FROM quote_day WHERE id=1').fetchone()
        quotes=self.list_quotes();saved=next((q for q in quotes if q.id==state['quote_id']),None)
        if state['selected_on']==day.isoformat() and (saved is not None or not quotes):return saved
        with self.transaction():
            state=self.connection.execute('SELECT * FROM quote_day WHERE id=1').fetchone();quotes=self.list_quotes()
            saved=next((q for q in quotes if q.id==state['quote_id']),None)
            if state['selected_on']==day.isoformat() and saved is not None:return saved
            selected=SystemRandom().choice(quotes) if quotes else None
            self.connection.execute('UPDATE quote_day SET selected_on=?,quote_id=? WHERE id=1',(day.isoformat(),selected.id if selected else None))
        return selected

    def validate(self):
        for quote in self.list_quotes():
            if (not quote.id or not isinstance(quote.text,str) or not quote.text.strip() or quote.text!=quote.text.strip()
                    or not isinstance(quote.author,str) or type(quote.revision) is not int or quote.revision<1):raise StoreError('Invalid saved quote.')
        states=self.connection.execute('SELECT * FROM quote_day').fetchall()
        if len(states)!=1 or states[0]['id']!=1:raise StoreError('Invalid daily quote state.')
        if states[0]['selected_on'] is not None:date.fromisoformat(states[0]['selected_on'])
        if self.connection.execute('PRAGMA foreign_key_check').fetchall():raise StoreError('Invalid daily quote reference.')
