"""Verify the legacy split, original backups, restored habits, and crash recovery."""
from contextlib import closing
from datetime import date,timedelta
import json
from pathlib import Path
import os
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from life_dashboard.calendar_store import CalendarStore,MIGRATIONS,SCHEMA_VERSION,StoreError
from life_dashboard.habit_store import HabitStore
from life_dashboard.storage_migration import prepare_databases,fingerprint,CALENDAR_TABLES


class StorageSplitTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.path=self.root/'calendar.sqlite3';self.day=date.today().isoformat()

    def tearDown(self):self.temp.cleanup()

    def legacy(self,version=6,extra=0):
        with closing(sqlite3.connect(self.path,isolation_level=None)) as c:
            for v in range(1,version+1):
                for statement in MIGRATIONS[v]:c.execute(statement)
            c.execute("INSERT INTO calendar_events(id,title,category,start_date,end_date,time,urgency) VALUES('keep','Kept weekly','Weekly',?,?,'09:00','life')",(self.day,self.day))
            c.execute("INSERT INTO calendar_exclusions VALUES('keep',?)",((date.today()+timedelta(days=7)).isoformat(),))
            c.execute("INSERT INTO calendar_overrides VALUES('keep',?,?,'')",(self.day,(date.today()+timedelta(days=1)).isoformat()))
            c.execute("INSERT INTO habit_daily_logs(log_date,focused_minutes,break_minutes,scripture_done) VALUES(?,100,10,1)",(self.day,))
            if version>=5:
                c.execute("INSERT INTO habit_definitions(id,name,kind,goal,unit,archived,created_on) VALUES('saved','Sleep','quantity',8,'hours',1,?)",(self.day,))
                c.execute("INSERT INTO habit_definitions(id,name,kind,goal,unit,created_on) VALUES('active','Sleep','check',1,'',?)",(self.day,))
                fields=',recorded_kind,recorded_goal,recorded_unit' if version>=6 else ''
                values=",'quantity',8,'hours'" if version>=6 else ''
                c.execute(f"INSERT INTO habit_logs(habit_id,log_date,value{fields}) VALUES('saved',?,8.123456789{values})",(self.day,))
                if version>=6:
                    c.execute("INSERT INTO habit_logs(habit_id,log_date,value,recorded_kind,recorded_goal,recorded_unit) VALUES('scripture',?,1,'check',1,'10-minute goal')",(self.day,))
                for i in range(extra):
                    c.execute("INSERT INTO habit_definitions(id,name,kind,goal,unit,archived,created_on) VALUES(?,?,'check',1,'',1,?)",(f'recovered{i}',f'Old {i}',self.day))
            c.execute(f'PRAGMA user_version={version}')
        return fingerprint(self.path)

    def test_split_preserves_every_calendar_row_and_full_precision_habit_values(self):
        original=self.legacy()
        with closing(sqlite3.connect(self.path,isolation_level=None)) as c:
            calendar_rows={t:c.execute(f'SELECT * FROM {t}').fetchall() for t in CALENDAR_TABLES}
            daily=c.execute('SELECT * FROM habit_daily_logs').fetchall()
        prepare_databases(self.path)
        with closing(sqlite3.connect(self.path,isolation_level=None)) as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],SCHEMA_VERSION)
            self.assertEqual({t:c.execute(f'SELECT * FROM {t}').fetchall() for t in CALENDAR_TABLES},calendar_rows)
            self.assertFalse(c.execute("SELECT name FROM sqlite_master WHERE name LIKE 'habit_%'").fetchall())
        h=HabitStore(self.root/'habits.sqlite3')
        try:
            self.assertEqual([tuple(r) for r in h.connection.execute('SELECT * FROM habit_daily_logs')],daily)
            restored=next(x for x in h.list_habits() if x.id=='saved')
            self.assertIn('recovered',restored.name)
            self.assertEqual(h.habit_value(restored,date.today()),8.123456789)
            metadata=h.connection.execute("SELECT original_name,was_archived FROM legacy_habit_metadata WHERE habit_id='saved'").fetchone()
            self.assertEqual(tuple(metadata),('Sleep',1))
            self.assertFalse(hasattr(h,'archive_habit'))
            self.assertNotIn('archived',[r[1] for r in h.connection.execute('PRAGMA table_info(habit_definitions)')])
        finally:h.close()
        backup=next(self.root.glob('calendar.before-split-*.sqlite3'))
        self.assertEqual(fingerprint(backup),original)
        self.assertEqual(json.loads((self.root/'storage-split.json').read_text())['phase'],'complete')
        before=fingerprint(self.root/'habits.sqlite3');prepare_databases(self.path)
        self.assertEqual(fingerprint(self.root/'habits.sqlite3'),before)

    def test_versions_four_and_five_upgrade_on_copy_without_changing_backup(self):
        for version in (4,5):
            with self.subTest(version=version),TemporaryDirectory() as root:
                self.root=Path(root);self.path=self.root/'calendar.sqlite3';original=self.legacy(version)
                prepare_databases(self.path)
                h=HabitStore(self.root/'habits.sqlite3')
                try:
                    self.assertEqual(h.get_day(date.today()).credited,110)
                    scripture=next(x for x in h.list_habits() if x.id=='scripture')
                    self.assertEqual(h.habit_value(scripture,date.today()),1)
                finally:h.close()
                self.assertEqual(fingerprint(next(self.root.glob('calendar.before-split-*.sqlite3'))),original)

    def test_backup_failure_or_copy_verification_failure_keeps_original(self):
        original=self.legacy()
        with patch('life_dashboard.storage_migration.backup_database',side_effect=OSError('backup failed')):
            with self.assertRaises(OSError):prepare_databases(self.path)
        self.assertEqual(fingerprint(self.path),original)
        with patch('life_dashboard.storage_migration.copy_rows',side_effect=StoreError('verification failed')):
            with self.assertRaises(StoreError):prepare_databases(self.path)
        self.assertEqual(fingerprint(self.path),original)
        self.assertFalse((self.root/'habits.sqlite3').exists())

    def interrupt_after_habits(self,directory,manifest_path,manifest):
        entry=manifest['files'][0]
        os.replace(directory/entry['staged'],directory/entry['target'])
        raise OSError('simulated interruption after installing Habits')

    def test_interrupted_install_resumes_and_does_not_reimport_on_later_launch(self):
        original=self.legacy()
        with patch('life_dashboard.storage_migration.finish_split',side_effect=self.interrupt_after_habits):
            with self.assertRaises(OSError):prepare_databases(self.path)
        self.assertEqual(fingerprint(self.path),original)
        self.assertTrue((self.root/'habits.sqlite3').exists())
        prepare_databases(self.path)
        h=HabitStore(self.root/'habits.sqlite3')
        try:h.log_focus(date.today())
        finally:h.close()
        changed=fingerprint(self.root/'habits.sqlite3')
        prepare_databases(self.path)
        self.assertEqual(fingerprint(self.root/'habits.sqlite3'),changed)

    def test_changed_source_during_interruption_is_refused(self):
        self.legacy()
        with patch('life_dashboard.storage_migration.finish_split',side_effect=self.interrupt_after_habits):
            with self.assertRaises(OSError):prepare_databases(self.path)
        with closing(sqlite3.connect(self.path,isolation_level=None)) as c:c.execute("UPDATE calendar_events SET title='Newer old-build edit'")
        changed=fingerprint(self.path)
        with self.assertRaisesRegex(StoreError,'changed during migration'):prepare_databases(self.path)
        self.assertEqual(fingerprint(self.path),changed)

    def test_existing_destination_is_never_overwritten(self):
        original=self.legacy();h=HabitStore(self.root/'habits.sqlite3');h.log_focus(date.today());h.close()
        other=fingerprint(self.root/'habits.sqlite3')
        with self.assertRaises(StoreError):prepare_databases(self.path)
        self.assertEqual(fingerprint(self.path),original);self.assertEqual(fingerprint(self.root/'habits.sqlite3'),other)

    def test_all_recovered_habits_retained_even_if_legacy_total_exceeds_limit(self):
        self.legacy(extra=20);prepare_databases(self.path)
        h=HabitStore(self.root/'habits.sqlite3')
        try:
            self.assertEqual(len(h.list_habits()),24)
            with self.assertRaisesRegex(ValueError,'20 habit slots'):h.add_habit('New')
        finally:h.close()

    def test_wal_source_requires_old_instance_closed_then_resumes_safely(self):
        self.legacy()
        old=sqlite3.connect(self.path,isolation_level=None)
        try:
            old.execute('PRAGMA journal_mode=WAL')
            old.execute("UPDATE habit_daily_logs SET focused_minutes=150")
            original=fingerprint(self.path)
            with self.assertRaisesRegex(StoreError,'Close older app instances'):
                prepare_databases(self.path)
            self.assertEqual(fingerprint(self.path),original)
            self.assertFalse((self.root/'habits.sqlite3').exists())
        finally:old.close()
        prepare_databases(self.path)
        h=HabitStore(self.root/'habits.sqlite3')
        try:self.assertEqual(h.get_day(date.today()).focused,150)
        finally:h.close()

    def test_unknown_source_tables_are_retained_in_original_and_not_ignored(self):
        self.legacy()
        with closing(sqlite3.connect(self.path,isolation_level=None)) as c:
            c.execute('CREATE TABLE unknown_personal_data(value TEXT)')
            c.execute("INSERT INTO unknown_personal_data VALUES('preserve')")
        original=fingerprint(self.path)
        with self.assertRaisesRegex(StoreError,'Unrecognized tables'):prepare_databases(self.path)
        self.assertEqual(fingerprint(self.path),original)
        self.assertFalse((self.root/'habits.sqlite3').exists())

    def test_missing_migrated_owner_is_not_replaced_with_an_empty_file(self):
        self.legacy();prepare_databases(self.path)
        calendar=fingerprint(self.path)
        (self.root/'habits.sqlite3').rename(self.root/'habits.saved.sqlite3')
        with self.assertRaisesRegex(StoreError,'previously migrated database is missing'):
            prepare_databases(self.path)
        self.assertEqual(fingerprint(self.path),calendar)
        self.assertFalse((self.root/'habits.sqlite3').exists())


if __name__=='__main__':unittest.main()
