"""Calendar ordering and additive version-3 migration regressions."""
from datetime import date, timedelta
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QLabel, QStyleOptionViewItem

from life_dashboard.calendar_app import CalendarWindow, EntryEditor, STYLE
from life_dashboard.calendar_policy import CATEGORIES, DAY_GROUPS, EVENT_TYPE_ORDER
from life_dashboard.calendar_store import CalendarData, CalendarEntry, CalendarStore, MIGRATIONS
from life_dashboard.calendar_ui import DayCell


class MigrationAndOrderTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.path = Path(self.temporary.name) / 'calendar.sqlite3'
        self.today = date(2026, 11, 29)

    def tearDown(self):
        self.temporary.cleanup()

    def version_two(self):
        with sqlite3.connect(self.path) as connection:
            for version in (1, 2):
                for statement in MIGRATIONS[version]:
                    connection.execute(statement)
            rows = [
                ('exam', 'Exam title', 'Test', '2026-11-29', '2026-12-02', '09:00'),
                ('single', 'One-day exam', 'Test', '2026-11-30', '2026-11-30', ''),
                ('project', 'Project title', 'Project', '2026-11-30', '2026-11-30', ''),
                ('life', 'Weekly title', 'Weekly', '2026-11-29', '2026-11-29', '12:00'),
            ]
            connection.executemany('INSERT INTO calendar_events(id,title,category,start_date,end_date,time) VALUES(?,?,?,?,?,?)', rows)
            connection.execute("INSERT INTO calendar_exclusions VALUES('life','2026-12-06')")
            connection.execute("INSERT INTO calendar_overrides VALUES('life','2026-12-13','2026-12-14','13:30')")
            connection.execute('PRAGMA user_version=2')

    def test_legacy_red_ranges_become_independent_endpoint_entries_without_losing_original(self):
        self.version_two()
        store = CalendarStore(self.path)
        try:
            entries = {entry.id: entry for entry in store.list_entries()}
            self.assertEqual(len(entries), 5)
            self.assertEqual((entries['exam'].kind, entries['exam'].start, entries['exam'].end), ('ExamProject', self.today, self.today))
            self.assertEqual((entries['exam'].title, entries['exam'].time), ('Exam title', '09:00'))
            archive = store.connection.execute("SELECT * FROM calendar_legacy_entries WHERE source_id='exam'").fetchone()
            original = json.loads(archive['snapshot'])['event']
            self.assertEqual((original['category'], original['start_date'], original['end_date']), ('Test', '2026-11-29', '2026-12-02'))
            close = entries[archive['close_event_id']]
            self.assertEqual((close.title, close.start, close.end, close.time), ('Exam title', date(2026, 12, 2), date(2026, 12, 2), '09:00'))
            data = CalendarData(entries.values())
            self.assertNotIn('Exam title', [o.title for o in data.occurrences_on(self.today + timedelta(days=1))])
            self.assertNotIn('Exam title', [o.title for o in data.occurrences_on(self.today + timedelta(days=2))])
            entries['exam'].title = 'Opening only'
            store.save(entries['exam'])
            self.assertEqual(next(e for e in store.list_entries() if e.id == close.id).title, 'Exam title')
            self.assertEqual(entries['life'].urgency, 'life')
            self.assertIn(date(2026, 12, 6), entries['life'].excluded)
            self.assertEqual(entries['life'].overrides[date(2026, 12, 13)].time, '13:30')
            self.assertEqual(store.connection.execute('SELECT count(*) FROM calendar_legacy_entries').fetchone()[0], 3)
        finally:
            store.close()
        backups = list(self.path.parent.glob('calendar.before-v2-to-v3-*.sqlite3'))
        self.assertEqual(len(backups), 1)
        with sqlite3.connect(backups[0]) as backup:
            self.assertEqual(backup.execute('PRAGMA user_version').fetchone()[0], 2)
            self.assertEqual(backup.execute('SELECT count(*) FROM calendar_events').fetchone()[0], 4)
        reopened = CalendarStore(self.path)
        try:
            self.assertEqual(len(reopened.list_entries()), 5)
            self.assertEqual(len(list(self.path.parent.glob('calendar.before-*.sqlite3'))), 1)
        finally:
            reopened.close()

    def test_migration_conversion_failure_rolls_back_schema_and_rows(self):
        self.version_two()
        original = CalendarStore._upgrade_event_types
        def fail_after_conversion(store):
            original(store)
            raise RuntimeError('Migration failed after conversion')
        with patch.object(CalendarStore, '_upgrade_event_types', fail_after_conversion):
            with self.assertRaises(RuntimeError):
                CalendarStore(self.path)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], 2)
            self.assertEqual(connection.execute("SELECT category,end_date FROM calendar_events WHERE id='exam'").fetchone(), ('Test', '2026-12-02'))
            self.assertEqual(connection.execute('SELECT count(*) FROM calendar_events').fetchone()[0], 4)
            self.assertNotIn('urgency', {r[1] for r in connection.execute('PRAGMA table_info(calendar_events)')})
        self.assertEqual(len(list(self.path.parent.glob('calendar.before-*.sqlite3'))), 1)

    def test_group_type_time_order_and_urgency_round_trip(self):
        entries = []
        for group, _, _ in reversed(DAY_GROUPS):
            for kind in reversed(EVENT_TYPE_ORDER):
                for time in ('', '14:00', '09:00'):
                    entries.append(CalendarEntry(f'{group}-{kind}-{time}', self.today, self.today, kind, time, urgency=group))
        store = CalendarStore(self.path)
        try:
            for entry in entries:
                store.save(entry)
            occurrences = CalendarData(store.list_entries()).occurrences_on(self.today)
            expected = [(group, kind, time) for group, _, _ in DAY_GROUPS
                        for kind in EVENT_TYPE_ORDER for time in ('09:00', '14:00', '')]
            self.assertEqual([(o.event.urgency, o.kind, o.time) for o in occurrences], expected)
            red = CalendarEntry('No ranges', self.today, self.today + timedelta(days=2), 'ExamProject')
            with self.assertRaises(ValueError):
                store.save(red)
        finally:
            store.close()


class PriorityInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.app.setStyleSheet(STYLE)
        self.temporary = TemporaryDirectory()
        self.store = CalendarStore(Path(self.temporary.name) / 'calendar.sqlite3')
        self.window = CalendarWindow(self.store)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.store.close()
        self.temporary.cleanup()

    def test_combined_colored_dropdown_and_single_date_editor(self):
        editor = EntryEditor(self.window, date.today())
        kinds = [editor.kind.itemData(i) for i in range(editor.kind.count())]
        self.assertIn('ExamProject', kinds)
        self.assertNotIn('Test', kinds)
        self.assertNotIn('Project', kinds)
        for i, kind in enumerate(kinds):
            brush = editor.kind.itemData(i, Qt.ItemDataRole.ForegroundRole)
            self.assertEqual(brush.color(), QColor(CATEGORIES[kind][2]))
            option = QStyleOptionViewItem()
            editor.kind.itemDelegate().initStyleOption(option, editor.kind.model().index(i, 0))
            self.assertEqual(option.palette.color(option.palette.ColorRole.HighlightedText), QColor(CATEGORIES[kind][2]))
        self.assertEqual(editor.urgency.currentData(), 'life')
        editor.kind.setCurrentIndex(editor.kind.findData('ExamProject'))
        self.assertEqual(editor.urgency.currentData(), 'before_midnight')
        self.assertFalse(editor.form.isRowVisible(editor.end))
        editor.title.setText('Exam opens')
        editor.urgency.setCurrentIndex(editor.urgency.findData('midnight_due'))
        editor.end.setDate(editor.start.date().addDays(2))
        editor.save()
        saved = self.store.list_entries()[0]
        self.assertEqual((saved.kind, saved.start, saved.end, saved.urgency), ('ExamProject', date.today(), date.today(), 'midnight_due'))
        editor.deleteLater()

    def test_week_groups_and_day_list_use_same_order(self):
        today = date.today()
        for group, _, _ in reversed(DAY_GROUPS):
            self.window.save_entry(CalendarEntry(group, today, today, 'Homework', urgency=group))
        self.app.processEvents()
        cell = next(c for c in self.window.calendar_board.findChildren(DayCell) if c.day == today and not c.isHidden())
        expected = [short for _, short, _ in DAY_GROUPS]
        headings = [w.text() for w in cell.findChildren(QLabel, 'eventGroupHeading')]
        self.assertEqual(headings, expected)
        self.window.open_event_day(today)
        self.app.processEvents()
        headings = [w.text() for w in self.window.day_dialogs[0].findChildren(QLabel, 'eventGroupHeading')]
        self.assertEqual(headings, expected)


if __name__ == '__main__':
    unittest.main()
