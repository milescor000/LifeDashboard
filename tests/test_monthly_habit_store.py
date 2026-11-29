"""History metadata, safe schema-5 upgrades, and confirmed deletion semantics."""
from datetime import date, timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from life_dashboard.calendar_store import ConflictError, MIGRATIONS, SCHEMA_VERSION
from life_dashboard.habit_store import HabitStore


class MonthlyHabitStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / 'calendar.sqlite3'
        self.today = date.today()
        self.store = HabitStore(self.path)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def v5_database(self):
        self.store.close()
        self.path.unlink()
        day = self.today.isoformat()
        older = (self.today-timedelta(days=5)).isoformat()
        with sqlite3.connect(self.path) as c:
            for version in range(1,6):
                for statement in MIGRATIONS[version]:
                    c.execute(statement)
            c.execute("INSERT INTO calendar_events(id,title,category,start_date,end_date) VALUES('event','Keep me','Weekly',?,?)",(day,day))
            c.execute("INSERT INTO calendar_exclusions VALUES('event',?)",(day,))
            c.execute("INSERT INTO calendar_overrides VALUES('event',?,?,NULL)",(older,day))
            c.execute("INSERT INTO habit_daily_logs(log_date,focused_minutes,break_minutes,scripture_done) VALUES(?,100,10,1)",(older,))
            c.execute("INSERT INTO habit_definitions(id,name,kind,goal,unit,created_on) VALUES('sleep','Sleep','quantity',8,'hours',?)",(day,))
            # Previous builds allowed backfilling before the definition's start date.
            c.execute("INSERT INTO habit_logs(habit_id,log_date,value) VALUES('sleep',?,7.5)",(older,))
            c.execute('PRAGMA user_version=5')
        return date.fromisoformat(older)

    def snapshot(self, connection):
        return {table: [tuple(row) for row in connection.execute(f'SELECT * FROM {table}')]
                for table in ('calendar_events','calendar_exclusions','calendar_overrides','calendar_legacy_entries','habit_daily_logs')}

    def test_v5_upgrade_backups_preserves_calendar_daily_and_backfilled_values(self):
        older = self.v5_database()
        with sqlite3.connect(self.path) as c:
            before = self.snapshot(c)
        self.store = HabitStore(self.path)
        self.assertEqual(self.snapshot(self.store.connection),before)
        self.assertEqual(self.store.connection.execute('PRAGMA user_version').fetchone()[0],SCHEMA_VERSION)
        records = self.store.month_records(older,self.today)
        self.assertEqual(records['sleep',older]['value'],7.5)
        self.assertEqual((records['sleep',older]['recorded_kind'],records['sleep',older]['recorded_goal'],records['sleep',older]['recorded_unit']),('quantity',8,'hours'))
        self.assertEqual(records['scripture',older]['value'],1)
        self.assertEqual(records['study',older]['value'],110)
        for habit in self.store.list_habits():
            self.assertEqual(habit.created_on,older)
        backups = list(self.path.parent.glob(f'calendar.before-v5-to-v{SCHEMA_VERSION}-*.sqlite3'))
        self.assertEqual(len(backups),1)
        with sqlite3.connect(backups[0]) as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],5)
            self.assertEqual(self.snapshot(c),before)

    def test_v6_failure_rolls_back_added_columns_and_all_history(self):
        self.v5_database()
        with sqlite3.connect(self.path) as c:
            before = self.snapshot(c)
        broken = dict(MIGRATIONS)
        broken[6] = (MIGRATIONS[6][0],MIGRATIONS[6][1],'INVALID SQL')
        with patch('life_dashboard.calendar_store.MIGRATIONS',broken):
            with self.assertRaises(sqlite3.Error):
                HabitStore(self.path)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],5)
            self.assertEqual(self.snapshot(c),before)
            self.assertNotIn('recorded_kind',[r[1] for r in c.execute('PRAGMA table_info(habit_logs)')])

    def test_goal_unit_and_type_edits_preserve_original_history_until_day_edited(self):
        habit = self.store.add_habit('Sleep','quantity',8,'hours')
        self.store.set_habit_value(habit,self.today,8.5)
        self.store.update_habit(habit,'Rest',9,'hours')
        current = next(h for h in self.store.list_habits() if h.id==habit.id)
        record = self.store.month_records(self.today,self.today)[habit.id,self.today]
        self.assertEqual((record['value'],record['recorded_goal']), (8.5,8))
        self.store.update_habit(current,'Rest',1,'',kind='check')
        current = next(h for h in self.store.list_habits() if h.id==habit.id)
        record = self.store.month_records(self.today,self.today)[habit.id,self.today]
        self.assertEqual((record['value'],record['recorded_kind'],record['recorded_goal'],record['recorded_unit']),(8.5,'quantity',8,'hours'))
        self.store.close(); self.store = HabitStore(self.path)
        self.assertEqual(self.store.habit_value(current,self.today),8.5)
        self.store.set_habit_value(current,self.today,0)
        record = self.store.month_records(self.today,self.today)[habit.id,self.today]
        self.assertEqual((record['value'],record['recorded_kind'],record['recorded_goal']),(0,'check',1))

    def test_tracking_starts_at_creation_and_study_is_derived(self):
        habit = self.store.add_habit('Walk')
        with self.assertRaisesRegex(ValueError,'creation date'):
            self.store.set_habit_value(habit,self.today-timedelta(days=1),1)
        study = self.store.list_habits()[0]
        with self.assertRaises(ValueError):
            self.store.set_habit_value(study,self.today,480)
        with self.assertRaises(ValueError):
            self.store.update_habit(study,'Study',9,'hours','quantity')
        self.store.log_focus(self.today); self.store.log_break(self.today)
        self.assertEqual(self.store.month_records(self.today,self.today)['study',self.today]['value'],60)
        self.store.remove_focus(self.today)
        self.assertEqual(self.store.month_records(self.today,self.today)['study',self.today]['value'],10)

    def test_stale_delete_rolls_back_history_and_scripture_delete_keeps_focus(self):
        habit = self.store.add_habit('Walk')
        self.store.set_habit_value(habit,self.today,1)
        self.store.update_habit(habit,'Walking',1,'')
        with self.assertRaises(ConflictError):
            self.store.delete_habit(habit)
        self.assertEqual(self.store.habit_value(habit,self.today),1)
        scripture = next(h for h in self.store.list_habits() if h.id=='scripture')
        self.store.log_focus(self.today); self.store.log_break(self.today)
        self.store.set_scripture_done(self.today,True)
        self.store.delete_habit(scripture)
        self.assertEqual((self.store.get_day(self.today).focused,self.store.get_day(self.today).breaks,self.store.get_day(self.today).scripture),(50,10,False))
        self.assertEqual(self.store.connection.execute("SELECT count(*) FROM habit_logs WHERE habit_id='scripture'").fetchone()[0],0)
        self.store.close(); self.store = HabitStore(self.path)
        self.assertNotIn('scripture',[h.id for h in self.store.list_habits()])


if __name__ == '__main__':
    unittest.main()
