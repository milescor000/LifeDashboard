"""Separate book/movie databases sharing validation and review mechanics."""
from dataclasses import dataclass
from decimal import Decimal,InvalidOperation
from uuid import uuid4

from .calendar_store import ConflictError,StoreError,database_path
from .sqlite_store import SQLiteStore

SORTS=('title','score_desc','score_asc')


def rating_steps(value):
    try:
        number=Decimal(str(value))
        if not number.is_finite() or not 0<=number<=5 or number*2!=(number*2).to_integral_value():raise ValueError
        return int(number*2)
    except (InvalidOperation,ValueError):raise ValueError('Choose a score from 0 through 5 in steps of 0.5.') from None


@dataclass(frozen=True)
class Review:
    id: str
    title: str
    author: str
    score_steps: int
    revision: int

    @property
    def score_text(self):return f'{Decimal(self.score_steps)/2:.2f}'


class ReviewStore(SQLiteStore):
    def __init__(self,kind,path=None):
        if kind not in ('book','movie'):raise ValueError('Choose book or movie reviews.')
        self.kind=kind
        super().__init__(path or database_path().with_name(f'{kind}_reviews.sqlite3'))

    def _migrate(self):
        version=self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables={row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0,1) or (version==0 and tables):raise StoreError(f'Unsupported {self.kind} review database; existing data was not reset.')
        if version==1:
            if not {'id','title','author','score_steps','revision'}<={row[1] for row in self.connection.execute('PRAGMA table_info(reviews)')}:
                raise StoreError('Incomplete review database; existing data was not reset.')
            return
        with self.transaction():
            self.connection.execute('''CREATE TABLE reviews (
                id TEXT PRIMARY KEY,title TEXT NOT NULL CHECK(trim(title)!=''),author TEXT NOT NULL DEFAULT '',
                score_steps INTEGER NOT NULL CHECK(typeof(score_steps)='integer' AND score_steps BETWEEN 0 AND 10),
                revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0))''')
            self.connection.execute('PRAGMA user_version=1')

    def list_reviews(self,sort='title'):
        if sort not in SORTS:raise ValueError('Choose a review sort order.')
        rows=[Review(*tuple(row)) for row in self.connection.execute('SELECT id,title,author,score_steps,revision FROM reviews')]
        return sorted(rows,key=lambda r:((-r.score_steps if sort=='score_desc' else r.score_steps if sort=='score_asc' else 0),r.title.casefold(),r.author.casefold(),r.id))

    def save(self,title,score,author='',review=None):
        title=title.strip();author=author.strip();steps=rating_steps(score)
        if not title:raise ValueError(f'Enter a {self.kind} title.')
        if self.kind=='book' and not author:raise ValueError('Enter the book author.')
        if self.kind=='movie' and author:raise ValueError('Movie reviews do not use an author.')
        ident=review.id if review else uuid4().hex;revision=review.revision+1 if review else 1
        with self.transaction():
            if review:
                if self.connection.execute('UPDATE reviews SET title=?,author=?,score_steps=?,revision=revision+1 WHERE id=? AND revision=?',
                        (title,author,steps,ident,review.revision)).rowcount!=1:raise ConflictError('This review changed elsewhere. Reload before editing.')
            else:self.connection.execute('INSERT INTO reviews(id,title,author,score_steps) VALUES(?,?,?,?)',(ident,title,author,steps))
        return Review(ident,title,author,steps,revision)

    def delete(self,review):
        with self.transaction():
            if self.connection.execute('DELETE FROM reviews WHERE id=? AND revision=?',(review.id,review.revision)).rowcount!=1:
                raise ConflictError('This review changed elsewhere. Reload before deleting.')

    def validate(self):
        for row in self.connection.execute('SELECT * FROM reviews'):
            if (not isinstance(row['id'],str) or not row['id'] or not isinstance(row['title'],str) or not row['title'].strip()
                    or row['title']!=row['title'].strip() or not isinstance(row['author'],str) or row['author']!=row['author'].strip()
                    or (self.kind=='book' and not row['author']) or (self.kind=='movie' and row['author'])
                    or type(row['score_steps']) is not int or not 0<=row['score_steps']<=10
                    or type(row['revision']) is not int or row['revision']<1):raise StoreError(f'Invalid {self.kind} review in backup.')
