"""Persistent custom habits, correction controls, and two Dashboard schedules."""
from datetime import date, timedelta
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QCheckBox, QDoubleSpinBox, QGroupBox, QPushButton
from life_dashboard.calendar_store import CalendarEntry, MIGRATIONS
from life_dashboard.calendar_ui import EventLabel
from life_dashboard.habit_app import HabitWindow, STYLE
from life_dashboard.habit_management import HabitEditor
from life_dashboard.habit_store import HabitStore
from life_dashboard.state import period


class RefinementStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / 'calendar.sqlite3'
        self.day = date(2026, 11, 29)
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
assert s.habit_value(h,date(2026,11,29)) == 12.5
s.close()
"""
        result = subprocess.run([sys.executable, '-c', reader, str(self.path)], text=True, capture_output=True, timeout=15)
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
        self.assertTrue(list(self.path.parent.glob('calendar.before-v4-to-v5-*.sqlite3')))


class RefinementInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.app.setStyleSheet(STYLE)
        self.temp = TemporaryDirectory()
        self.store = HabitStore(Path(self.temp.name) / 'calendar.sqlite3')
        self.window = HabitWindow(self.store)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.store.close()
        self.temp.cleanup()

    def test_dashboard_logging_and_corrections_sync_with_habits(self):
        w = self.window
        self.assertFalse(w.dashboard_remove_focus.isEnabled())
        self.assertFalse(w.dashboard_remove_break.isEnabled())
        w.dashboard_focus.click()
        self.assertEqual(w.today_log.focused, 50)
        self.assertTrue(w.dashboard_remove_focus.isEnabled())
        w.dashboard_break.click()
        self.assertEqual(w.study_progress.value(), 60)
        w.dashboard_remove_focus.click()
        self.assertEqual((w.today_log.credited, w.today_log.balance), (10, -10))
        self.assertIn('Removed one', w.statusBar().currentMessage())
        self.assertFalse(w.habits.remove_focus_button.isEnabled())
        w.habits.remove_break_button.click()
        self.assertEqual(w.study_progress.value(), 0)
        self.assertFalse(w.dashboard_remove_break.isEnabled())

    def test_custom_habit_editor_quantity_save_history_and_limit_message(self):
        w = self.window
        w.navigate(2)
        management = w.habits.management
        self.assertIn('2 of 20', management.count.text())
        editor = HabitEditor(management)
        editor.name.setText('Read')
        editor.kind.setCurrentIndex(editor.kind.findData('quantity'))
        editor.goal.setValue(20)
        editor.unit.setText('pages')
        editor.save()
        self.app.processEvents()
        habit = next(h for h in self.store.list_habits() if h.name == 'Read')
        box = next(b for b in management.findChildren(QGroupBox) if b.property('habit_id') == habit.id and not b.isHidden())
        box.findChild(QDoubleSpinBox).setValue(12)
        next(b for b in box.findChildren(QPushButton) if b.text() == 'Save total').click()
        self.assertEqual(self.store.habit_value(habit, date.today()), 12)
        self.assertEqual(w.habits.history.rowCount(), 1)
        for i in range(17):
            self.store.add_habit(f'Extra {i}')
        management.refresh()
        self.assertIn('20 of 20', management.count.text())
        self.assertFalse(management.add_button.isEnabled())
        self.assertIn('All 20', management.limit_message.text())
        editor.deleteLater()

    def test_separate_sunday_saturday_schedules_and_boundary_dates(self):
        w = self.window
        start, end = period(date.today(), 'Week')
        entries = [
            ('Prior week', start-timedelta(days=1), 'Homework'),
            ('This Sunday', start, 'ExamProject'),
            ('This Saturday', end, 'Homework'),
            ('Next Sunday', start+timedelta(days=7), 'Weekly'),
            ('Next Saturday', start+timedelta(days=13), 'To-do'),
            ('Outside both', start+timedelta(days=14), 'Homework'),
        ]
        for title, day, kind in entries:
            w.calendar.save_entry(CalendarEntry(title, day, day, kind))
        def events(board):
            return [e for column in range(7) for e in board.grid.itemAtPosition(1,column).widget().findChildren(EventLabel)]
        first, second = events(w.this_week_board), events(w.next_week_board)
        self.assertEqual({e.occurrence.title for e in first}, {'This Sunday','This Saturday'})
        self.assertEqual({e.occurrence.title for e in second}, {'Next Sunday','Next Saturday'})
        self.assertEqual([w.this_week_board.grid.itemAtPosition(1,c).widget().day.weekday() for c in range(7)], [6,0,1,2,3,4,5])
        self.assertTrue(all(e.text() == e.occurrence.title for e in first+second))
        self.assertIn('#ff7878', first[0].styleSheet())
        w.next_week_open.click()
        self.assertEqual(w.pages.currentIndex(), 1)
        self.assertEqual(w.calendar.anchor, start+timedelta(days=7))
        self.assertEqual(w.calendar.view_mode.currentText(), 'Week')


if __name__ == '__main__':
    unittest.main()
