"""Persistent habits share the calendar file; use only disposable databases."""
from datetime import date, timedelta
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from life_dashboard.calendar_store import CalendarEntry, CalendarStore, MIGRATIONS, SCHEMA_VERSION
from life_dashboard.habit_store import HabitStore


class HabitStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.path = Path(self.temporary.name) / 'calendar.sqlite3'
        self.today = date(2026, 11, 29)
        self.opened = []

    def tearDown(self):
        for store in self.opened:
            store.close()
        self.temporary.cleanup()

    def store(self):
        store = HabitStore(self.path)
        self.opened.append(store)
        return store

    def version_three(self):
        with sqlite3.connect(self.path) as connection:
            for version in (1, 2, 3):
                for statement in MIGRATIONS[version]:
                    connection.execute(statement)
            connection.execute("INSERT INTO calendar_events(id,title,category,start_date,end_date,time,urgency) VALUES('keep','Calendar to retain','Weekly','2026-11-29','2026-11-29','09:00','life')")
            connection.execute("INSERT INTO calendar_exclusions VALUES('keep','2026-12-06')")
            connection.execute("INSERT INTO calendar_overrides VALUES('keep','2026-12-13','2026-12-14','10:00')")
            connection.execute('PRAGMA user_version=3')

    def calendar_snapshot(self, connection):
        return {table: [tuple(row) for row in connection.execute(f'SELECT * FROM {table}')]
                for table in ('calendar_events', 'calendar_exclusions', 'calendar_overrides', 'calendar_legacy_entries')}

    def test_upgrade_backs_up_and_preserves_every_calendar_table(self):
        self.version_three()
        with sqlite3.connect(self.path) as connection:
            before = self.calendar_snapshot(connection)
        store = self.store()
        self.assertEqual(self.calendar_snapshot(store.connection), before)
        self.assertEqual(store.list_days(), [])
        self.assertEqual(store.connection.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION)
        backups = list(self.path.parent.glob(f'calendar.before-v3-to-v{SCHEMA_VERSION}-*.sqlite3'))
        self.assertEqual(len(backups), 1)
        with sqlite3.connect(backups[0]) as backup:
            self.assertEqual(backup.execute('PRAGMA user_version').fetchone()[0], 3)
            self.assertEqual(self.calendar_snapshot(backup), before)
        store.log_focus(self.today)
        self.assertEqual(self.calendar_snapshot(store.connection), before)
        store.close()
        self.assertEqual(self.store().get_day(self.today).focused, 50)
        self.assertEqual(len(list(self.path.parent.glob('calendar.before-*.sqlite3'))), 1)

    def test_failed_habit_migration_rolls_back_calendar_and_schema(self):
        self.version_three()
        broken = dict(MIGRATIONS)
        broken[4] = (MIGRATIONS[4][0], 'INVALID MIGRATION SQL')
        with patch('life_dashboard.calendar_store.MIGRATIONS', broken):
            with self.assertRaises(sqlite3.Error):
                HabitStore(self.path)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], 3)
            self.assertEqual(connection.execute('SELECT title FROM calendar_events').fetchone()[0], 'Calendar to retain')
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='habit_daily_logs'").fetchone())
        self.assertEqual(len(list(self.path.parent.glob(f'calendar.before-v3-to-v{SCHEMA_VERSION}-*.sqlite3'))), 1)

    def test_logged_time_credit_daily_reset_and_history(self):
        store = self.store()
        yesterday = self.today - timedelta(days=1)
        store.log_break(yesterday)
        self.assertEqual(store.get_day(yesterday).balance, -10)
        for _ in range(8):
            store.log_focus(self.today)
        day = store.get_day(self.today)
        self.assertEqual((day.focused, day.breaks, day.credited, day.break_credit, day.balance), (400, 0, 400, 80, 80))
        for _ in range(8):
            store.log_break(self.today)
        store.set_scripture_done(self.today, True)
        day = store.get_day(self.today)
        self.assertEqual((day.focused, day.breaks, day.credited, day.balance, day.scripture), (400, 80, 480, 0, True))
        tomorrow = store.get_day(self.today + timedelta(days=1))
        self.assertEqual((tomorrow.credited, tomorrow.balance, tomorrow.scripture), (0, 0, False))
        self.assertEqual([day.day for day in store.list_days()], [self.today, yesterday])
        self.assertEqual(store.get_day(yesterday).balance, -10)
        store.set_scripture_done(self.today, False)
        self.assertEqual(store.get_day(self.today).credited, 480)

    def test_two_instances_increment_without_losing_other_fields(self):
        first, second = self.store(), self.store()
        first.set_scripture_done(self.today, True)
        first.log_focus(self.today)
        second.log_focus(self.today)
        first.log_break(self.today)
        second.log_break(self.today)
        saved = first.get_day(self.today)
        self.assertEqual((saved.focused, saved.breaks, saved.balance, saved.scripture), (100, 20, 0, True))
        self.assertEqual(saved.revision, 5)

    def test_calendar_only_store_can_reopen_habit_database_without_changing_logs(self):
        habits = self.store()
        habits.log_focus(self.today)
        calendar = CalendarStore(self.path)
        try:
            entry = CalendarEntry('Separate calendar entry', self.today, self.today)
            calendar.save(entry)
            entry.title = 'Edited calendar entry'
            calendar.save(entry)
            calendar.delete(entry)
            self.assertEqual(habits.get_day(self.today).focused, 50)
        finally:
            calendar.close()

    def test_new_process_can_reopen_calendar_and_habits(self):
        writer = '''
from datetime import date
from life_dashboard.habit_store import HabitStore
from life_dashboard.calendar_store import CalendarEntry
import sys
s = HabitStore(sys.argv[1])
day = date(2026, 11, 29)
s.save(CalendarEntry('Restart entry', day, day, 'Homework'))
s.log_focus(day)
s.log_break(day)
s.set_scripture_done(day, True)
s.close()
'''
        reader = '''
from datetime import date
from life_dashboard.habit_store import HabitStore
import sys
s = HabitStore(sys.argv[1])
log = s.get_day(date(2026, 11, 29))
assert (log.focused, log.breaks, log.credited, log.balance, log.scripture) == (50, 10, 60, 0, True)
assert s.list_entries()[0].title == 'Restart entry'
s.close()
'''
        for script in (writer, reader):
            result = subprocess.run([sys.executable, '-c', script, str(self.path)], capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
