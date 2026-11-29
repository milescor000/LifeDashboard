"""Run with QT_QPA_PLATFORM=offscreen when no desktop is available."""
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QDialog, QLineEdit
from life_dashboard.app import EventDialog, MainWindow, STYLE
from life_dashboard.state import Event


class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        self.window = MainWindow()
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_empty_launch_navigation_and_habit_sync(self):
        w = self.window
        self.assertEqual(w.session.events, [])
        self.assertEqual(w.session.todos, [])
        self.assertEqual(w.view_mode.currentText(), 'Week')
        self.assertEqual(w.pages.count(), 5)
        self.assertIn('No events', w.upcoming.item(0).text())
        for index, nav in enumerate(w.nav):
            nav.click()
            self.assertEqual(w.pages.currentIndex(), index)
        w.log_break()
        w.log_focus()
        for _, progress, balance, scripture in w.habit_views:
            self.assertEqual(progress.value(), 50)
            self.assertIn('+0 min', balance.text())
        w.habit_views[0][3].click()
        self.assertTrue(w.habit_views[1][3].isChecked())
        self.assertTrue(w.session.log(date.today()).scripture)
        for _ in range(10):
            w.log_focus()
        self.assertEqual(w.habit_views[0][1].value(), 480)
        self.assertIn('115%', w.habit_views[0][1].format())

    def test_calendar_form_views_filter_and_upcoming_window(self):
        w = self.window
        clicked_date = w.calendar_table.item(0, 2).data(256)
        with patch.object(w, 'add_event') as add:
            w.calendar_clicked(0, 2)
            add.assert_called_once_with(clicked_date)
        form = EventDialog(date.today(), w)
        self.assertEqual(form.start.date().toPython(), date.today())
        self.assertFalse(form.time.isEnabled())
        form.validate()
        self.assertNotEqual(form.result(), QDialog.DialogCode.Accepted)
        form.title.setText('Prototype event')
        form.validate()
        self.assertEqual(form.result(), QDialog.DialogCode.Accepted)
        w.session.events.extend([
            form.to_event(),
            Event('Last included', date.today() + timedelta(days=6), date.today() + timedelta(days=6)),
            Event('Outside', date.today() + timedelta(days=7), date.today() + timedelta(days=7)),
        ])
        w.refresh()
        self.assertEqual(w.upcoming.count(), 2)
        w.view_mode.setCurrentText('Month')
        self.assertGreaterEqual(w.calendar_table.rowCount(), 4)
        w.move_calendar(1)
        w.move_calendar(-1)
        w.event_filter.setCurrentText('School')
        for row in range(w.calendar_table.rowCount()):
            for col in range(7):
                self.assertNotIn('Prototype event', w.calendar_table.item(row, col).text())
        for name in ('Week', 'Month', 'Year'):
            w.stats_range.setCurrentText(name)
            self.app.processEvents()
            self.assertGreater(w.stats_daily.count(), 0)

    def test_task_moves_from_dashboard_to_calendar_then_disappears(self):
        w = self.window
        entry = QLineEdit('Task one')
        w.add_todo(entry)
        self.assertEqual(entry.text(), '')
        todo = w.session.todos[0]
        w.session.schedule(todo, date.today())
        w.refresh()
        self.assertIn('No undated', w.todo_views[0][0].item(0).text())
        all_tasks = w.todo_views[1][0]
        all_tasks.setCurrentRow(0)
        w.complete_todo(all_tasks)
        self.assertEqual(w.session.events, [])
        self.assertEqual(w.session.todos, [])


if __name__ == '__main__':
    unittest.main()
