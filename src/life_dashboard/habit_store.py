"""Daily habit records in the existing calendar database, with atomic increments."""
from dataclasses import dataclass, field
from datetime import date, datetime
import math
from uuid import uuid4

from .calendar_store import CalendarStore, ConflictError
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
    archived: bool
    created_on: date
    revision: int


MAX_HABITS = 20
BUILTIN_HABITS = ('study', 'scripture')


class HabitStore(CalendarStore):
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
        if habit.kind != 'check':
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

    @staticmethod
    def _definition(row):
        return HabitDefinition(row['id'], row['name'], row['kind'], row['goal'], row['unit'],
                               bool(row['archived']), date.fromisoformat(row['created_on']), row['revision'])

    def list_habits(self, include_archived=False):
        return [self._definition(row) for row in self.connection.execute(
            """SELECT * FROM habit_definitions WHERE archived=0 OR ?
               ORDER BY CASE id WHEN 'study' THEN 0 WHEN 'scripture' THEN 1 ELSE 2 END,created_at,id""",
            (int(include_archived),))]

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

    def add_habit(self, name, kind='check', goal=1, unit=''):
        self._validate_habit(name, kind, goal)
        ident = uuid4().hex
        with self.transaction():
            self._check_slots_and_name(name.strip(), needs_slot=True)
            self.connection.execute(
                'INSERT INTO habit_definitions(id,name,kind,goal,unit,created_on) VALUES(?,?,?,?,?,?)',
                (ident, name.strip(), kind, goal, unit.strip(), date.today().isoformat()))
        return self._habit(ident)

    def update_habit(self, habit, name, goal, unit, kind=None):
        kind = kind or habit.kind
        if habit.id == 'study':
            if kind != 'study' or goal != 480 or unit != 'minutes':
                raise ValueError('Study Time stays linked to focus/break logs with an 8-hour credited goal.')
            if not name.strip():
                raise ValueError('Enter a habit name.')
        else:
            self._validate_habit(name, kind, goal)
        with self.transaction():
            if not habit.archived:
                self._check_slots_and_name(name.strip(), exclude=habit.id)
            result = self.connection.execute(
                """UPDATE habit_definitions SET name=?,kind=?,goal=?,unit=?,revision=revision+1,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND revision=?""",
                (name.strip(), kind, goal, unit.strip(), habit.id, habit.revision))
            if result.rowcount != 1:
                raise ConflictError('This habit changed in another app. Reload before editing it again.')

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

    def archive_habit(self, habit, archived=True):
        if habit.id in BUILTIN_HABITS:
            raise ValueError('The built-in habits cannot be archived.')
        with self.transaction():
            if not archived:
                self._check_slots_and_name(habit.name, exclude=habit.id, needs_slot=habit.archived)
            result = self.connection.execute(
                """UPDATE habit_definitions SET archived=?,revision=revision+1,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND revision=?""",
                (int(archived), habit.id, habit.revision))
            if result.rowcount != 1:
                raise ConflictError('This habit changed in another app. Reload before changing it again.')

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
            if current.archived:
                raise ValueError('Restore this habit before logging it.')
            if day < current.created_on:
                raise ValueError('Tracking starts on the habit creation date.')
            if current.kind == 'check' and value not in (0, 1):
                raise ValueError('A done/not-done value must be 0 or 1.')
            self.connection.execute(
                """INSERT INTO habit_logs(habit_id,log_date,value,recorded_kind,recorded_goal,recorded_unit) VALUES(?,?,?,?,?,?)
                   ON CONFLICT(habit_id,log_date) DO UPDATE SET value=excluded.value,
                   recorded_kind=excluded.recorded_kind,recorded_goal=excluded.recorded_goal,recorded_unit=excluded.recorded_unit,
                   revision=habit_logs.revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')""",
                (habit.id, self._day_key(day), value, current.kind, current.goal, current.unit))
            if habit.id == 'scripture':
                self.connection.execute(
                    """INSERT INTO habit_daily_logs(log_date,scripture_done) VALUES(?,?)
                       ON CONFLICT(log_date) DO UPDATE SET scripture_done=excluded.scripture_done,
                       revision=habit_daily_logs.revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')""",
                    (self._day_key(day), int(value >= current.goal)))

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
