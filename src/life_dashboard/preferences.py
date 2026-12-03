"""Global UI preferences, separate from any tab's records."""
import json
from .calendar_store import StoreError, database_path
from .sqlite_store import SQLiteStore

TAB_IDS = ('Dashboard','Calendar','Habits','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals')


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
        if (isinstance(order,list) and len(order) in range(3,len(TAB_IDS))
                and all(isinstance(name,str) for name in order)
                and set(order)==set(TAB_IDS[:len(order)]) and order[0]=='Dashboard'):
            order=order+list(TAB_IDS[len(order):])
            self.save_tab_order(order)
        if not isinstance(order,list) or len(order)!=len(TAB_IDS) or any(not isinstance(name,str) for name in order) or set(order)!=set(TAB_IDS) or order[0]!='Dashboard':
            raise StoreError('Invalid saved tab order. Settings were not reset.')
        return order

    def save_tab_order(self,order):
        if len(order)!=len(TAB_IDS) or any(not isinstance(name,str) for name in order) or set(order)!=set(TAB_IDS) or order[0]!='Dashboard':
            raise ValueError('Dashboard stays first; reorder the other tabs below it.')
        with self.transaction():
            self.connection.execute("INSERT INTO preferences VALUES('tab_order',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(order),))

    def _value(self,key,default):
        row=self.connection.execute('SELECT value FROM preferences WHERE key=?',(key,)).fetchone()
        return json.loads(row[0]) if row else default

    def _save(self,key,value):
        with self.transaction():
            self.connection.execute('INSERT INTO preferences VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,json.dumps(value)))

    def hidden_tabs(self):
        hidden=self._value('hidden_tabs',[])
        if not isinstance(hidden,list) or any(not isinstance(t,str) or t not in TAB_IDS[1:] for t in hidden) or len(set(hidden))!=len(hidden):
            raise StoreError('Invalid saved tab visibility; settings were not reset.')
        return hidden

    def save_hidden_tabs(self,hidden):
        if any(t not in TAB_IDS[1:] for t in hidden) or len(set(hidden))!=len(hidden):
            raise ValueError('Dashboard must remain visible.')
        self._save('hidden_tabs',list(hidden))

    def navigation_groups(self):
        groups=self._value('navigation_groups',[])
        try:self.validate_groups(groups)
        except ValueError as error:raise StoreError('Invalid saved tab groups; settings were not reset.') from error
        return groups

    @staticmethod
    def validate_groups(groups):
        if not isinstance(groups,list):raise ValueError('Invalid tab groups.')
        ids=set();names=set();tabs=set()
        for group in groups:
            if (not isinstance(group,dict) or set(group)!={'id','name','tabs','expanded'}
                    or not isinstance(group['id'],str) or not group['id'] or group['id'] in ids
                    or not isinstance(group['name'],str) or not group['name'].strip() or group['name']!=group['name'].strip()
                    or group['name'].casefold() in names or group['name'].casefold()=='ungrouped'
                    or not isinstance(group['tabs'],list) or any(not isinstance(t,str) or t not in TAB_IDS[1:] for t in group['tabs'])
                    or len(set(group['tabs']))!=len(group['tabs']) or tabs.intersection(group['tabs'])
                    or type(group['expanded']) is not bool):
                raise ValueError('Use unique group names and assign each non-Dashboard tab to at most one group. Ungrouped is reserved.')
            ids.add(group['id']);names.add(group['name'].casefold());tabs.update(group['tabs'])

    def save_navigation_groups(self,groups):
        self.validate_groups(groups);self._save('navigation_groups',groups)

    def reorder_navigation_groups(self,order):
        groups=self.navigation_groups();by_id={group['id']:group for group in groups}
        if not isinstance(order,list) or len(order)!=len(groups) or any(not isinstance(ident,str) for ident in order) or set(order)!=set(by_id):
            raise ValueError('The groups changed during reordering. Reload and try again.')
        self.save_navigation_groups([by_id[ident] for ident in order])

    def save_navigation(self,order,groups):
        self.validate_groups(groups)
        if len(order)!=len(TAB_IDS) or set(order)!=set(TAB_IDS) or order[0]!='Dashboard':raise ValueError('Dashboard stays first; keep every tab once.')
        with self.transaction():
            for key,value in (('tab_order',order),('navigation_groups',groups)):
                self.connection.execute('INSERT INTO preferences VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,json.dumps(value)))

    def review_sort(self,kind):
        sorts=self._value('review_sort',{})
        if not isinstance(sorts,dict) or any(k not in ('book','movie') or v not in ('title','score_desc','score_asc') for k,v in sorts.items()):
            raise StoreError('Invalid saved review sort order; settings were not reset.')
        if kind not in ('book','movie'):raise ValueError('Choose a review tab.')
        return sorts.get(kind,'title')

    def save_review_sort(self,kind,sort):
        if kind not in ('book','movie') or sort not in ('title','score_desc','score_asc'):raise ValueError('Choose a review sort order.')
        self.review_sort(kind);sorts=self._value('review_sort',{});sorts[kind]=sort;self._save('review_sort',sorts)

    def dashboard_layout(self):
        layout=self._value('dashboard_layout',[{'id':key,'visible':True} for key in WIDGET_IDS])
        if (isinstance(layout,list) and len(layout)==2
                and all(isinstance(entry,dict) and set(entry)=={'id','visible'} and type(entry['visible']) is bool
                        and isinstance(entry['id'],str) for entry in layout)
                and {entry['id'] for entry in layout}=={'study','schedule'}):
            # Upgrade the returned layout without altering old archive fingerprints.
            layout=layout+[{'id':'todos','visible':True}]
        validate_layout(layout)
        return layout

    def save_dashboard_layout(self,layout):
        if (isinstance(layout,list) and len(layout)==2 and all(isinstance(e,dict) and set(e)=={'id','visible'}
                and isinstance(e['id'],str) and type(e['visible']) is bool for e in layout)
                and {e['id'] for e in layout}=={'study','schedule'}):layout=layout+[{'id':'todos','visible':True}]
        validate_layout(layout)
        self._save('dashboard_layout',layout)


WIDGET_IDS=('study','schedule','todos')
WIDGET_NAMES={'study':'Study Time','schedule':'Week calendar','todos':'To-Do'}


def validate_layout(layout):
    if (not isinstance(layout,list) or len(layout)!=len(WIDGET_IDS)
            or any(not isinstance(entry,dict) or set(entry)!={'id','visible'} or not isinstance(entry['id'],str)
                   or type(entry['visible']) is not bool for entry in layout)
            or {entry['id'] for entry in layout}!=set(WIDGET_IDS)):
        raise StoreError('Invalid Dashboard widget layout; settings were not reset.')
