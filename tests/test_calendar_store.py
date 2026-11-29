"""Persistence checks use disposable databases, never the real app-data file."""
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from life_dashboard.calendar_store import (
    CATEGORIES, MIGRATIONS, SCHEMA_VERSION, CalendarData, CalendarEntry,
    CalendarStore, ConflictError, StoreError, database_path,
)
from life_dashboard.state import OccurrenceOverride


class CalendarStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / 'calendar.sqlite3'
        self.day = date(2026, 11, 29)
        self.stores = []

    def tearDown(self):
        for store in self.stores:
            store.close()
        self.temp.cleanup()

    def open_store(self):
        store = CalendarStore(self.path)
        self.stores.append(store)
        return store

    def version_one(self):
        with sqlite3.connect(self.path) as connection:
            for statement in MIGRATIONS[1]:
                connection.execute(statement)
            connection.execute("INSERT INTO calendar_events(id,title,category,start_date,end_date,time) VALUES(?,?,?,?,?,?)",
                               ('keep-id', 'Entry to keep', 'Homework', '2026-11-29', '2026-11-29', '09:30'))
            connection.execute('PRAGMA user_version=1')

    def test_fresh_database_is_empty_and_reopen_crud_preserves_unrelated_entries(self):
        store = self.open_store()
        self.assertEqual(store.list_entries(), [])
        self.assertEqual(store.connection.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION)
        first = CalendarEntry('First', self.day, self.day, 'Homework')
        second = CalendarEntry('Second', self.day, self.day, 'To-do')
        store.save(first)
        store.save(second)
        store.close()
        reopened = self.open_store()
        loaded = {e.id: e for e in reopened.list_entries()}
        self.assertEqual(set(loaded), {first.id, second.id})
        loaded[first.id].title = 'Changed'
        loaded[first.id].time = '14:30'
        reopened.save(loaded[first.id])
        reopened.delete(loaded[second.id])
        self.assertEqual([(e.id, e.title, e.time) for e in reopened.list_entries()], [(first.id, 'Changed', '14:30')])

    def test_all_categories_and_inclusive_ranges(self):
        store = self.open_store()
        for kind in CATEGORIES:
            end = self.day + timedelta(days=3) if kind in ('Test', 'Multi-day') else self.day
            entry = CalendarEntry(kind, self.day, end, kind)
            store.save(entry)
        data = CalendarData(store.list_entries())
        self.assertEqual(len(data.occurrences_on(self.day)), len(CATEGORIES))
        self.assertEqual({o.kind for o in data.occurrences_on(self.day + timedelta(days=1))}, {'Test', 'Multi-day'})
        self.assertEqual({o.kind for o in data.occurrences_on(self.day + timedelta(days=3))}, {'Test', 'Multi-day'})
        self.assertEqual(data.occurrences_on(self.day + timedelta(days=4)), [])
        self.assertTrue(all(CATEGORIES[o.kind][0] == 'School' for o in data.occurrences_on(self.day, 'School')))
        self.assertTrue(all(CATEGORIES[o.kind][0] == 'Life' for o in data.occurrences_on(self.day, 'Life')))
        self.assertIn('Project', {o.kind for o in data.occurrences_on(self.day)})
        self.assertNotIn('Project', {o.kind for o in data.occurrences_on(self.day + timedelta(days=1))})

    def test_recurring_exceptions_reopen_with_inherited_and_explicit_untimed_values(self):
        store = self.open_store()
        entry = CalendarEntry('Weekly', self.day, self.day, 'Weekly', '10:00')
        entry.excluded.add(self.day + timedelta(days=7))
        entry.overrides[self.day] = OccurrenceOverride(self.day - timedelta(days=1), None)
        entry.overrides[self.day + timedelta(days=14)] = OccurrenceOverride(self.day + timedelta(days=15), '')
        store.save(entry)
        store.close()
        data = CalendarData(self.open_store().list_entries())
        self.assertEqual(data.occurrences_on(self.day), [])
        self.assertEqual(data.occurrences_on(self.day + timedelta(days=7)), [])
        self.assertEqual(data.occurrences_on(self.day - timedelta(days=1))[0].time, '10:00')
        self.assertEqual(data.occurrences_on(self.day + timedelta(days=15))[0].time, '')
        self.assertEqual(data.occurrences_on(self.day + timedelta(days=21))[0].time, '10:00')

    def test_upgrade_creates_consistent_backup_and_preserves_entry(self):
        self.version_one()
        store = self.open_store()
        self.assertEqual(store.list_entries()[0].id, 'keep-id')
        self.assertEqual(store.list_entries()[0].time, '09:30')
        backups = list(self.path.parent.glob('calendar.before-*.sqlite3'))
        self.assertEqual(len(backups), 1)
        with sqlite3.connect(backups[0]) as backup:
            self.assertEqual(backup.execute('PRAGMA user_version').fetchone()[0], 1)
            self.assertEqual(backup.execute('SELECT title FROM calendar_events').fetchone()[0], 'Entry to keep')
        self.assertEqual(store.connection.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION)
        store.close()
        self.open_store()
        self.assertEqual(len(list(self.path.parent.glob('calendar.before-*.sqlite3'))), 1)

    def test_failed_migration_rolls_back_and_backup_remains(self):
        self.version_one()
        broken = dict(MIGRATIONS)
        broken[2] = (MIGRATIONS[2][0], 'INTENTIONALLY INVALID SQL')
        with patch('life_dashboard.calendar_store.MIGRATIONS', broken):
            with self.assertRaises(sqlite3.Error):
                CalendarStore(self.path)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], 1)
            self.assertEqual(connection.execute('SELECT title FROM calendar_events').fetchone()[0], 'Entry to keep')
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='calendar_exclusions'").fetchone())
        self.assertEqual(len(list(self.path.parent.glob('calendar.before-*.sqlite3'))), 1)

    def test_backup_failure_aborts_upgrade(self):
        self.version_one()
        connection = sqlite3.connect(self.path, isolation_level=None)
        with patch('life_dashboard.calendar_store.sqlite3.connect', side_effect=[connection, OSError('Backup unavailable')]):
            with self.assertRaises(OSError):
                CalendarStore(self.path)
        with sqlite3.connect(self.path) as check:
            self.assertEqual(check.execute('PRAGMA user_version').fetchone()[0], 1)
            self.assertEqual(check.execute('SELECT count(*) FROM calendar_events').fetchone()[0], 1)

    def test_unknown_and_newer_databases_are_not_reset(self):
        with sqlite3.connect(self.path) as connection:
            connection.execute('CREATE TABLE private_data(value TEXT)')
            connection.execute("INSERT INTO private_data VALUES('keep')")
        with self.assertRaises(StoreError):
            CalendarStore(self.path)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute('SELECT value FROM private_data').fetchone()[0], 'keep')
            connection.execute(f'PRAGMA user_version={SCHEMA_VERSION + 1}')
        with self.assertRaises(StoreError):
            CalendarStore(self.path)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION + 1)
            self.assertEqual(connection.execute('SELECT value FROM private_data').fetchone()[0], 'keep')

    def test_stale_save_and_delete_do_not_overwrite_another_writer(self):
        first = self.open_store()
        entry = CalendarEntry('Original', self.day, self.day)
        first.save(entry)
        second = self.open_store()
        stale = second.list_entries()[0]
        entry.title = 'Newer edit'
        first.save(entry)
        stale.title = 'Stale edit'
        with self.assertRaises(ConflictError):
            second.save(stale)
        with self.assertRaises(ConflictError):
            second.delete(stale)
        self.assertEqual(first.list_entries()[0].title, 'Newer edit')

    def test_failed_exception_write_rolls_back_event_edit_and_revision(self):
        store = self.open_store()
        entry = CalendarEntry('Original', self.day, self.day, 'Weekly')
        store.save(entry)
        edited = deepcopy(entry)
        edited.title = 'Should roll back'
        edited.excluded.add(self.day)
        store.connection.execute("CREATE TRIGGER prevent_exclusion BEFORE INSERT ON calendar_exclusions BEGIN SELECT RAISE(ABORT, 'write failure'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            store.save(edited)
        loaded = store.list_entries()[0]
        self.assertEqual((loaded.title, loaded.revision, loaded.excluded), ('Original', 1, set()))
        self.assertEqual(edited.revision, 1)

    def test_database_path_uses_stable_os_directory_not_checkout(self):
        with patch('life_dashboard.calendar_store.sys.platform', 'linux'), patch.dict('os.environ', {'XDG_DATA_HOME': self.temp.name}):
            self.assertEqual(database_path(), Path(self.temp.name) / 'LifeDashboard' / 'calendar.sqlite3')
        with patch('life_dashboard.calendar_store.sys.platform', 'linux'), patch.dict('os.environ', {'XDG_DATA_HOME': 'relative'}):
            self.assertEqual(database_path(), Path.home() / '.local/share/LifeDashboard/calendar.sqlite3')
        with patch('life_dashboard.calendar_store.sys.platform', 'win32'), patch.dict('os.environ', {'LOCALAPPDATA': self.temp.name}):
            self.assertEqual(database_path(), Path(self.temp.name) / 'LifeDashboard/calendar.sqlite3')
        with patch('life_dashboard.calendar_store.sys.platform', 'darwin'):
            self.assertEqual(database_path(), Path.home() / 'Library/Application Support/LifeDashboard/calendar.sqlite3')


if __name__ == '__main__':
    unittest.main()
