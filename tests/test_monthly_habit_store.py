"""History metadata, safe schema-5 upgrades, and confirmed deletion semantics."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from life_dashboard.calendar_store import ConflictError
from life_dashboard.habit_store import HabitStore
from life_dashboard.number_format import measurement


class MonthlyHabitStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / 'habits.sqlite3'
        self.today = date.today()
        self.store = HabitStore(self.path)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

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

    def test_two_decimal_formatting_is_presentation_only(self):
        self.assertEqual(measurement(.1+.2),'0.30')
        self.assertEqual(measurement(-.0000001),'0.00')
        self.assertEqual(measurement(1.005),'1.01')
        self.assertEqual(measurement(500/480*100),'104.17')
        habit=self.store.add_habit('Precise','quantity',8.123456789,'hours')
        self.store.set_habit_value(habit,self.today,8.123456789)
        self.assertEqual(measurement(self.store.habit_value(habit,self.today)),'8.12')
        self.assertEqual(self.store.habit_value(habit,self.today),8.123456789)

    def test_group_order_survives_restart_and_rejects_missing_or_wrong_group_ids(self):
        a=self.store.add_habit('Long A')
        b=self.store.add_habit('Short B',term='short')
        c=self.store.add_habit('Short C',term='short')
        self.store.reorder_habits('long',[a.id,'scripture','study'])
        self.store.reorder_habits('short',[c.id,b.id])
        expected=[a.id,'scripture','study',c.id,b.id]
        self.assertEqual([h.id for h in self.store.list_habits()],expected)
        with self.assertRaises(ConflictError):self.store.reorder_habits('long',[a.id,b.id,'study'])
        self.store.close();self.store=HabitStore(self.path)
        self.assertEqual([h.id for h in self.store.list_habits()],expected)


if __name__ == '__main__':
    unittest.main()
