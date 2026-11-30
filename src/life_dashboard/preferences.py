"""Global UI preferences, separate from any tab's records."""
import json
from .calendar_store import StoreError, database_path
from .sqlite_store import SQLiteStore

TAB_IDS = ('Dashboard','Calendar','Habits')


class Preferences(SQLiteStore):
    def __init__(self,path=None):
        super().__init__(path or database_path().with_name('settings.sqlite3'))

    def _migrate(self):
        version = self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables = {r[0] for r in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version > 1 or (version == 0 and tables):
            raise StoreError('Unsupported settings database; existing file retained.')
        if version == 0:
            with self.transaction():
                self.connection.execute('CREATE TABLE preferences(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
                self.connection.execute('PRAGMA user_version=1')
        elif not {'key','value'} <= {r[1] for r in self.connection.execute('PRAGMA table_info(preferences)')}:
            raise StoreError('Incomplete settings database; existing file retained.')

    def tab_order(self):
        row = self.connection.execute("SELECT value FROM preferences WHERE key='tab_order'").fetchone()
        if row is None:
            return list(TAB_IDS)
        order = json.loads(row[0])
        if not isinstance(order,list) or len(order)!=3 or set(order)!=set(TAB_IDS) or order[0]!='Dashboard':
            raise StoreError('Invalid saved tab order. Settings were not reset.')
        return order

    def save_tab_order(self,order):
        if len(order)!=3 or set(order)!=set(TAB_IDS) or order[0]!='Dashboard':
            raise ValueError('Dashboard stays first; reorder Calendar and Habits below it.')
        with self.transaction():
            self.connection.execute("INSERT INTO preferences VALUES('tab_order',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(order),))
