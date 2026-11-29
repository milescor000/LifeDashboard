"""Three-section UI, monthly editing, and restart with disposable storage."""
import calendar
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QLabel, QMessageBox, QPushButton, QScrollArea
from life_dashboard.calendar_store import CalendarEntry
from life_dashboard.calendar_ui import EventLabel
from life_dashboard.habit_app import HabitWindow, STYLE
from life_dashboard.habit_management import HabitEditor
from life_dashboard.habit_store import HabitStore
from life_dashboard.state import period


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
        self.window.resize(1180, 760)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.store.close()
        self.temporary.cleanup()

    def week_labels(self):
        return [event for column in range(7)
                for event in self.window.week_board.grid.itemAtPosition(1, column).widget().findChildren(EventLabel)]

    def row(self, ident):
        return next(i for i,h in enumerate(self.window.habits.habits) if h.id == ident)

    def test_three_sections_combined_widget_and_no_dashboard_scrollbar(self):
        w = self.window
        self.assertEqual([nav.text() for nav in w.nav], ['Dashboard', 'Calendar', 'Habits'])
        self.assertEqual(w.pages.count(), 3)
        self.assertEqual(w.calendar.view_mode.currentText(), 'Week')
        self.assertEqual(w.store.list_entries(), [])
        self.assertEqual(w.store.list_days(), [])
        self.assertEqual(self.week_labels(), [])
        self.assertEqual(w.pages.widget(0).findChildren(QScrollArea), [])
        self.assertFalse(any('Scripture' in item.text() for item in w.pages.widget(0).findChildren(QLabel)))
        self.assertFalse(w.previous_week.isEnabled())
        self.assertTrue(w.next_week.isEnabled())
        for column in range(7):
            cell = w.week_board.grid.itemAtPosition(1, column).widget()
            self.assertTrue(cell.isVisible())
            self.assertLessEqual(cell.mapTo(w, cell.rect().bottomRight()).y(), w.height())

    def test_current_next_week_boundaries_and_crowded_day_open(self):
        w = self.window
        start, end = period(date.today(), 'Week')
        for title, day, category in [('Prior', start-timedelta(days=1), 'Homework'),
                                      ('Sunday', start, 'ExamProject'), ('Saturday', end, 'Homework'),
                                      ('Next Sunday', start+timedelta(days=7), 'One-time'),
                                      ('Next Saturday', start+timedelta(days=13), 'To-do'),
                                      ('After', start+timedelta(days=14), 'Homework')]:
            w.calendar.save_entry(CalendarEntry(title, day, day, category))
        self.assertEqual({e.text() for e in self.week_labels()}, {'Sunday','Saturday'})
        self.assertIn('#ff7878', next(e for e in self.week_labels() if e.text() == 'Sunday').styleSheet())
        self.assertEqual([w.week_board.grid.itemAtPosition(1,c).widget().day.weekday() for c in range(7)], [6,0,1,2,3,4,5])
        w.next_week.click()
        self.assertFalse(w.next_week.isEnabled())
        self.assertEqual({e.text() for e in self.week_labels()}, {'Next Sunday','Next Saturday'})
        w.open_displayed_week()
        self.assertEqual((w.pages.currentIndex(),w.calendar.anchor), (1,start+timedelta(days=7)))
        w.navigate(0)
        w.previous_week.click()
        for i in range(5):
            w.calendar.save_entry(CalendarEntry(f'Crowded {i}', start, start,'Homework'))
        self.app.processEvents()
        first = w.week_board.grid.itemAtPosition(1,0).widget()
        self.assertEqual(len(first.findChildren(EventLabel)), 3)
        more = next(b for b in first.findChildren(QPushButton) if 'more' in b.text())
        self.assertIn('+3',more.text())
        with patch.object(w.calendar,'open_event_day') as open_day:
            more.click()
            open_day.assert_called_once_with(start)
        self.assertEqual(w.pages.currentIndex(),1)

    def test_linked_study_logs_scripture_toggle_and_restart(self):
        w = self.window
        today = date.today()
        w.calendar.save_entry(CalendarEntry('Calendar survives restart', today, today,'Homework'))
        for _ in range(8):
            w.study.focus_button.click()
            w.study.break_button.click()
        self.assertEqual(w.study.progress.value(),480)
        self.assertIn('Credited time: 8h 00m',w.study.details.text())
        w.navigate(2)
        panel = w.habits
        self.assertEqual(panel.grid.item(self.row('study'),today.day-1).text(),'8 h\n✓')
        panel.cell_clicked(self.row('scripture'),today.day-1)
        self.assertTrue(self.store.get_day(today).scripture)
        panel.cell_clicked(self.row('scripture'),today.day-1)
        self.assertFalse(self.store.get_day(today).scripture)
        panel.cell_clicked(self.row('scripture'),today.day-1)
        # A real modal study editor uses the same combined widget for this date.
        def undo_break():
            dialog = panel.study_dialogs[-1]
            dialog.study.remove_break_button.click()
            self.assertEqual(dialog.study.progress.value(),470)
            dialog.accept()
        QTimer.singleShot(0,undo_break)
        panel.cell_clicked(self.row('study'),today.day-1)
        self.assertEqual(w.study.progress.value(),470)
        w.close(); w.deleteLater(); self.app.processEvents(); self.store.close()
        self.store = HabitStore(self.path)
        self.window = HabitWindow(self.store); self.window.show(); self.app.processEvents()
        self.assertEqual(self.window.study.progress.value(),470)
        self.assertIn('✓',self.window.habits.grid.item(self.row('scripture'),today.day-1).text())
        self.assertEqual(self.window.calendar.session.events[0].title,'Calendar survives restart')

    def test_numeric_cell_editor_and_type_dropdown_preserve_values(self):
        w = self.window
        w.navigate(2)
        panel = w.habits
        editor = HabitEditor(panel)
        self.assertEqual([editor.kind.itemText(i) for i in range(editor.kind.count())], ['Done / not done','Numeric'])
        editor.name.setText('Sleep'); editor.kind.setCurrentIndex(1)
        editor.goal.setValue(8); editor.unit.setText('hours'); editor.save()
        editor.deleteLater(); self.app.processEvents()
        habit = next(h for h in self.store.list_habits() if h.name == 'Sleep')
        item = panel.grid.item(self.row(habit.id),date.today().day-1)
        panel.grid.scrollToItem(item); panel.grid.setCurrentItem(item); panel.grid.editItem(item)
        self.app.processEvents()
        spin = panel.grid.findChild(QDoubleSpinBox)
        self.assertIsNotNone(spin)
        spin.setValue(8.5)
        QTest.keyClick(spin,Qt.Key.Key_Return)
        self.app.processEvents(); self.app.processEvents()
        self.assertEqual(self.store.habit_value(habit,date.today()),8.5)
        self.assertEqual(panel.grid.item(self.row(habit.id),date.today().day-1).text(),'8.5\n✓')
        changed = HabitEditor(panel,habit)
        self.assertTrue(changed.kind.isEnabled())
        changed.kind.setCurrentIndex(0); changed.save(); changed.deleteLater()
        self.assertEqual(self.store.habit_value(habit,date.today()),8.5)
        self.assertEqual(panel.grid.item(self.row(habit.id),date.today().day-1).text(),'8.5\n✓')
        panel.cell_clicked(self.row(habit.id),date.today().day-1)
        self.assertEqual(self.store.habit_value(habit,date.today()),0)

    def test_twenty_habit_limit_visible_in_monthly_grid(self):
        panel = self.window.habits
        for i in range(18):
            self.store.add_habit(f'Habit {i}')
        panel.refresh()
        self.assertEqual(panel.grid.rowCount(),20)
        self.assertIn('20 of 20',panel.count.text())
        self.assertFalse(panel.add_button.isEnabled())
        self.assertIn('All 20 slots',panel.limit_message.text())

    def test_month_dates_blank_before_creation_and_automatic_rollover(self):
        panel = self.window.habits
        today = date.today()
        self.assertEqual(panel.anchor,today.replace(day=1))
        self.assertEqual(panel.grid.columnCount(),calendar.monthrange(today.year,today.month)[1])
        self.assertEqual(panel.grid.item(self.row('study'),0).text(),'' if today.day>1 else '0 h\n○')
        self.assertEqual(panel.missed_count,0)
        self.assertEqual(panel.grid.verticalHeader().width(),210)
        panel.move_month(-1)
        self.assertEqual(panel.missed_count,0)
        self.assertTrue(all(panel.grid.item(r,c).text()=='' for r in range(2) for c in range(panel.grid.columnCount())))
        # February in a leap year includes every day, with headers anchored to dates.
        panel.anchor = date(2024,2,1); panel.refresh()
        self.assertEqual(panel.grid.columnCount(),29)
        self.assertIn('29',panel.grid.horizontalHeaderItem(28).text())
        next_month = (today.replace(day=28)+timedelta(days=4)).replace(day=1)
        panel.follow_month(next_month)
        self.assertEqual(panel.anchor,next_month)
        panel.refresh()
        panel.move_month(-1)
        panel.follow_month(next_month)  # Historical navigation persists within a month.
        self.assertNotEqual(panel.anchor,next_month)

    def test_missed_and_met_days_exclude_days_before_creation(self):
        panel = self.window.habits
        # Use a complete past month so future days cannot affect the counts.
        anchor = (date.today().replace(day=1)-timedelta(days=1)).replace(day=1)
        habit = self.store.add_habit('Read', 'quantity', 20, 'pages')
        self.store.connection.execute('UPDATE habit_definitions SET created_on=? WHERE id=?',
                                      ((anchor+timedelta(days=3)).isoformat(),habit.id))
        current = next(h for h in self.store.list_habits() if h.id==habit.id)
        self.store.set_habit_value(current,anchor+timedelta(days=4),25)
        panel.anchor = anchor
        panel.refresh()
        row = self.row(habit.id)
        self.assertEqual([panel.grid.item(row,c).text() for c in range(3)],['','',''])
        self.assertEqual(panel.grid.item(row,3).text(),'0\n×')
        self.assertEqual(panel.grid.item(row,4).text(),'25\n✓')
        self.assertEqual(panel.missed_count,panel.grid.columnCount()-4)

    def test_confirmed_delete_removes_logs_but_cancel_preserves_them(self):
        w = self.window
        habit = self.store.add_habit('Walk')
        self.store.set_habit_value(habit,date.today(),1)
        w.navigate(2); panel = w.habits
        panel.grid.setCurrentCell(self.row(habit.id),date.today().day-1)
        with patch('life_dashboard.habit_management.QMessageBox.question',return_value=QMessageBox.StandardButton.No):
            panel.delete_selected()
        self.assertEqual(self.store.habit_value(habit,date.today()),1)
        with patch('life_dashboard.habit_management.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):
            panel.delete_selected()
        self.assertNotIn(habit.id,[h.id for h in self.store.list_habits(True)])
        self.assertEqual(self.store.connection.execute('SELECT count(*) FROM habit_logs WHERE habit_id=?',(habit.id,)).fetchone()[0],0)

    def test_failed_save_shows_error_and_preserves_calendar_and_grid(self):
        w = self.window
        w.calendar.save_entry(CalendarEntry('Kept calendar',date.today(),date.today()))
        self.store.connection.execute("CREATE TRIGGER reject_habit BEFORE INSERT ON habit_logs BEGIN SELECT RAISE(ABORT, 'simulated failure'); END")
        with patch('life_dashboard.habit_app.QMessageBox.critical') as error:
            w.habits.cell_clicked(self.row('scripture'),date.today().day-1)
            error.assert_called_once()
        self.assertEqual(self.store.list_days(),[])
        self.assertIn('○',w.habits.grid.item(self.row('scripture'),date.today().day-1).text())
        self.assertEqual(self.store.list_entries()[0].title,'Kept calendar')

    def test_midnight_refresh_uses_new_record_and_resets_week_on_sunday(self):
        w = self.window
        previous = date.today()-timedelta(days=7)
        self.store.log_break(previous)
        w.today = previous
        w.week_index = 1
        w.check_day()
        self.assertEqual(w.week_index,0)
        self.assertEqual(w.today_log.balance,0)
        self.assertEqual(self.store.get_day(previous).balance,-10)


if __name__ == '__main__':
    unittest.main()
