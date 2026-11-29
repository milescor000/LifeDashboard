"""Persistent custom habits, correction controls, and additive upgrades."""
from datetime import date, timedelta
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from life_dashboard.calendar_store import MIGRATIONS, SCHEMA_VERSION
from life_dashboard.habit_store import HabitStore


class RefinementStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / 'calendar.sqlite3'
        self.day = date.today()
        self.store = HabitStore(self.path)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_corrections_remove_only_logged_periods_and_recalculate_credit(self):
        with self.assertRaises(ValueError):
            self.store.remove_focus(self.day)
        self.assertEqual(self.store.list_days(), [])
        self.store.log_focus(self.day)
        self.store.log_break(self.day)
        self.store.set_scripture_done(self.day, True)
        self.store.remove_focus(self.day)
        log = self.store.get_day(self.day)
        self.assertEqual((log.focused, log.breaks, log.break_credit, log.credited, log.balance, log.scripture), (0, 10, 0, 10, -10, True))
        with self.assertRaises(ValueError):
            self.store.remove_focus(self.day)
        self.store.remove_break(self.day)
        with self.assertRaises(ValueError):
            self.store.remove_break(self.day)
        self.assertEqual((self.store.get_day(self.day).credited, self.store.get_day(self.day).balance), (0, 0))
        other = HabitStore(self.path)
        try:
            self.store.log_focus(self.day)
            other.remove_focus(self.day)
            with self.assertRaises(ValueError):
                self.store.remove_focus(self.day)
        finally:
            other.close()
        self.assertEqual(self.store.get_day(self.day).focused, 0)

    def test_twenty_slots_duplicate_names_archive_and_restore(self):
        self.assertEqual(len(self.store.list_habits()), 2)
        with self.assertRaises(ValueError):
            self.store.add_habit(' study time ')
        for i in range(18):
            self.store.add_habit(f'Habit {i}')
        with self.assertRaisesRegex(ValueError, '20 habit slots'):
            self.store.add_habit('Too many')
        habit = self.store.list_habits()[2]
        self.store.set_habit_value(habit, self.day, 1)
        self.store.archive_habit(habit)
        self.assertEqual(len(self.store.list_habits()), 19)
        archived = next(h for h in self.store.list_habits(True) if h.id == habit.id)
        self.assertEqual(self.store.habit_value(archived, self.day), 1)
        self.store.add_habit('Replacement')
        with self.assertRaisesRegex(ValueError, '20 habit slots'):
            self.store.archive_habit(archived, False)
        replacement = next(h for h in self.store.list_habits() if h.name == 'Replacement')
        self.store.archive_habit(replacement)
        self.store.archive_habit(archived, False)
        self.assertEqual(len(self.store.list_habits()), 20)
        with self.assertRaises(ValueError):
            self.store.archive_habit(self.store.list_habits()[0])

    def test_definitions_values_and_custom_only_dates_survive_restart_and_edit(self):
        binary = self.store.add_habit('Walk')
        quantity = self.store.add_habit('Read', 'quantity', 20, 'pages')
        self.store.set_habit_value(binary, self.day, 1)
        self.store.set_habit_value(quantity, self.day, 12.5)
        self.store.update_habit(quantity, 'Read books', 30, 'pages')
        self.store.close()
        self.store = HabitStore(self.path)
        saved = {h.id: h for h in self.store.list_habits()}
        self.assertEqual((saved[quantity.id].name, saved[quantity.id].goal), ('Read books', 30))
        self.assertEqual(self.store.habit_value(saved[quantity.id], self.day), 12.5)
        self.assertEqual(self.store.habit_value(saved[binary.id], self.day), 1)
        self.assertEqual([log.day for log in self.store.list_days()], [self.day])
        self.assertEqual(self.store.get_day(self.day).credited, 0)
        for invalid in (-1, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                self.store.set_habit_value(saved[quantity.id], self.day, invalid)
        with self.assertRaises(ValueError):
            self.store.set_habit_value(saved[binary.id], self.day, .5)
        reader = """
from datetime import date
from life_dashboard.habit_store import HabitStore
import sys
s=HabitStore(sys.argv[1])
h=next(h for h in s.list_habits() if h.name=='Read books')
assert s.habit_value(h,date.fromisoformat(sys.argv[2])) == 12.5
s.close()
"""
        result = subprocess.run([sys.executable, '-c', reader, str(self.path), self.day.isoformat()], text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_v4_upgrade_is_additive_and_failure_rolls_back(self):
        self.store.close()
        self.path.unlink()
        with sqlite3.connect(self.path) as connection:
            for version in (1, 2, 3, 4):
                for statement in MIGRATIONS[version]:
                    connection.execute(statement)
            connection.execute("INSERT INTO calendar_events(id,title,category,start_date,end_date,urgency) VALUES('keep','Kept calendar','Homework','2026-11-29','2026-11-29','in_class')")
            connection.execute("INSERT INTO habit_daily_logs(log_date,focused_minutes,break_minutes,scripture_done) VALUES('2026-11-28',100,10,1)")
            connection.execute('PRAGMA user_version=4')
            before_calendar = connection.execute('SELECT * FROM calendar_events').fetchall()
            before_habits = connection.execute('SELECT * FROM habit_daily_logs').fetchall()
        broken = dict(MIGRATIONS)
        broken[5] = (MIGRATIONS[5][0], 'INVALID SQL')
        with patch('life_dashboard.calendar_store.MIGRATIONS', broken):
            with self.assertRaises(sqlite3.Error):
                HabitStore(self.path)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], 4)
            self.assertEqual(connection.execute('SELECT * FROM habit_daily_logs').fetchall(), before_habits)
        self.store = HabitStore(self.path)
        self.assertEqual([tuple(r) for r in self.store.connection.execute('SELECT * FROM calendar_events')], before_calendar)
        self.assertEqual([tuple(r) for r in self.store.connection.execute('SELECT * FROM habit_daily_logs')], before_habits)
        self.assertEqual(self.store.habit_value(self.store.list_habits()[0], date(2026,11,28)), 110)
        self.assertEqual(self.store.habit_value(self.store.list_habits()[1], date(2026,11,28)), 1)
        self.assertTrue(list(self.path.parent.glob(f'calendar.before-v4-to-v{SCHEMA_VERSION}-*.sqlite3')))



if __name__ == '__main__':
    unittest.main()
