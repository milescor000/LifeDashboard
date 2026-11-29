"""Calendar-only UI checks with disposable SQLite data."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QCheckBox, QPushButton

from life_dashboard.calendar_app import CalendarWindow, EntryEditor, STYLE
from life_dashboard.calendar_store import CalendarData, CalendarEntry, CalendarStore
from life_dashboard.calendar_ui import DayCell, EventLabel


class CalendarAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.app.setStyleSheet(STYLE)
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / 'calendar.sqlite3'
        self.store = CalendarStore(self.path)
        self.window = CalendarWindow(self.store)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.store.close()
        self.temp.cleanup()

    def test_empty_week_only_calendar_and_date_click_opens_new_entry(self):
        window = self.window
        self.assertEqual(window.session.events, [])
        self.assertEqual(window.view_mode.currentText(), 'Week')
        self.assertEqual(window.event_filter.currentText(), 'All')
        self.assertFalse(hasattr(window, 'pages'))
        cells = [window.calendar_board.grid.itemAtPosition(1, i).widget() for i in range(7)]
        self.assertEqual([cell.day.weekday() for cell in cells], [6, 0, 1, 2, 3, 4, 5])
        with patch('life_dashboard.calendar_app.EntryEditor') as editor:
            cells[2].findChild(QPushButton).click()
            editor.assert_called_once_with(window, cells[2].day)
            editor.return_value.exec.assert_called_once()
        window.view_mode.setCurrentText('Month')
        target = window.calendar_board.grid.itemAtPosition(1, 0).widget()
        with patch('life_dashboard.calendar_app.EntryEditor') as editor:
            target.findChild(QPushButton).click()
            editor.assert_called_once_with(window, target.day)

    def test_create_edit_delete_and_reopen(self):
        today = date.today()
        editor = EntryEditor(self.window, today)
        self.assertEqual(editor.start.date().toPython(), today)
        editor.title.setText('<Read chapter>')
        editor.kind.setCurrentIndex(editor.kind.findData('ExamProject'))
        self.assertFalse(editor.form.isRowVisible(editor.end))
        editor.save()
        self.app.processEvents()
        entries = self.store.list_entries()
        self.assertEqual(len(entries), 1)
        data = CalendarData(entries)
        self.assertEqual(len(data.occurrences_on(today + timedelta(days=1))), 0)
        occurrence = data.occurrences_on(today)[0]
        title_label = EventLabel(occurrence, lambda: None)
        self.assertEqual(title_label.text(), '<Read chapter>')
        self.assertNotIn('all day', title_label.toolTip().lower())
        edit = EntryEditor(self.window, today, occurrence)
        edit.title.setText('Updated exam')
        edit.timed.setChecked(True)
        edit.save()
        reopened = CalendarStore(self.path)
        try:
            saved = reopened.list_entries()[0]
            self.assertEqual((saved.title, saved.time), ('Updated exam', '09:00'))
        finally:
            reopened.close()
        current = self.window.session.occurrences_on(today)[0]
        with patch('life_dashboard.calendar_app.QMessageBox.question', return_value=16384):
            self.assertTrue(self.window.delete_occurrence(current))
        self.assertEqual(self.store.list_entries(), [])
        editor.deleteLater()
        edit.deleteLater()

    def test_recurring_edit_move_and_completion_are_persistent(self):
        today = date.today()
        entry = CalendarEntry('Weekly title', today, today, 'Weekly', '10:00')
        self.window.save_entry(entry)
        occurrence = self.window.session.occurrences_on(today)[0]
        editor = EntryEditor(self.window, today, occurrence)
        self.assertFalse(editor.kind.isEnabled())
        editor.title.setText('Series title')
        editor.start.setDate(editor.start.date().addDays(1))
        editor.timed.setChecked(False)
        editor.save()
        moved = self.window.session.occurrences_on(today + timedelta(days=1))[0]
        self.assertEqual((moved.title, moved.time), ('Series title', ''))
        self.assertEqual(self.window.session.occurrences_on(today), [])
        later = self.window.session.occurrences_on(today + timedelta(days=7))[0]
        self.assertEqual((later.title, later.time), ('Series title', '10:00'))
        self.window.complete_event(moved)
        self.app.processEvents()
        reopened = CalendarStore(self.path)
        try:
            data = CalendarData(reopened.list_entries())
            self.assertEqual(data.occurrences_on(today + timedelta(days=1)), [])
            self.assertEqual(len(data.occurrences_on(today + timedelta(days=7))), 1)
        finally:
            reopened.close()
        editor.deleteLater()

    def test_month_markers_open_day_list_and_filters_apply(self):
        today = date.today()
        for kind in ('Homework', 'Weekly', 'To-do'):
            self.window.save_entry(CalendarEntry(kind, today, today, kind))
        self.window.view_mode.setCurrentText('Month')
        self.app.processEvents()
        cell = next(widget for widget in self.window.calendar_board.findChildren(DayCell)
                    if widget.day == today and not widget.isHidden())
        markers = cell.findChildren(EventLabel)
        self.assertEqual(len(markers), 3)
        markers[0].on_click()
        self.app.processEvents()
        self.assertEqual(len(self.window.day_dialogs), 1)
        self.assertEqual(len(self.window.day_dialogs[0].findChildren(QCheckBox)), 3)
        self.window.event_filter.setCurrentText('School')
        self.app.processEvents()
        self.assertEqual({o.kind for o in self.window.session.occurrences_on(today, 'School')}, {'Homework'})

    def test_write_failure_is_visible_and_does_not_change_displayed_data(self):
        today = date.today()
        entry = CalendarEntry('Kept', today, today)
        self.window.save_entry(entry)
        self.store.connection.execute("CREATE TRIGGER stop_edits BEFORE UPDATE ON calendar_events BEGIN SELECT RAISE(ABORT, 'disk write simulation'); END")
        occurrence = self.window.session.occurrences_on(today)[0]
        editor = EntryEditor(self.window, today, occurrence)
        editor.title.setText('Must not appear saved')
        with patch('life_dashboard.calendar_app.QMessageBox.critical') as error:
            editor.save()
            error.assert_called_once()
        self.assertEqual(self.store.list_entries()[0].title, 'Kept')
        self.assertEqual(self.window.session.events[0].title, 'Kept')
        self.assertEqual(editor.title.text(), 'Must not appear saved')
        self.assertIn('Calendar error', self.window.save_status.text())
        editor.deleteLater()


if __name__ == '__main__':
    unittest.main()
