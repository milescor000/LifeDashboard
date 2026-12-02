"""Gift recipients, categorized items, and independent budgets in local SQLite."""
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from .calendar_store import ConflictError,StoreError,database_path
from .sqlite_store import SQLiteStore,backup_database

MAX_CENTS=999_999_999_999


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
        if version not in (0,1,2) or (version==0 and tables):
            raise StoreError('Unsupported Wishlists database. The existing file has not been reset.')
        if version in (1,2):
            required={
                'wishlist_profiles':{'id','name','notes','revision','created_at','updated_at'},
                'wishlist_state':{'id','selected_profile_id'},
            }
            if version==2:required.update({
                'wishlist_categories':{'id','profile_id','name','is_default','position'},
                'wishlist_items':{'id','profile_id','category_id','title','price_cents','selected'},
                'wishlist_budgets':{'profile_id','amount_cents'},
            })
            for table,columns in required.items():
                if not columns<={row[1] for row in self.connection.execute(f'PRAGMA table_info({table})')}:
                    raise StoreError(f'Incomplete Wishlists schema ({table}); no data was reset.')
            if not self.connection.execute('SELECT 1 FROM wishlist_state WHERE id=1').fetchone():
                raise StoreError('Wishlist selection state is missing; no data was reset.')
            if version==2:return
            self._upgrade_items()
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
        self._upgrade_items(backup=False)

    def _upgrade_items(self,backup=True):
        # Keep the complete original records/text, not just the converted lines.
        originals={table:[tuple(row) for row in self.connection.execute(f'SELECT * FROM {table} ORDER BY rowid')]
                   for table in ('wishlist_profiles','wishlist_state')}
        if backup:backup_database(self.connection,self.path,'before-v1-to-v2')
        with self.transaction():
            self.connection.execute('''CREATE TABLE wishlist_categories (
                id TEXT PRIMARY KEY,profile_id TEXT NOT NULL REFERENCES wishlist_profiles(id) ON DELETE CASCADE,
                name TEXT NOT NULL CHECK(trim(name)!=''),is_default INTEGER NOT NULL DEFAULT 0 CHECK(is_default IN (0,1)),
                position INTEGER NOT NULL CHECK(position>=0),UNIQUE(id,profile_id),UNIQUE(profile_id,name COLLATE NOCASE))''')
            self.connection.execute('CREATE UNIQUE INDEX wishlist_default_category ON wishlist_categories(profile_id) WHERE is_default=1')
            self.connection.execute(f'''CREATE TABLE wishlist_items (
                id TEXT PRIMARY KEY,profile_id TEXT NOT NULL REFERENCES wishlist_profiles(id) ON DELETE CASCADE,
                category_id TEXT NOT NULL,title TEXT NOT NULL CHECK(trim(title)!=''),
                price_cents INTEGER CHECK(price_cents IS NULL OR (typeof(price_cents)='integer' AND price_cents BETWEEN 0 AND {MAX_CENTS})),
                selected INTEGER NOT NULL DEFAULT 0 CHECK(selected IN (0,1)),
                FOREIGN KEY(category_id,profile_id) REFERENCES wishlist_categories(id,profile_id))''')
            self.connection.execute(f'''CREATE TABLE wishlist_budgets (
                profile_id TEXT PRIMARY KEY REFERENCES wishlist_profiles(id) ON DELETE CASCADE,
                amount_cents INTEGER CHECK(amount_cents IS NULL OR (typeof(amount_cents)='integer' AND amount_cents BETWEEN 0 AND {MAX_CENTS})))''')
            for row in self.connection.execute('SELECT id,notes FROM wishlist_profiles').fetchall():
                category=self._create_defaults(row['id'])
                titles=[line.strip() for line in row['notes'].splitlines() if line.strip()]
                for title in titles:self.connection.execute('INSERT INTO wishlist_items(id,profile_id,category_id,title) VALUES(?,?,?,?)',
                    (uuid4().hex,row['id'],category,title))
                if [item['title'] for item in self.items(row['id'])]!=titles:
                    raise StoreError('Wishlist gift migration verification failed.')
            for table,rows in originals.items():
                if rows!=[tuple(row) for row in self.connection.execute(f'SELECT * FROM {table} ORDER BY rowid')]:
                    raise StoreError('Wishlist migration verification failed; original data was preserved.')
            self.connection.execute('PRAGMA user_version=2')
            self.validate()
            if self.connection.execute('PRAGMA foreign_key_check').fetchall() or self.connection.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                raise StoreError('Wishlist migration integrity check failed.')

    def _create_defaults(self,ident):
        category=uuid4().hex
        self.connection.execute("INSERT INTO wishlist_categories VALUES(?,?, 'General',1,0)",(category,ident))
        self.connection.execute('INSERT INTO wishlist_budgets VALUES(?,NULL)',(ident,))
        return category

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
            self._create_defaults(ident)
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

    def _touch(self,profile):
        changed=self.connection.execute("UPDATE wishlist_profiles SET revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND revision=?",(profile.id,profile.revision))
        if changed.rowcount!=1:raise ConflictError('This wishlist changed elsewhere. Reload lists before making this change.')

    @staticmethod
    def _name(value):
        value=value.strip()
        if not value:raise ValueError('Enter a name.')
        return value

    @staticmethod
    def _money(value):
        if value is not None and (type(value) is not int or not 0<=value<=MAX_CENTS):
            raise ValueError('Enter a nonnegative amount with at most two decimal places.')

    def categories(self,profile_id):
        return self.connection.execute('SELECT * FROM wishlist_categories WHERE profile_id=? ORDER BY position,rowid',(profile_id,)).fetchall()

    def save_category(self,profile,name,ident=None):
        name=self._name(name)
        with self.transaction():
            self._touch(profile)
            if any(row['id']!=ident and row['name'].casefold()==name.casefold() for row in self.categories(profile.id)):
                raise ValueError('A category with that name already exists for this person.')
            if ident is None:
                ident=uuid4().hex
                position=max((row['position'] for row in self.categories(profile.id)),default=-1)+1
                self.connection.execute('INSERT INTO wishlist_categories VALUES(?,?,?,0,?)',(ident,profile.id,name,position))
            elif self.connection.execute('UPDATE wishlist_categories SET name=? WHERE id=? AND profile_id=?',(name,ident,profile.id)).rowcount!=1:
                raise ConflictError('Category no longer exists. Reload lists.')
        return ident

    def delete_category(self,profile,ident):
        with self.transaction():
            self._touch(profile)
            category=self.connection.execute('SELECT * FROM wishlist_categories WHERE id=? AND profile_id=?',(ident,profile.id)).fetchone()
            if category is None:raise ConflictError('Category no longer exists. Reload lists.')
            if category['is_default']:raise ValueError('Keep the default category. You can rename it.')
            if self.items(profile.id,ident):raise ValueError('Move or delete the items in this category first.')
            self.connection.execute('DELETE FROM wishlist_categories WHERE id=?',(ident,))

    def reorder_categories(self,profile,ordered_ids):
        with self.transaction():
            self._touch(profile)
            current=self.categories(profile.id)
            if len(ordered_ids)!=len(current) or set(ordered_ids)!={row['id'] for row in current}:raise ValueError('Keep every category exactly once.')
            for position,ident in enumerate(ordered_ids):
                self.connection.execute('UPDATE wishlist_categories SET position=? WHERE id=? AND profile_id=?',(position,ident,profile.id))

    def items(self,profile_id,category_id=None,selected_only=False):
        sql='''SELECT i.*,c.name AS category_name FROM wishlist_items i JOIN wishlist_categories c ON c.id=i.category_id
               WHERE i.profile_id=?''';args=[profile_id]
        if category_id is not None:sql+=' AND i.category_id=?';args.append(category_id)
        if selected_only:sql+=' AND i.selected=1'
        return self.connection.execute(sql+' ORDER BY c.position,i.rowid',args).fetchall()

    def save_item(self,profile,category_id,title,price_cents=None,ident=None):
        title=self._name(title);self._money(price_cents)
        with self.transaction():
            self._touch(profile)
            if not any(row['id']==category_id for row in self.categories(profile.id)):raise ValueError('Choose a category belonging to this person.')
            if ident is None:
                ident=uuid4().hex
                self.connection.execute('INSERT INTO wishlist_items(id,profile_id,category_id,title,price_cents) VALUES(?,?,?,?,?)',(ident,profile.id,category_id,title,price_cents))
            elif self.connection.execute('UPDATE wishlist_items SET category_id=?,title=?,price_cents=? WHERE id=? AND profile_id=?',
                    (category_id,title,price_cents,ident,profile.id)).rowcount!=1:raise ConflictError('Gift no longer exists. Reload lists.')
        return ident

    def delete_item(self,profile,ident):
        with self.transaction():
            self._touch(profile)
            if self.connection.execute('DELETE FROM wishlist_items WHERE id=? AND profile_id=?',(ident,profile.id)).rowcount!=1:
                raise ConflictError('Gift no longer exists. Reload lists.')

    def select_item(self,profile,ident,selected):
        with self.transaction():
            self._touch(profile)
            if self.connection.execute('UPDATE wishlist_items SET selected=? WHERE id=? AND profile_id=?',(int(bool(selected)),ident,profile.id)).rowcount!=1:
                raise ConflictError('Gift no longer exists. Reload lists.')

    def save_budget(self,profile,amount_cents):
        self._money(amount_cents)
        with self.transaction():
            self._touch(profile)
            self.connection.execute('UPDATE wishlist_budgets SET amount_cents=? WHERE profile_id=?',(amount_cents,profile.id))

    def budget(self,profile_id):
        row=self.connection.execute('SELECT amount_cents FROM wishlist_budgets WHERE profile_id=?',(profile_id,)).fetchone()
        selected=self.items(profile_id,selected_only=True)
        return {'amount':row[0] if row else None,'spent':sum(item['price_cents'] or 0 for item in selected),
                'unpriced':sum(item['price_cents'] is None for item in selected),'items':selected}

    def purchased(self,profile):
        with self.transaction():
            self._touch(profile)
            if not self.items(profile.id,selected_only=True):raise ValueError('Select at least one gift for the budget first.')
            self.connection.execute('DELETE FROM wishlist_items WHERE profile_id=? AND selected=1',(profile.id,))
            self.connection.execute('UPDATE wishlist_budgets SET amount_cents=NULL WHERE profile_id=?',(profile.id,))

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
        for profile in self.list_profiles():
            categories=self.categories(profile.id)
            if sum(row['is_default']==1 for row in categories)!=1:raise StoreError('Invalid default Wishlist category.')
            category_names=set()
            for row in categories:
                if (not isinstance(row['name'],str) or not row['name'].strip() or row['name']!=row['name'].strip()
                        or row['name'].casefold() in category_names or row['is_default'] not in (0,1)
                        or type(row['position']) is not int or row['position']<0):raise StoreError('Invalid Wishlist category.')
                category_names.add(row['name'].casefold())
            budgets=self.connection.execute('SELECT * FROM wishlist_budgets WHERE profile_id=?',(profile.id,)).fetchall()
            if len(budgets)!=1:raise StoreError('Missing Wishlist budget.')
            self._money(budgets[0]['amount_cents'])
        for row in self.connection.execute('SELECT * FROM wishlist_items'):
            if not isinstance(row['title'],str) or not row['title'].strip() or row['title']!=row['title'].strip() or row['selected'] not in (0,1):
                raise StoreError('Invalid Wishlist item.')
            self._money(row['price_cents'])
        if self.connection.execute('PRAGMA foreign_key_check').fetchall():raise StoreError('Invalid Wishlist links.')
