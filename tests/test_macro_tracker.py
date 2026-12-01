"""Macro database, date limits, goal history, and Habits integration."""
from datetime import date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import sqlite3

from PySide6.QtWidgets import QApplication

from life_dashboard.habit_store import HabitStore
from life_dashboard.macro_store import DEFAULT_GOALS,INITIAL_FOODS,MacroGoals,MacroStore
from life_dashboard.macro_service import MacroService
from life_dashboard.habit_app import HabitWindow


class MacroTrackerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name);self.today=date.today()
        self.habits=HabitStore(self.root/'habits.sqlite3')
        self.macros=MacroStore(self.root/'macro_tracker.sqlite3')
        self.service=MacroService(self.macros,self.habits)

    def tearDown(self):
        self.macros.close();self.habits.close();self.temp.cleanup()

    def test_workbook_foods_goals_and_food_crud(self):
        self.assertEqual(len(self.macros.list_foods()),len(INITIAL_FOODS))
        self.assertEqual(self.macros.goals_for_date(self.today),MacroGoals(*DEFAULT_GOALS))
        food=self.macros.add_food('Example serving',100,5,3)
        self.assertEqual([item.name for item in self.macros.list_foods('Example')],['Example serving'])
        updated=self.macros.update_food(food.id,'Example serving (2 pieces)',120,6,4)
        self.assertEqual((updated.calories,updated.protein,updated.added_sugar),(120,6,4))
        self.macros.delete_food(food.id)
        self.assertEqual(self.macros.list_foods('Example'),[])

    def test_serving_amount_edit_delete_and_zero_food_stays_logged(self):
        banana=self.macros.list_foods('Banana')[0]
        entry=self.service.add_entry(self.today,banana,1.5)
        totals=self.macros.totals_for_date(self.today)
        self.assertEqual(totals,{'calories':157.5,'protein':1.5,'added_sugar':0.0})
        self.service.update_entry(entry.id,self.today,2)
        self.assertEqual(self.macros.totals_for_date(self.today)['calories'],210)
        # A zero-nutrient food is a real logged entry and has a habit record.
        soda=self.macros.list_foods('Coke Zero')[0]
        zero=self.service.add_entry(self.today,soda,1)
        self.assertEqual(self.macros.totals_for_date(self.today)['added_sugar'],0)
        sugar=next(h for h in self.habits.list_habits() if h.name=='Sugar Goal')
        self.assertIsNotNone(self.habits.connection.execute('SELECT 1 FROM habit_logs WHERE habit_id=? AND log_date=?',(sugar.id,self.today.isoformat())).fetchone())
        self.service.delete_entry(zero.id,self.today)
        self.service.delete_entry(entry.id,self.today)
        self.assertEqual(self.macros.entries_for_date(self.today),[])
        self.assertIsNone(self.habits.connection.execute('SELECT 1 FROM habit_logs WHERE habit_id=? AND log_date=?',(sugar.id,self.today.isoformat())).fetchone())

    def test_today_yesterday_only_and_habits_follow_entries_and_goal_changes(self):
        yesterday=self.today-timedelta(days=1)
        banana=self.macros.list_foods('Banana')[0]
        old=self.service.add_entry(yesterday,banana,1)
        calories=next(h for h in self.habits.list_habits() if h.name=='Calorie Goal')
        old_log=self.habits.connection.execute('SELECT * FROM habit_logs WHERE habit_id=? AND log_date=?',(calories.id,yesterday.isoformat())).fetchone()
        self.assertEqual(old_log['value'],105)
        current=self.service.add_entry(self.today,banana,1)
        with self.assertRaises(ValueError):self.service.add_entry(self.today-timedelta(days=2),banana)
        with self.assertRaises(ValueError):self.service.add_entry(self.today+timedelta(days=1),banana)
        revised=MacroGoals(100,200,1,10)
        self.service.set_goals(revised)
        today_log=self.habits.connection.execute('SELECT * FROM habit_logs WHERE habit_id=? AND log_date=?',(calories.id,self.today.isoformat())).fetchone()
        self.assertEqual((today_log['recorded_goal'],today_log['recorded_goal_max']),(100,200))
        old_after=self.habits.connection.execute('SELECT * FROM habit_logs WHERE habit_id=? AND log_date=?',(calories.id,yesterday.isoformat())).fetchone()
        self.assertEqual((old_after['recorded_goal'],old_after['recorded_goal_max']),(1900,2100))
        self.service.update_entry(old.id,yesterday,2)
        self.assertEqual(self.macros.totals_for_date(yesterday)['calories'],210)
        self.assertEqual(self.habits.connection.execute('SELECT value FROM habit_logs WHERE habit_id=? AND log_date=?',(calories.id,yesterday.isoformat())).fetchone()['value'],210)
        with self.assertRaises(ValueError):self.service.update_entry(old.id,self.today-timedelta(days=2),1)

    def test_macro_habits_link_existing_rows_without_duplicates(self):
        names=[h.name for h in self.habits.list_habits()]
        self.assertEqual(names.count('Calorie Goal'),1)
        self.assertEqual(names.count('Protein Goal'),1)
        self.assertEqual(names.count('Sugar Goal'),1)
        self.assertEqual(self.macros.connection.execute('SELECT count(*) FROM macro_habit_links').fetchone()[0],3)
        # Reopening service reuses the persisted links and habit definitions.
        MacroService(self.macros,self.habits)
        self.assertEqual([h.name for h in self.habits.list_habits()].count('Calorie Goal'),1)

    def test_yesterday_food_does_not_backdate_existing_habits(self):
        # These represent pre-existing habits created today, rather than the
        # missing-row initialization that deliberately starts yesterday.
        for ident in self.service.links.values():
            self.habits.connection.execute('UPDATE habit_definitions SET created_on=? WHERE id=?',(self.today.isoformat(),ident))
            self.habits.connection.execute('UPDATE habit_targets SET effective_date=? WHERE habit_id=?',(self.today.isoformat(),ident))
        yesterday=self.today-timedelta(days=1)
        banana=self.macros.list_foods('Banana')[0]
        self.service.add_entry(yesterday,banana)
        self.assertEqual(self.macros.totals_for_date(yesterday)['calories'],105)
        for ident in self.service.links.values():
            self.assertIsNone(self.habits.connection.execute('SELECT 1 FROM habit_logs WHERE habit_id=? AND log_date=?',(ident,yesterday.isoformat())).fetchone())
            self.assertEqual(self.habits.connection.execute('SELECT created_on FROM habit_definitions WHERE id=?',(ident,)).fetchone()[0],self.today.isoformat())
        self.service.add_entry(self.today,banana)
        for ident in self.service.links.values():
            self.assertIsNotNone(self.habits.connection.execute('SELECT 1 FROM habit_logs WHERE habit_id=? AND log_date=?',(ident,self.today.isoformat())).fetchone())

    def test_startup_error_shows_one_dialog_with_the_failing_owner_path(self):
        from life_dashboard.habit_app import main
        with patch('life_dashboard.habit_app.QApplication',return_value=self.app), \
             patch('life_dashboard.habit_app.sys.argv',['life-dashboard']), \
             patch('life_dashboard.habit_app.database_path',return_value=self.root/'calendar.sqlite3'), \
             patch('life_dashboard.habit_app.CalendarStore') as calendar, \
             patch('life_dashboard.habit_app.HabitStore',side_effect=sqlite3.IntegrityError('simulated failure')), \
             patch('life_dashboard.habit_app.QMessageBox.critical') as critical:
            self.assertEqual(main(),1)
            calendar.return_value.close.assert_called_once()
            critical.assert_called_once()
            self.assertIn(f"Habits: {self.root/'habits.sqlite3'}",critical.call_args.args[2])

    def test_tab_search_log_correct_yesterday_and_adjust_goals(self):
        window=HabitWindow(self.habits);self.addCleanup(window.close)
        panel=window.macro_tracker
        self.assertEqual(window.pages.widget(3),panel)
        self.assertEqual(panel.findChild(__import__('PySide6').QtWidgets.QLabel).text(),'Macro Tracker')
        panel.search.setText('Banana')
        self.assertEqual(panel.results.count(),1)
        panel.amount.load(1.5);panel.add_entry_button.click()
        self.assertEqual(panel.entry_rows[0].food_name,'Banana')
        row=panel.entries.currentRow();panel.entries.setCurrentCell(0,0)
        with patch('life_dashboard.macro_tracker.QInputDialog.getDouble',return_value=(2.0,True)):
            panel.edit_entry()
        self.assertEqual(self.macros.totals_for_date(self.today)['calories'],210)
        panel.select_day(self.today-timedelta(days=1));panel.search.setText('Banana');panel.add_entry_button.click()
        self.assertEqual(len(self.macros.entries_for_date(self.today-timedelta(days=1))),1)
        selected=panel.day
        panel.select_day(self.today-timedelta(days=2));self.assertEqual(panel.day,selected)
        panel.select_day(self.today+timedelta(days=1));self.assertEqual(panel.day,selected)
        panel.select_day(self.today)
        panel.cal_min.load(200);panel.cal_max.load(300);panel.protein_goal.load(1);panel.sugar_goal.load(10)
        panel.save_goals()
        calorie=next(h for h in self.habits.list_habits() if h.name=='Calorie Goal')
        record=self.habits.connection.execute('SELECT * FROM habit_logs WHERE habit_id=? AND log_date=?',(calorie.id,self.today.isoformat())).fetchone()
        self.assertEqual((record['recorded_goal'],record['recorded_goal_max']),(200,300))
        self.assertEqual([h.name for h in self.habits.list_habits()].count('Calorie Goal'),1)

    def test_midnight_selects_new_day_and_keeps_previous_food_history(self):
        window=HabitWindow(self.habits);self.addCleanup(window.close)
        panel=window.macro_tracker
        banana=self.macros.list_foods('Banana')[0]
        entry=self.service.add_entry(self.today,banana,1)
        window.navigate(3)
        self.assertEqual(len(panel.entry_rows),1)
        following=self.today+timedelta(days=1)
        class FollowingDate(date):
            @classmethod
            def today(cls):return following
        with patch('life_dashboard.habit_app.date',FollowingDate), \
             patch('life_dashboard.macro_tracker.date',FollowingDate), \
             patch('life_dashboard.habit_management.date',FollowingDate), \
             patch('life_dashboard.statistics.date',FollowingDate):
            window.check_day()
            self.assertEqual(panel.day,following)
            self.assertEqual(panel.entries.rowCount(),0)
            self.assertIn('No food entries',panel.summary.text())
            self.assertEqual(self.macros.entries_for_date(self.today)[0].id,entry.id)
            panel.select_day(self.today)
            self.assertEqual(len(panel.entry_rows),1)
            self.assertFalse(panel.save_goals_button.isEnabled())
            self.service.update_entry(entry.id,self.today,2)
            panel.refresh()
            self.assertEqual(self.macros.totals_for_date(self.today)['calories'],210)

    def test_midnight_replaces_an_open_yesterday_view_without_deleting_either_day(self):
        window=HabitWindow(self.habits);self.addCleanup(window.close)
        panel=window.macro_tracker
        banana=self.macros.list_foods('Banana')[0]
        self.service.add_entry(self.today-timedelta(days=1),banana)
        panel.select_day(self.today-timedelta(days=1))
        following=self.today+timedelta(days=1)
        class FollowingDate(date):
            @classmethod
            def today(cls):return following
        with patch('life_dashboard.macro_tracker.date',FollowingDate):
            panel.refresh()
            self.assertEqual(panel.day,following)
            self.assertEqual(panel.entry_rows,[])
        self.assertEqual(len(self.macros.entries_for_date(self.today-timedelta(days=1))),1)

    def test_midnight_during_edit_or_delete_targets_the_original_food_date(self):
        from PySide6.QtWidgets import QMessageBox
        window=HabitWindow(self.habits);self.addCleanup(window.close)
        panel=window.macro_tracker;banana=self.macros.list_foods('Banana')[0]
        self.service.add_entry(self.today,banana)
        panel.refresh();panel.entries.setCurrentCell(0,0)
        following=self.today+timedelta(days=1)
        class FollowingDate(date):
            @classmethod
            def today(cls):return following
        def edit_answer(*args):
            panel.refresh()
            return 2.0,True
        with patch('life_dashboard.macro_tracker.date',FollowingDate), \
             patch('life_dashboard.macro_tracker.QInputDialog.getDouble',side_effect=edit_answer), \
             patch('life_dashboard.macro_tracker.QMessageBox.warning',side_effect=AssertionError('Unexpected save error')):
            panel.edit_entry()
            self.assertEqual(panel.day,following)
            self.assertEqual(panel.entry_rows,[])
            self.assertEqual(self.macros.totals_for_date(self.today)['calories'],210)
        panel.observed_day=self.today;panel.day=self.today;panel.refresh();panel.entries.setCurrentCell(0,0)
        def delete_answer(*args):
            panel.refresh()
            return QMessageBox.StandardButton.Yes
        with patch('life_dashboard.macro_tracker.date',FollowingDate), \
             patch('life_dashboard.macro_tracker.QMessageBox.question',side_effect=delete_answer), \
             patch('life_dashboard.macro_tracker.QMessageBox.warning',side_effect=AssertionError('Unexpected delete error')):
            panel.delete_entry()
            self.assertEqual(panel.day,following)
        self.assertEqual(self.macros.entries_for_date(self.today),[])


if __name__=='__main__':unittest.main()
