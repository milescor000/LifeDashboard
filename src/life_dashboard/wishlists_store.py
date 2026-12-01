"""Named gift recipients and freeform wishlists in their own local database."""
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from .calendar_store import ConflictError,StoreError,database_path
from .sqlite_store import SQLiteStore


@dataclass(frozen=True)
class WishlistProfile:
    id: str
    name: str
    notes: str
    revision: int


class WishlistsStore(SQLiteStore):
    def __init__(self,path=None):
        super().__init__(path or database_path().with_name('wishlists.sqlite3'))

    def _migrate(self):
        version=self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables={row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0,1) or (version==0 and tables):
            raise StoreError('Unsupported Wishlists database. The existing file has not been reset.')
        if version==1:
            for table,columns in {
                'wishlist_profiles':{'id','name','notes','revision','created_at','updated_at'},
                'wishlist_state':{'id','selected_profile_id'},
            }.items():
                if not columns<={row[1] for row in self.connection.execute(f'PRAGMA table_info({table})')}:
                    raise StoreError(f'Incomplete Wishlists schema ({table}); no data was reset.')
            if not self.connection.execute('SELECT 1 FROM wishlist_state WHERE id=1').fetchone():
                raise StoreError('Wishlist selection state is missing; no data was reset.')
            return
        with self.transaction():
            self.connection.execute('''CREATE TABLE wishlist_profiles (
                id TEXT PRIMARY KEY,name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(trim(name)!=''),
                notes TEXT NOT NULL DEFAULT '',revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')))''')
            self.connection.execute('''CREATE TABLE wishlist_state (
                id INTEGER PRIMARY KEY CHECK(id=1),
                selected_profile_id TEXT REFERENCES wishlist_profiles(id) ON DELETE SET NULL)''')
            self.connection.execute('INSERT INTO wishlist_state VALUES(1,NULL)')
            self.connection.execute('PRAGMA user_version=1')

    @staticmethod
    def _profile(row):
        return WishlistProfile(row['id'],row['name'],row['notes'],row['revision']) if row else None

    def list_profiles(self):
        return [self._profile(row) for row in self.connection.execute('SELECT * FROM wishlist_profiles ORDER BY name COLLATE NOCASE,id')]

    def get_profile(self,ident):
        return self._profile(self.connection.execute('SELECT * FROM wishlist_profiles WHERE id=?',(ident,)).fetchone())

    def selected_id(self):
        return self.connection.execute('SELECT selected_profile_id FROM wishlist_state WHERE id=1').fetchone()[0]

    def select_profile(self,ident):
        with self.transaction():
            if ident is not None and self.get_profile(ident) is None:
                raise ConflictError('This person was deleted in another app instance. Reload the saved lists.')
            self.connection.execute('UPDATE wishlist_state SET selected_profile_id=? WHERE id=1',(ident,))

    def add_profile(self,name):
        name=name.strip()
        if not name:raise ValueError('Enter a name for this person.')
        ident=uuid4().hex
        with self.transaction():
            if any(person.name.casefold()==name.casefold() for person in self.list_profiles()):
                raise ValueError('A person with that name already exists. Select their profile to edit its gift list.')
            self.connection.execute('INSERT INTO wishlist_profiles(id,name) VALUES(?,?)',(ident,name))
            self.connection.execute('UPDATE wishlist_state SET selected_profile_id=? WHERE id=1',(ident,))
        return self.get_profile(ident)

    def save_notes(self,profile,notes):
        if not isinstance(notes,str):raise ValueError('Gift ideas must be plain text.')
        with self.transaction():
            changed=self.connection.execute('''UPDATE wishlist_profiles SET notes=?,revision=revision+1,
                updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND revision=?''',
                (notes,profile.id,profile.revision))
            if changed.rowcount!=1:
                raise ConflictError('This profile changed or was deleted in another app instance. Your text is still here; copy it or reload the saved list before continuing.')
        return self.get_profile(profile.id)

    def delete_profile(self,profile):
        with self.transaction():
            changed=self.connection.execute('DELETE FROM wishlist_profiles WHERE id=? AND revision=?',(profile.id,profile.revision))
            if changed.rowcount!=1:raise ConflictError('This profile changed elsewhere. Reload before deleting it.')
            if self.selected_id() is None:
                next_profile=self.connection.execute('SELECT id FROM wishlist_profiles ORDER BY name COLLATE NOCASE,id LIMIT 1').fetchone()
                self.connection.execute('UPDATE wishlist_state SET selected_profile_id=? WHERE id=1',(next_profile[0] if next_profile else None,))

    def validate(self):
        names=set()
        for row in self.connection.execute('SELECT * FROM wishlist_profiles'):
            name=row['name']
            if (not row['id'] or not isinstance(name,str) or not name.strip() or name!=name.strip()
                    or name.casefold() in names or not isinstance(row['notes'],str)
                    or type(row['revision']) is not int or row['revision']<1):
                raise StoreError('Invalid Wishlist profile in backup.')
            names.add(name.casefold())
            for field in ('created_at','updated_at'):
                if not isinstance(row[field],str):raise StoreError('Invalid Wishlist timestamp in backup.')
                datetime.fromisoformat(row[field].replace('Z','+00:00'))
        if self.connection.execute('SELECT count(*) FROM wishlist_state').fetchone()[0]!=1:
            raise StoreError('Invalid Wishlist selection state in backup.')
        if self.selected_id() is not None and self.get_profile(self.selected_id()) is None:
            raise StoreError('The saved Wishlist selection is invalid.')
