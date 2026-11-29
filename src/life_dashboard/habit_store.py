"""Daily habit records in the existing calendar database, with atomic increments."""
from dataclasses import dataclass, field
from datetime import date, datetime

from .calendar_store import CalendarStore
from .state import DailyLog


@dataclass
class DailyHabitLog(DailyLog):
    day: date = field(default_factory=date.today)
    revision: int = 0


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
        return [self._from_row(row) for row in self.connection.execute('SELECT * FROM habit_daily_logs ORDER BY log_date DESC')]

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
        with self.transaction():
            self.connection.execute(
                """INSERT INTO habit_daily_logs(log_date,scripture_done) VALUES(?,?)
                   ON CONFLICT(log_date) DO UPDATE SET
                   scripture_done=excluded.scripture_done,
                   revision=habit_daily_logs.revision+1,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')""", (self._day_key(day), int(done)))
