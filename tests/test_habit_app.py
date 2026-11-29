"""Three-section UI and restart flows with disposable SQLite storage."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QDate, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from life_dashboard.calendar_store import CalendarEntry
from life_dashboard.calendar_ui import EventLabel
from life_dashboard.habit_app import HabitWindow, STYLE
from life_dashboard.habit_store import HabitStore


class HabitAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.app.setStyleSheet(STYLE)
        self.temporary = TemporaryDirectory()
        self.path = Path(self.temporary.name) / 'calendar.sqlite3'
        self.store = HabitStore(self.path)
        self.window = HabitWindow(self.store)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.store.close()
        self.temporary.cleanup()

    def week_titles(self, board):
        return [event.occurrence.title for column in range(7)
                for event in board.grid.itemAtPosition(1, column).widget().findChildren(EventLabel)]

    def test_exact_three_sections_empty_calendar_and_clickable_cards(self):
        w = self.window
        self.assertEqual([nav.text() for nav in w.nav], ['Dashboard', 'Calendar', 'Habits'])
        self.assertEqual(w.pages.count(), 3)
        self.assertEqual(w.calendar.view_mode.currentText(), 'Week')
        self.assertEqual(w.store.list_entries(), [])
        self.assertEqual(w.store.list_days(), [])
        self.assertEqual(self.week_titles(w.this_week_board), [])
        for card in (w.study_card, w.balance_card, w.scripture_card):
            w.navigate(0)
            QTest.mouseClick(card, Qt.MouseButton.LeftButton)
            self.assertEqual(w.pages.currentIndex(), 2)
        w.navigate(0)
        QTest.mouseClick(w.this_week_open, Qt.MouseButton.LeftButton)
        self.assertEqual(w.pages.currentIndex(), 1)
        w.navigate(0)
        QTest.mouseClick(w.next_week_open, Qt.MouseButton.LeftButton)
        self.assertEqual(w.pages.currentIndex(), 1)

    def test_manual_logs_scripture_history_and_window_restart(self):
        w = self.window
        today, yesterday = date.today(), date.today() - timedelta(days=1)
        w.calendar.save_entry(CalendarEntry('Calendar survives restart', today, today, 'Homework'))
        w.open_today_habits()
        for _ in range(8):
            w.habits.focus_button.click()
            w.habits.break_button.click()
        w.habits.scripture.click()
        self.assertEqual(w.study_progress.value(), 480)
        self.assertIn('8h 00m', w.credited_value.text())
        self.assertTrue(w.dashboard_scripture.isChecked())
        w.habits.set_date(yesterday)
        self.assertEqual(w.habits.current_log.balance, 0)
        w.habits.break_button.click()
        self.assertEqual(w.habits.current_log.balance, -10)
        self.assertEqual(w.today_log.balance, 0)
        self.assertEqual(w.habits.history.rowCount(), 2)
        self.assertIn('Calendar survives restart', self.week_titles(w.this_week_board))
        w.close()
        w.deleteLater()
        self.app.processEvents()
        self.store.close()
        self.store = HabitStore(self.path)
        self.window = HabitWindow(self.store)
        self.window.show()
        self.app.processEvents()
        self.assertEqual(self.window.study_progress.value(), 480)
        self.assertTrue(self.window.dashboard_scripture.isChecked())
        self.assertEqual(self.window.calendar.session.events[0].title, 'Calendar survives restart')
        self.window.habits.set_date(yesterday)
        self.assertEqual(self.window.habits.current_log.balance, -10)
        self.assertEqual(self.window.habits.history.rowCount(), 2)

    def test_dashboard_check_in_and_calendar_changes_stay_in_sync(self):
        w = self.window
        today = date.today()
        w.dashboard_scripture.click()
        self.assertTrue(w.habits.scripture.isChecked())
        self.assertTrue(w.store.get_day(today).scripture)
        w.calendar.save_entry(CalendarEntry('Upcoming', today, today))
        self.assertIn('Upcoming', self.week_titles(w.this_week_board))
        occurrence = w.calendar.session.occurrences_on(today)[0]
        w.calendar.delete_occurrence(occurrence, confirm=False)
        self.assertEqual(self.week_titles(w.this_week_board), [])
        self.assertTrue(w.store.get_day(today).scripture)

    def test_failed_save_restores_checkbox_and_does_not_touch_calendar(self):
        w = self.window
        w.calendar.save_entry(CalendarEntry('Kept calendar', date.today(), date.today()))
        self.store.connection.execute("CREATE TRIGGER reject_habit BEFORE INSERT ON habit_daily_logs BEGIN SELECT RAISE(ABORT, 'simulated failure'); END")
        with patch('life_dashboard.habit_app.QMessageBox.critical') as error:
            w.dashboard_scripture.click()
            error.assert_called_once()
        self.assertFalse(w.dashboard_scripture.isChecked())
        self.assertEqual(self.store.list_days(), [])
        self.assertEqual(self.store.list_entries()[0].title, 'Kept calendar')

    def test_midnight_uses_new_daily_record_without_carrying_balance(self):
        w = self.window
        previous = date.today() - timedelta(days=1)
        self.store.log_break(previous)
        w.today = previous
        w.habits.set_date(previous)
        w.check_day()
        self.assertEqual(w.habits.day(), date.today())
        self.assertEqual(w.today_log.balance, 0)
        self.assertEqual(self.store.get_day(previous).balance, -10)
        self.assertFalse(w.habits.scripture.isChecked())


if __name__ == '__main__':
    unittest.main()
