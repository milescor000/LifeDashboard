"""Habit definitions, order, and raw daily logs in the Habits-owned database."""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import math
from uuid import uuid4

from .calendar_store import ConflictError, StoreError, database_path
from .sqlite_store import SQLiteStore, backup_database
from .habit_schema import SCHEMA, HABIT_SCHEMA_VERSION, TARGET_SCHEMA, seed_target_history
from .state import DailyLog


@dataclass
class DailyHabitLog(DailyLog):
    day: date = field(default_factory=date.today)
    revision: int = 0


@dataclass
class HabitDefinition:
    id: str
    name: str
    kind: str
    goal: float
    unit: str
    created_on: date
    revision: int
    term: str
    position: int


MAX_HABITS = 20


def habit_database_path():
    return database_path().with_name('habits.sqlite3')


class HabitStore(SQLiteStore):
    def __init__(self, path=None, *, _staged=False):
        if path is None and not _staged:
            from .storage_migration import prepare_databases
            prepare_databases(database_path())
        super().__init__(path or habit_database_path())

    def _migrate(self):
        version = self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables = {r[0] for r in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version > HABIT_SCHEMA_VERSION or (version == 0 and tables):
            raise StoreError('Unsupported Habits database. The file has not been reset.')
        if version in (1,2):
            required = {'habit_definitions': {'id','name','kind','goal','unit','created_on','revision','term','position','created_at','updated_at'},
                        'habit_daily_logs': {'log_date','focused_minutes','break_minutes','scripture_done','revision','created_at','updated_at'},
                        'habit_logs': {'habit_id','log_date','value','revision','recorded_kind','recorded_goal','recorded_unit','created_at','updated_at'},
                        'legacy_habit_metadata': {'habit_id','original_name','was_archived'}}
            if version==2:
                required['habit_targets']={'habit_id','effective_date','kind','goal','unit'}
            for table, columns in required.items():
                if not columns <= {r[1] for r in self.connection.execute(f'PRAGMA table_info({table})')}:
                    raise StoreError(f'Incomplete Habits schema ({table}); no data was reset.')
            if version==2:
                return
            backup_database(self.connection,self.path,'before-v1-to-v2')
            with self.transaction():
                self.connection.execute(TARGET_SCHEMA)
                seed_target_history(self.connection)
                self.connection.execute('PRAGMA user_version=2')
            return
        with self.transaction():
            for statement in SCHEMA:
                self.connection.execute(statement)
            for position, (ident, name, kind, goal, unit) in enumerate((('study','Study Time','study',480,'minutes'),('scripture','Scripture Study','check',1,'10-minute goal'))):
                self.connection.execute('INSERT INTO habit_definitions(id,name,kind,goal,unit,created_on,position) VALUES(?,?,?,?,?,?,?)',
                                        (ident,name,kind,goal,unit,date.today().isoformat(),position))
            self.connection.execute(TARGET_SCHEMA)
            seed_target_history(self.connection)
            self.connection.execute('PRAGMA user_version=2')

    @staticmethod
    def _day_key(day):
        if not isinstance(day, date) or isinstance(day, datetime):
            raise ValueError("Select a valid calendar date.")
        return day.isoformat()

    @staticmethod
    def _from_row(row):
        return DailyHabitLog(focused=row['focused_minutes'], breaks=row['break_minutes'],
                             scripture=bool(row['scripture_done']), day=date.fromisoformat(row['log_date']),
                             revision=row['revision'])

    def get_day(self, day):
        row = self.connection.execute('SELECT * FROM habit_daily_logs WHERE log_date=?', (self._day_key(day),)).fetchone()
        return self._from_row(row) if row is not None else DailyHabitLog(day=day)

    def list_days(self):
        return [self._from_row(row) for row in self.connection.execute(
            """SELECT dates.log_date,COALESCE(d.focused_minutes,0) AS focused_minutes,
                      COALESCE(d.break_minutes,0) AS break_minutes,COALESCE(d.scripture_done,0) AS scripture_done,
                      COALESCE(d.revision,0) AS revision
               FROM (SELECT log_date FROM habit_daily_logs UNION SELECT log_date FROM habit_logs) dates
               LEFT JOIN habit_daily_logs d ON d.log_date=dates.log_date ORDER BY dates.log_date DESC""")]

    def log_focus(self, day):
        # Increment in SQLite so two app instances cannot overwrite each other's logs.
        with self.transaction():
            self.connection.execute(
                """INSERT INTO habit_daily_logs(log_date,focused_minutes) VALUES(?,50)
                   ON CONFLICT(log_date) DO UPDATE SET
                   focused_minutes=habit_daily_logs.focused_minutes+50,
                   revision=habit_daily_logs.revision+1,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')""", (self._day_key(day),))

    def log_break(self, day):
        with self.transaction():
            self.connection.execute(
                """INSERT INTO habit_daily_logs(log_date,break_minutes) VALUES(?,10)
                   ON CONFLICT(log_date) DO UPDATE SET
                   break_minutes=habit_daily_logs.break_minutes+10,
                   revision=habit_daily_logs.revision+1,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')""", (self._day_key(day),))

    def set_scripture_done(self, day, done):
        if not isinstance(done, bool):
            raise ValueError('Scripture check-in must be done or not done.')
        habit = self._habit('scripture')
        if self.target_for_day(habit,day)['kind'] != 'check':
            raise ValueError('Scripture Study is numeric now; edit its value in the monthly grid.')
        self.set_habit_value(habit, day, float(done))

    def remove_focus(self, day):
        with self.transaction():
            result = self.connection.execute(
                """UPDATE habit_daily_logs SET focused_minutes=focused_minutes-50,revision=revision+1,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                   WHERE log_date=? AND focused_minutes>=50""", (self._day_key(day),))
            if result.rowcount != 1:
                raise ValueError('No complete 50-minute focus period is logged on this date.')

    def remove_break(self, day):
        with self.transaction():
            result = self.connection.execute(
                """UPDATE habit_daily_logs SET break_minutes=break_minutes-10,revision=revision+1,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                   WHERE log_date=? AND break_minutes>=10""", (self._day_key(day),))
            if result.rowcount != 1:
                raise ValueError('No complete 10-minute break period is logged on this date.')

    def _definition(self,row):
        target=self.connection.execute('SELECT kind,goal,unit FROM habit_targets WHERE habit_id=? AND effective_date<=? ORDER BY effective_date DESC LIMIT 1',(row['id'],date.today().isoformat())).fetchone()
        target=target or row
        return HabitDefinition(row['id'], row['name'], target['kind'], target['goal'], target['unit'],
                               date.fromisoformat(row['created_on']), row['revision'], row['term'], row['position'])

    def list_habits(self):
        return [self._definition(row) for row in self.connection.execute(
            "SELECT * FROM habit_definitions ORDER BY CASE term WHEN 'long' THEN 0 ELSE 1 END,position,id")]

    def _habit(self, ident):
        row = self.connection.execute('SELECT * FROM habit_definitions WHERE id=?', (ident,)).fetchone()
        if row is None:
            raise ValueError('This habit is no longer available. Reload Habits.')
        return self._definition(row)

    def _check_slots_and_name(self, name, exclude=None, needs_slot=False):
        active = self.list_habits()
        if needs_slot and len(active) >= MAX_HABITS:
            raise ValueError('All 20 habit slots are in use. Delete a habit to free a slot.')
        if any(h.id != exclude and h.name.casefold() == name.casefold() for h in active):
            raise ValueError('An active habit already uses this name.')

    @staticmethod
    def _validate_habit(name, kind, goal):
        if not name.strip():
            raise ValueError('Enter a habit name.')
        if kind not in ('check', 'quantity'):
            raise ValueError('Choose done/not-done or quantity tracking.')
        if not math.isfinite(goal) or goal <= 0:
            raise ValueError('Enter a positive, finite goal.')
        if kind == 'check' and goal != 1:
            raise ValueError('A done/not-done habit has a goal of 1.')

    def add_habit(self, name, kind='check', goal=1, unit='', term='long'):
        self._validate_habit(name, kind, goal)
        if term not in ('long', 'short'):
            raise ValueError('Choose long-term or short-term.')
        ident = uuid4().hex
        with self.transaction():
            self._check_slots_and_name(name.strip(), needs_slot=True)
            self.connection.execute(
                'INSERT INTO habit_definitions(id,name,kind,goal,unit,created_on,term,position) VALUES(?,?,?,?,?,?,?,?)',
                (ident, name.strip(), kind, goal, unit.strip(), date.today().isoformat(),term,
                 self.connection.execute('SELECT COALESCE(max(position),-1)+1 FROM habit_definitions WHERE term=?',(term,)).fetchone()[0]))
            self.connection.execute('INSERT INTO habit_targets VALUES(?,?,?,?,?)',(ident,date.today().isoformat(),kind,goal,unit.strip()))
        return self._habit(ident)

    def update_habit(self, habit, name, goal, unit, kind=None, term=None, effective_date=None):
        effective_date=effective_date or date.today()
        self._day_key(effective_date)
        if effective_date < habit.created_on:
            raise ValueError('A target cannot take effect before habit creation.')
        term = term or habit.term
        if term not in ('long', 'short'):
            raise ValueError('Choose long-term or short-term.')
        kind = kind or habit.kind
        if habit.id == 'study':
            if kind != 'study' or goal != 480 or unit != 'minutes':
                raise ValueError('Study Time stays linked to focus/break logs with an 8-hour credited goal.')
            if not name.strip():
                raise ValueError('Enter a habit name.')
        else:
            self._validate_habit(name, kind, goal)
        with self.transaction():
            self._check_slots_and_name(name.strip(), exclude=habit.id)
            old_target=self.target_for_day(habit,effective_date)
            position = habit.position if term == habit.term else self.connection.execute('SELECT COALESCE(max(position),-1)+1 FROM habit_definitions WHERE term=?',(term,)).fetchone()[0]
            result = self.connection.execute(
                """UPDATE habit_definitions SET name=?,kind=?,goal=?,unit=?,term=?,position=?,revision=revision+1,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND revision=?""",
                (name.strip(), kind, goal, unit.strip(),term,position, habit.id, habit.revision))
            if result.rowcount != 1:
                raise ConflictError('This habit changed in another app. Reload before editing it again.')
            if (kind,goal,unit.strip())!=(old_target['kind'],old_target['goal'],old_target['unit']):
                self.connection.execute('DELETE FROM habit_targets WHERE habit_id=? AND effective_date>=?',(habit.id,effective_date.isoformat()))
                self.connection.execute('INSERT INTO habit_targets VALUES(?,?,?,?,?)',(habit.id,effective_date.isoformat(),kind,goal,unit.strip()))

    def delete_habit(self, habit):
        if habit.id == 'study':
            raise ValueError('Study Time is required by the Dashboard and its focus/break accounting.')
        with self.transaction():
            self.connection.execute('DELETE FROM habit_logs WHERE habit_id=?', (habit.id,))
            result = self.connection.execute('DELETE FROM habit_definitions WHERE id=? AND revision=?', (habit.id, habit.revision))
            if result.rowcount != 1:
                raise ConflictError('This habit changed elsewhere. Reload before deleting it.')
            if habit.id == 'scripture':
                self.connection.execute(
                    """UPDATE habit_daily_logs SET scripture_done=0,revision=revision+1,
                       updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE scripture_done!=0""")

    def reorder_habits(self, term, ids):
        if term not in ('long','short'):
            raise ValueError('Choose long-term or short-term.')
        with self.transaction():
            current = [h.id for h in self.list_habits() if h.term == term]
            if len(ids) != len(set(ids)) or set(ids) != set(current):
                raise ConflictError('The habit group changed. Reload before reordering.')
            for position, ident in enumerate(ids):
                self.connection.execute("UPDATE habit_definitions SET position=?,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?",(position,ident))

    def habit_value(self, habit, day):
        if habit.id == 'study':
            return self.get_day(day).credited
        row = self.connection.execute('SELECT value FROM habit_logs WHERE habit_id=? AND log_date=?',
                                      (habit.id, self._day_key(day))).fetchone()
        return row['value'] if row else 0

    def set_habit_value(self, habit, day, value):
        if not math.isfinite(value) or value < 0:
            raise ValueError('Enter a finite value of zero or more.')
        if habit.id == 'study':
            raise ValueError('Study Time is derived from its focus and break logs. Use the linked study editor.')
        with self.transaction():
            current = self._habit(habit.id)
            if current.revision != habit.revision:
                raise ConflictError('This habit definition changed. Reload before logging with it.')
            if day < current.created_on:
                raise ValueError('Tracking starts on the habit creation date.')
            target=self.target_for_day(current,day)
            if target['kind'] == 'check' and value not in (0, 1):
                raise ValueError('A done/not-done value must be 0 or 1.')
            self.connection.execute(
                """INSERT INTO habit_logs(habit_id,log_date,value,recorded_kind,recorded_goal,recorded_unit) VALUES(?,?,?,?,?,?)
                   ON CONFLICT(habit_id,log_date) DO UPDATE SET value=excluded.value,
                   recorded_kind=excluded.recorded_kind,recorded_goal=excluded.recorded_goal,recorded_unit=excluded.recorded_unit,
                   revision=habit_logs.revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')""",
                (habit.id, self._day_key(day), value, target['kind'], target['goal'], target['unit']))
            if habit.id == 'scripture':
                self.connection.execute(
                    """INSERT INTO habit_daily_logs(log_date,scripture_done) VALUES(?,?)
                       ON CONFLICT(log_date) DO UPDATE SET scripture_done=excluded.scripture_done,
                       revision=habit_daily_logs.revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')""",
                    (self._day_key(day), int(value >= target['goal'])))

    def target_for_day(self,habit,day):
        row=self.connection.execute('SELECT kind,goal,unit FROM habit_targets WHERE habit_id=? AND effective_date<=? ORDER BY effective_date DESC LIMIT 1',(habit.id,self._day_key(day))).fetchone()
        return dict(row) if row else {'kind':habit.kind,'goal':habit.goal,'unit':habit.unit}

    def month_targets(self,start,end):
        periods={}
        for row in self.connection.execute('SELECT * FROM habit_targets WHERE effective_date<=? ORDER BY effective_date',(self._day_key(end),)):
            periods.setdefault(row['habit_id'],[]).append(dict(row))
        result={}
        for habit in self.list_habits():
            rows=periods.get(habit.id,[]);index=0
            target={'kind':habit.kind,'goal':habit.goal,'unit':habit.unit}
            day=start
            while day<=end:
                while index<len(rows) and rows[index]['effective_date']<=day.isoformat():
                    target={key:rows[index][key] for key in ('kind','goal','unit')}
                    index+=1
                result[habit.id,day]=dict(target)
                if day==end:break
                day+=timedelta(days=1)
        return result

    def month_records(self, start, end):
        records = {(row['habit_id'], date.fromisoformat(row['log_date'])): dict(row)
                   for row in self.connection.execute('SELECT * FROM habit_logs WHERE log_date BETWEEN ? AND ?',
                                                      (self._day_key(start), self._day_key(end)))}
        for row in self.connection.execute('SELECT * FROM habit_daily_logs WHERE log_date BETWEEN ? AND ?',
                                           (self._day_key(start), self._day_key(end))):
            records['study', date.fromisoformat(row['log_date'])] = {
                'value': row['focused_minutes'] + row['break_minutes'], 'recorded_kind': 'study',
                'recorded_goal': 480, 'recorded_unit': 'minutes'}
        return records
