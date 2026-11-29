"""Current Qt interface checks. Use QT_QPA_PLATFORM=offscreen without a desktop."""
import unittest
from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QCheckBox, QLineEdit
from life_dashboard.app import EventDialog, MainWindow, STYLE
from life_dashboard.calendar_ui import EventLabel
from life_dashboard.state import Event, Occurrence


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
        for dialog in list(self.window.day_dialogs):
            dialog.close()
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_empty_launch_and_navigation(self):
        w = self.window
        self.assertEqual((w.session.events, w.session.todos, w.session.quotes, w.session.projects), ([], [], [], []))
        self.assertEqual(w.view_mode.currentText(), 'Week')
        self.assertEqual(w.pages.count(), 7)
        self.assertIn('No quotes yet', w.daily_quote.text())
        for index, nav in enumerate(w.nav):
            nav.click()
            self.assertEqual(w.pages.currentIndex(), index)

    def test_focus_and_logged_break_both_update_goal(self):
        w = self.window
        for _ in range(8):
            w.log_focus()
        self.app.processEvents()
        self.assertEqual(w.study_progress.value(), 400)
        for _ in range(8):
            w.log_break()
        self.app.processEvents()
        self.assertEqual(w.study_progress.value(), 480)
        self.assertIn('8h 00m credited', w.study_total.text())
        self.assertIn('Focus: 400 min', w.study_breakdown.text())
        self.assertIn('Logged breaks: 80 min', w.study_breakdown.text())
        self.assertIn('earned: 80 min', w.study_breakdown.text())
        self.assertIn('+0 min', w.break_balance.text())
        self.assertIn('100%', w.study_progress.format())

    def test_calendar_labels_omit_unselected_time(self):
        today = date.today()
        event = Event('Read chapter', today, today)
        occurrence = Occurrence(event, today, today)
        no_time = EventLabel(occurrence, lambda: None)
        self.assertEqual(no_time.text(), 'Read chapter')
        self.assertNotIn('all day', no_time.toolTip().lower())
        event.time = '14:30'
        with_time = EventLabel(occurrence, lambda: None)
        self.assertEqual(with_time.text(), '2:30 PM\nRead chapter')
        form = EventDialog(today, self.window)
        self.assertEqual(form.start.date().toPython(), today)
        form.title.setText('New event')
        form.validate()
        self.window.session.events.append(form.to_event())
        self.window.refresh()
        self.window.view_mode.setCurrentText('Month')
        self.window.open_day(today)
        self.app.processEvents()
        self.assertEqual(len(self.window.day_dialogs), 1)
        self.assertTrue(self.window.day_dialogs[0].findChildren(QCheckBox))
        form.deleteLater()

    def test_habit_grid_week_month_and_year(self):
        w = self.window
        yesterday = date.today() - timedelta(days=1)
        w.session.log(yesterday).scripture = True
        w.session.add_habit('New habit')
        w.refresh()
        self.assertEqual(w.habit_grid.columnCount(), 7)
        self.assertEqual(w.habit_grid.rowCount(), 3)
        w.stats_range.setCurrentText('Month')
        self.assertGreaterEqual(w.habit_grid.columnCount(), 28)
        column = date.today().day - 1
        self.assertEqual(w.habit_grid.item(0, column).data(Qt.ItemDataRole.UserRole), 'pending')
        if column > 0:
            self.assertEqual(w.habit_grid.item(2, column - 1).data(Qt.ItemDataRole.UserRole), 'not_scheduled')
        w.stats_range.setCurrentText('Year')
        self.assertTrue(w.habit_grid.isHidden())
        w.stats_range.setCurrentText('Week')
        self.assertFalse(w.habit_grid.isHidden())

    def test_quotes_and_project_steps_flow_to_dashboard(self):
        w = self.window
        w.quote_text.setPlainText('Begin with one small step.')
        w.quote_author.setText('A reminder')
        w.add_quote()
        w.project_entry.setText('Build dashboard')
        w.add_project()
        self.app.processEvents()
        project = w.session.projects[0]
        entry = QLineEdit('Try the calendar')
        w.add_project_step(project, entry)
        self.app.processEvents()
        self.assertIn('Begin with one small step.', w.daily_quote.text())
        self.assertEqual(len(w.session.active_project_steps()), 1)
        self.assertEqual(len(w.dashboard_steps.parentWidget().findChildren(QCheckBox)), 1)
        w.set_project_active(project, False)
        self.app.processEvents()
        self.assertEqual(w.session.active_project_steps(), [])
        self.assertFalse(project.steps[0].done)
        w.set_project_active(project, True)
        self.app.processEvents()
        w.set_step_done(project.steps[0], True)
        self.app.processEvents()
        self.assertEqual(w.session.active_project_steps(), [])
        self.assertTrue(project.steps[0].done)
        w.delete_quote(w.session.quotes[0])
        self.app.processEvents()
        self.assertIn('No quotes yet', w.daily_quote.text())


if __name__ == '__main__':
    unittest.main()
