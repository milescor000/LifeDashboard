"""Effective targets retain old outcomes and permit correctly targeted past edits."""
from contextlib import closing
from datetime import date,timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from life_dashboard.habit_store import HabitStore
from life_dashboard.storage_migration import fingerprint


# Frozen from main's actual schema 2, rather than the schema being tested.
V2_SCHEMA = (Path(__file__).parent/'fixtures'/'habits_v2.sql').read_text()


class HabitTargetTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.path=Path(self.temp.name)/'habits.sqlite3'
        self.store=HabitStore(self.path);self.today=date.today()

    def tearDown(self):self.store.close();self.temp.cleanup()

    def old_habit(self):
        habit=self.store.add_habit('Sleep','quantity',8,'hours')
        created=self.today-timedelta(days=10)
        self.store.connection.execute('UPDATE habit_definitions SET created_on=? WHERE id=?',(created.isoformat(),habit.id))
        self.store.connection.execute('UPDATE habit_targets SET effective_date=? WHERE habit_id=?',(created.isoformat(),habit.id))
        return next(h for h in self.store.list_habits() if h.id==habit.id)

    def test_target_only_changes_at_effective_boundary_and_past_edits_use_old_goal(self):
        h=self.old_habit();before=self.today-timedelta(days=1);boundary=self.today
        for day in (before,boundary,self.today):self.store.set_habit_value(h,day,8.5)
        self.store.update_habit(h,h.name,9,'hours',effective_date=boundary)
        h=next(x for x in self.store.list_habits() if x.id==h.id)
        self.assertEqual(self.store.target_for_day(h,before)['goal'],8)
        self.assertEqual(self.store.target_for_day(h,boundary)['goal'],9)
        self.store.set_habit_value(h,before,8.75)
        self.assertEqual(self.store.month_records(before,self.today)[h.id,before]['recorded_goal'],8)
        self.assertEqual(self.store.habit_value(h,boundary),8.5)
        self.assertEqual(self.store.month_targets(before,self.today)[h.id,boundary]['goal'],9)
        self.store.close();self.store=HabitStore(self.path)
        self.assertEqual(self.store.target_for_day(h,before)['goal'],8)
        self.assertEqual(self.store.target_for_day(h,self.today)['goal'],9)

    def test_scheduled_target_does_not_change_today_or_get_cleared_by_a_rename(self):
        h=self.old_habit();tomorrow=self.today+timedelta(days=1)
        self.store.update_habit(h,h.name,9,'hours',effective_date=tomorrow)
        h=next(x for x in self.store.list_habits() if x.id==h.id)
        self.assertEqual(h.goal,8)
        self.store.update_habit(h,'Rest',h.goal,h.unit)
        h=next(x for x in self.store.list_habits() if x.id==h.id)
        self.assertEqual(self.store.target_for_day(h,tomorrow)['goal'],9)
        self.assertEqual(self.store.target_for_day(h,self.today)['goal'],8)
        self.assertEqual(h.name,'Rest')

    def test_type_and_units_are_also_effective_dated(self):
        h=self.old_habit();old=self.today-timedelta(days=1)
        self.store.set_habit_value(h,old,8.5)
        self.store.update_habit(h,'Rest',1,'',kind='check')
        h=next(x for x in self.store.list_habits() if x.id==h.id)
        self.store.set_habit_value(h,old,9.25)
        self.assertEqual(self.store.target_for_day(h,old),{'kind':'quantity','goal':8,'goal_mode':'min','goal_max':None,'unit':'hours'})
        self.store.set_habit_value(h,self.today,1)
        self.assertEqual(self.store.target_for_day(h,self.today)['kind'],'check')
        with self.assertRaises(ValueError):self.store.set_habit_value(h,self.today,8.5)
        with self.assertRaises(ValueError):self.store.update_habit(h,'Rest',1,'',effective_date=h.created_on-timedelta(days=1))

    def make_v1(self):
        self.store.close();self.path.unlink()
        with closing(sqlite3.connect(self.path,isolation_level=None)) as c:
            c.executescript(V2_SCHEMA.split('CREATE TABLE habit_targets')[0])
            created=self.today-timedelta(days=10);logged=self.today-timedelta(days=3)
            for ident,name,kind,goal,unit in (('study','Study Time','study',480,'minutes'),('scripture','Scripture Study','check',1,'10-minute goal'),('sleep','Sleep','quantity',8,'hours')):
                c.execute('INSERT INTO habit_definitions(id,name,kind,goal,unit,created_on) VALUES(?,?,?,?,?,?)',(ident,name,kind,goal,unit,created.isoformat()))
            c.execute("INSERT INTO habit_logs(habit_id,log_date,value,recorded_kind,recorded_goal,recorded_unit) VALUES('sleep',?,7.5,'quantity',7,'hours')",(logged.isoformat(),))
            c.execute("INSERT INTO habit_daily_logs(log_date,focused_minutes,break_minutes,scripture_done) VALUES(?,100,10,1)",(logged.isoformat(),))
            c.execute('PRAGMA user_version=1')
        return logged

    def test_v1_upgrade_is_backed_up_and_keeps_all_original_tables_and_statuses(self):
        logged=self.make_v1();original=fingerprint(self.path)
        with closing(sqlite3.connect(self.path)) as c:
            before={
                'habit_definitions':c.execute('SELECT id,name,kind,goal,unit,created_on,revision,created_at,updated_at,term,position FROM habit_definitions').fetchall(),
                'habit_logs':c.execute('SELECT habit_id,log_date,value,revision,created_at,updated_at,recorded_kind,recorded_goal,recorded_unit FROM habit_logs').fetchall(),
                'habit_daily_logs':c.execute('SELECT * FROM habit_daily_logs').fetchall(),
                'legacy_habit_metadata':c.execute('SELECT * FROM legacy_habit_metadata').fetchall(),
            }
        self.store=HabitStore(self.path)
        for table,rows in before.items():
            columns=[row[1] for row in self.store.connection.execute(f'PRAGMA table_info({table})')]
            if table=='habit_definitions':columns=[column for column in columns if column not in ('goal_mode','goal_max')]
            if table=='habit_logs':columns=[column for column in columns if column not in ('recorded_goal_mode','recorded_goal_max')]
            self.assertEqual([tuple(r) for r in self.store.connection.execute(f"SELECT {','.join(columns)} FROM {table}")],rows)
        h=next(h for h in self.store.list_habits() if h.id=='sleep')
        self.assertEqual(self.store.target_for_day(h,logged)['goal'],7)
        self.assertEqual(self.store.target_for_day(h,logged+timedelta(days=1))['goal'],8)
        self.assertEqual(self.store.get_day(logged).credited,110)
        backup=next(self.path.parent.glob('habits.before-v1-to-v3-*.sqlite3'))
        self.assertEqual(fingerprint(backup),original)
        self.assertEqual(self.store.connection.execute('PRAGMA user_version').fetchone()[0],3)

    def test_migration_failure_rolls_back_without_losing_original_records(self):
        self.make_v1();original=fingerprint(self.path)
        with patch('life_dashboard.habit_store.seed_target_history',side_effect=sqlite3.OperationalError('simulated migration error')):
            with self.assertRaises(sqlite3.OperationalError):HabitStore(self.path)
        self.assertEqual(fingerprint(self.path),original)

    def make_v2(self):
        self.store.close();self.path.unlink()
        created=self.today-timedelta(days=10);logged=self.today-timedelta(days=3)
        with closing(sqlite3.connect(self.path,isolation_level=None)) as c:
            c.executescript(V2_SCHEMA)
            for ident,name,kind,goal,unit in (
                ('study','Study Time','study',480,'minutes'),
                ('scripture','Scripture Study','check',1,'10-minute goal'),
                ('sleep','Sleep','quantity',9,'hours'),
                ('calories','Calorie Goal','quantity',2000,'calories'),
                ('protein','Protein Goal','quantity',150,'g'),
                ('sugar','Sugar Goal','quantity',20,'g'),
            ):
                c.execute('INSERT INTO habit_definitions(id,name,kind,goal,unit,created_on) VALUES(?,?,?,?,?,?)',(ident,name,kind,goal,unit,created.isoformat()))
                c.execute('INSERT INTO habit_targets VALUES(?,?,?,?,?)',(ident,created.isoformat(),kind,goal,unit))
                c.execute('INSERT INTO habit_logs(habit_id,log_date,value,recorded_kind,recorded_goal,recorded_unit) VALUES(?,?,?,?,?,?)',(ident,logged.isoformat(),goal,kind,goal,unit))
            # Saved target changes must survive even if an earlier log's recorded
            # snapshot differs from a subsequently revised effective target.
            c.execute("INSERT INTO habit_targets VALUES('sleep',?,'quantity',8,'hours')",(logged.isoformat(),))
            c.execute("INSERT INTO habit_targets VALUES('sleep',?,'quantity',10,'hours')",((self.today+timedelta(days=1)).isoformat(),))
            c.execute('INSERT INTO habit_daily_logs(log_date,focused_minutes,break_minutes,scripture_done) VALUES(?,100,10,1)',(logged.isoformat(),))
            c.execute("INSERT INTO legacy_habit_metadata VALUES('sleep','Original sleep name',1)")
        return logged

    def test_real_v2_upgrade_preserves_records_targets_and_supports_new_writes(self):
        logged=self.make_v2();original=fingerprint(self.path)
        with closing(sqlite3.connect(self.path)) as c:
            before={table:([row[1] for row in c.execute(f'PRAGMA table_info({table})')],c.execute(f'SELECT * FROM {table}').fetchall())
                    for table in ('habit_definitions','habit_logs','habit_daily_logs','habit_targets','legacy_habit_metadata')}
        self.store=HabitStore(self.path)
        for table,(columns,rows) in before.items():
            self.assertEqual([tuple(row) for row in self.store.connection.execute(f"SELECT {','.join(columns)} FROM {table}")],rows)
        self.assertEqual(self.store.connection.execute("SELECT goal_mode FROM habit_targets WHERE habit_id='scripture'").fetchone()[0],'check')
        sleep=next(h for h in self.store.list_habits() if h.id=='sleep')
        self.assertEqual(self.store.target_for_day(sleep,logged)['goal'],8)
        self.assertEqual(self.store.target_for_day(sleep,self.today+timedelta(days=1))['goal'],10)
        self.assertEqual(self.store.get_day(logged).credited,110)
        backup=next(self.path.parent.glob('habits.before-v2-to-v3-*.sqlite3'))
        self.assertEqual(fingerprint(backup),original)
        added=self.store.add_habit('Water','quantity',2,'liters')
        self.store.update_habit(added,added.name,3,'liters')
        self.store.close();self.store=HabitStore(self.path)
        water=next(h for h in self.store.list_habits() if h.id==added.id)
        self.assertEqual(self.store.target_for_day(water,self.today)['goal'],3)
        self.assertEqual(len(list(self.path.parent.glob('habits.before-v2-to-v3-*.sqlite3'))),1)

    def test_real_v2_macro_links_preserve_existing_ids_history_and_reopen(self):
        from life_dashboard.macro_store import MacroStore
        from life_dashboard.macro_service import MacroService
        logged=self.make_v2()
        self.store=HabitStore(self.path)
        history=[tuple(row) for row in self.store.connection.execute('SELECT * FROM habit_logs WHERE log_date=?',(logged.isoformat(),))]
        with closing(MacroStore(self.path.with_name('macro_tracker.sqlite3'))) as macros:
            service=MacroService(macros,self.store)
            self.assertEqual(service.links,{'calories':'calories','protein':'protein','added_sugar':'sugar'})
            banana=macros.list_foods('Banana')[0]
            service.add_entry(self.today-timedelta(days=1),banana)
            service.add_entry(self.today,banana,2)
            self.assertEqual([tuple(row) for row in self.store.connection.execute('SELECT * FROM habit_logs WHERE log_date=?',(logged.isoformat(),))],history)
        self.store.close();self.store=HabitStore(self.path)
        with closing(MacroStore(self.path.with_name('macro_tracker.sqlite3'))) as macros:
            service=MacroService(macros,self.store)
            self.assertEqual(len(self.store.list_habits()),6)
            self.assertEqual(macros.totals_for_date(self.today)['calories'],210)
            self.assertEqual(service.links['calories'],'calories')

    def test_real_v2_missing_macro_habits_can_be_initialized_after_upgrade(self):
        self.make_v2()
        with closing(sqlite3.connect(self.path,isolation_level=None)) as c:
            for table in ('habit_logs','habit_targets','habit_definitions'):
                c.execute(f"DELETE FROM {table} WHERE {'id' if table=='habit_definitions' else 'habit_id'} IN ('calories','protein','sugar')")
        self.store=HabitStore(self.path)
        linked=self.store.ensure_macro_habits(None)
        self.assertEqual(len(linked),3)
        for habit in linked.values():
            self.assertEqual(habit.created_on,self.today-timedelta(days=1))
            self.assertEqual(self.store.target_for_day(habit,habit.created_on)['goal_mode'],habit.goal_mode)


if __name__=='__main__':unittest.main()
