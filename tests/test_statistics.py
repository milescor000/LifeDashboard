"""Current-year calculations, correction refresh, retention, and UI regressions."""
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from life_dashboard.habit_store import HabitStore
from life_dashboard.habit_app import HabitWindow, STYLE
from life_dashboard.statistics_service import StatisticsService, current_year_periods, period_start
from life_dashboard.statistics_store import StatisticsStore
from life_dashboard.storage_migration import fingerprint


class StatisticsTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.habits=HabitStore(self.root/'habits.sqlite3')
        self.statistics=StatisticsStore(self.root/'statistics.sqlite3')
        self.service=StatisticsService(self.statistics,self.habits)
        self.today=date(2026,1,6)

    def tearDown(self):
        self.statistics.close();self.habits.close();self.temp.cleanup()

    def habit(self,name,kind='quantity',goal=8,unit='hours',created=date(2026,1,4),**kwargs):
        habit=self.habits.add_habit(name,kind,goal,unit,**kwargs)
        self.habits.connection.execute('UPDATE habit_definitions SET created_on=? WHERE id=?',(created.isoformat(),habit.id))
        self.habits.connection.execute('UPDATE habit_targets SET effective_date=? WHERE habit_id=?',(created.isoformat(),habit.id))
        return self.habits._habit(habit.id)

    def log(self,habit,day,value,**recorded):
        target=self.habits.target_for_day(habit,day);target.update(recorded)
        self.habits.connection.execute('''INSERT OR REPLACE INTO habit_logs
            (habit_id,log_date,value,recorded_kind,recorded_goal,recorded_goal_mode,recorded_goal_max,recorded_unit)
            VALUES(?,?,?,?,?,?,?,?)''',(habit.id,day.isoformat(),value,target['kind'],target['goal'],target['goal_mode'],target['goal_max'],target['unit']))

    def summary(self,habit,period='week'):
        return self.statistics.summaries(period,period_start(self.today,period))[habit.id]

    def test_completion_tracks_all_days_but_averages_only_nonzero_values(self):
        sleep=self.habit('Sleep');check=self.habit('Read','check',1,'')
        self.log(sleep,date(2026,1,4),8);self.log(sleep,date(2026,1,5),12)
        self.log(check,date(2026,1,4),1);self.log(check,date(2026,1,5),0)
        later=self.habit('Later',created=date(2026,1,5))
        future=self.habit('Future',created=date(2026,1,8))
        self.service.refresh(self.today)
        row=self.summary(sleep)
        self.assertEqual((row['completed'],row['tracked']),(2,3))
        self.assertAlmostEqual(row['completion_percent'],200/3)
        self.assertAlmostEqual(row['numeric_averages'][0]['average'],10)
        self.assertEqual(row['numeric_averages'][0]['days'],2)
        self.assertEqual(self.summary(check)['numeric_averages'],[])
        self.assertEqual(self.summary(check)['completed'],1)
        self.assertEqual(self.summary(later)['tracked'],2)
        self.assertIsNone(self.summary(future)['completion_percent'])
        self.assertEqual(self.summary(future)['tracked'],0)

    def test_zero_logged_maximum_is_met_but_missing_day_is_not(self):
        sugar=self.habit('Sugar','quantity',20,'g',goal_mode='max')
        self.log(sugar,date(2026,1,4),0)
        self.service.refresh(self.today)
        self.assertEqual((self.summary(sugar)['completed'],self.summary(sugar)['tracked']),(1,3))
        self.assertEqual(self.summary(sugar)['numeric_averages'],[])

    def test_snapshot_targets_and_incompatible_units_keep_their_meaning(self):
        habit=self.habit('Practice')
        self.log(habit,date(2026,1,4),7,goal=7)
        self.log(habit,date(2026,1,5),20,goal=10,unit='pages')
        self.service.refresh(self.today)
        row=self.summary(habit)
        self.assertEqual(row['completed'],2)
        self.assertEqual(row['numeric_averages'],[{'unit':'hours','days':1,'average':7},{'unit':'pages','days':1,'average':20}])

    def test_study_uses_focus_plus_logged_breaks_in_hours(self):
        self.habits.connection.execute("UPDATE habit_definitions SET created_on='2026-01-06' WHERE id='study'")
        self.habits.connection.execute("UPDATE habit_targets SET effective_date='2026-01-06' WHERE habit_id='study'")
        self.habits.connection.execute("INSERT INTO habit_daily_logs(log_date,focused_minutes,break_minutes) VALUES('2026-01-06',450,30)")
        self.service.refresh(self.today)
        study=self.habits._habit('study')
        self.assertEqual(self.summary(study)['completion_percent'],100)
        self.assertEqual(self.summary(study)['numeric_averages'],[{'unit':'hours','days':1,'average':8}])

    def test_period_boundaries_sunday_leap_month_and_year(self):
        self.assertEqual(period_start(date(2026,1,6),'week'),date(2026,1,4))
        periods=list(current_year_periods(date(2026,1,6)))
        self.assertEqual(periods[:2],[('week',date(2026,1,1),date(2026,1,3)),('week',date(2026,1,4),date(2026,1,6))])
        feb=next(row for row in current_year_periods(date(2024,3,1)) if row[:2]==('month',date(2024,2,1)))
        self.assertEqual(feb[2],date(2024,2,29))

    def test_refresh_corrections_and_restart_retain_precision(self):
        habit=self.habit('Sleep',created=self.today)
        self.log(habit,self.today,8.123456789)
        self.service.refresh(self.today)
        with patch.object(self.statistics,'replace_summaries',wraps=self.statistics.replace_summaries) as save:
            self.service.refresh(self.today);save.assert_not_called()
        self.log(habit,self.today,9.987654321)
        self.service.refresh(self.today)
        self.statistics.close();self.statistics=StatisticsStore(self.root/'statistics.sqlite3')
        self.assertEqual(self.summary(habit)['numeric_averages'][0]['average'],9.987654321)
        self.service=StatisticsService(self.statistics,self.habits)
        self.service.refresh(self.today)
        # Changes through a second app connection must also invalidate summaries.
        with closing(HabitStore(self.habits.path)) as second:
            second.connection.execute('UPDATE habit_logs SET value=11 WHERE habit_id=?',(habit.id,))
        self.service.refresh(self.today)
        self.assertEqual(self.summary(habit)['numeric_averages'][0]['average'],11)
        self.statistics.validate()

    def test_annual_reset_only_removes_derived_statistics(self):
        habit=self.habit('Sleep',created=date(2025,12,31))
        self.log(habit,date(2025,12,31),8)
        self.service.refresh(date(2025,12,31))
        original=fingerprint(self.habits.path)
        self.service.refresh(date(2026,1,1))
        self.assertEqual(fingerprint(self.habits.path),original)
        self.assertEqual(self.statistics.connection.execute('SELECT calendar_year FROM statistics_state').fetchone()[0],2026)
        self.assertEqual(self.statistics.connection.execute("SELECT count(*) FROM habit_statistics WHERE period_start<'2026-01-01'").fetchone()[0],0)
        rows=self.statistics.summaries('year',date(2026,1,1))
        self.assertEqual((rows[habit.id]['completed'],rows[habit.id]['tracked']),(0,1))
        self.statistics.validate()

    def test_deleted_habits_are_removed_from_saved_summaries(self):
        habit=self.habit('Sleep')
        self.service.refresh(self.today)
        self.habits.delete_habit(habit);self.service.refresh(self.today)
        self.assertNotIn(habit.id,self.statistics.summaries('week',period_start(self.today,'week')))

    def test_period_averages_exclude_other_periods_and_zero_without_mutating_logs(self):
        self.today=date(2026,3,10)
        habit=self.habit('Period values',goal=10,created=date(2026,1,1))
        for day,value in ((date(2026,1,20),10),(date(2026,2,20),20),
                          (date(2026,3,1),30),(date(2026,3,8),40),
                          (date(2026,3,9),0),(date(2026,3,10),60)):
            self.log(habit,day,value)
        before=fingerprint(self.habits.path)
        self.service.refresh(self.today)
        self.assertEqual(self.summary(habit,'week')['numeric_averages'][0]['average'],50)
        self.assertAlmostEqual(self.summary(habit,'month')['numeric_averages'][0]['average'],130/3)
        self.assertEqual(self.summary(habit,'year')['numeric_averages'][0]['average'],32)
        self.assertEqual((self.summary(habit,'week')['completed'],self.summary(habit,'week')['tracked']),(2,3))
        self.assertEqual(fingerprint(self.habits.path),before)
        self.statistics.close();self.statistics=StatisticsStore(self.root/'statistics.sqlite3')
        self.assertEqual(self.summary(habit,'week')['numeric_averages'][0]['average'],50)

    def test_legacy_up_to_date_cache_is_accepted_then_removed_from_new_summaries(self):
        self.habit('Sleep')
        self.service.refresh(self.today)
        self.statistics.connection.execute('''INSERT INTO habit_statistics
            SELECT habit_id,'up_to_date',period_start,period_end,completed,tracked,completion_percent,numeric_averages
            FROM habit_statistics WHERE period='year' ''')
        self.statistics.validate()
        before=fingerprint(self.habits.path)
        StatisticsService(self.statistics,self.habits).refresh(self.today)
        self.assertEqual(self.statistics.connection.execute("SELECT count(*) FROM habit_statistics WHERE period='up_to_date'").fetchone()[0],0)
        self.assertEqual(fingerprint(self.habits.path),before)


class StatisticsUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.store=HabitStore(self.root/'habits.sqlite3')
        self.app.setStyleSheet(STYLE)
        self.window=HabitWindow(self.store);self.window.resize(1180,760);self.window.show();self.app.processEvents()
        self.guard=patch('life_dashboard.habit_app.QMessageBox.critical',side_effect=AssertionError('Unexpected data error'))
        self.guard.start();self.addCleanup(self.guard.stop)

    def tearDown(self):
        self.window.close();self.window.deleteLater();self.app.processEvents();self.store.close();self.temp.cleanup()

    def test_failed_today_and_missed_day_show_matching_red_boxes_and_x(self):
        today=date.today();yesterday=today-timedelta(days=1)
        locked=today-timedelta(days=2)
        self.store.connection.execute("UPDATE habit_definitions SET created_on=? WHERE id='scripture'",(locked.isoformat(),))
        self.window.navigate(2);panel=self.window.habits
        row=next(i for i,h in enumerate(panel.habits) if h.id=='scripture')
        panel.cell_clicked(row,today.day-1)
        menu=panel.active_check_menu
        next(action for action in menu.actions() if action.text()=='Failed').trigger();menu.close();self.app.processEvents()
        failed=panel.grid.item(row,today.day-1)
        self.assertEqual(failed.text(),'×')
        self.assertEqual(failed.foreground().color().name(),'#ff5c67')
        self.assertEqual(failed.data(Qt.ItemDataRole.UserRole)['status'],'missed')
        self.assertEqual(panel.records['scripture',today]['value'],0)
        study_row=next(i for i,h in enumerate(panel.habits) if h.id=='study')
        self.assertIn('○',panel.grid.item(study_row,today.day-1).text())
        if yesterday.month==today.month:
            self.assertEqual(panel.grid.item(row,yesterday.day-1).text(),'○')
        panel.anchor=locked.replace(day=1);panel.refresh()
        missed=panel.grid.item(row,locked.day-1)
        self.assertEqual(missed.text(),'×')
        self.assertEqual(missed.foreground().color().name(),'#ff5c67')
        panel.current_month()
        panel.cell_clicked(row,today.day-1);menu=panel.active_check_menu
        next(action for action in menu.actions() if action.text()=='Completed').trigger();menu.close();self.app.processEvents()
        self.assertEqual(panel.grid.item(row,today.day-1).text(),'✓')

    def test_food_name_is_widest_column_at_minimum_window_size(self):
        self.window.navigate(3)
        panel=self.window.macro_tracker;panel.search.setText('Banana');panel.add_entry_button.click();self.app.processEvents()
        self.assertTrue(all(panel.entries.columnWidth(0)>panel.entries.columnWidth(i) for i in range(1,5)))

    def test_statistics_tab_periods_refresh_and_two_decimal_values(self):
        self.window.navigate_by_name('Statistics');panel=self.window.statistics
        self.assertEqual(self.window.pages.currentIndex(),4)
        self.window.perform_habit(lambda:self.store.log_focus(date.today()))
        for index in range(3):
            panel.period.setCurrentIndex(index);self.app.processEvents()
            self.assertEqual(panel.table.rowCount(),len(self.store.list_habits()))
            self.assertEqual(panel.table.item(0,2).text(),'0.00%')
            self.assertIn('hours',panel.table.item(0,3).text())
        self.assertEqual(self.window.statistics_store.path.name,'statistics.sqlite3')
        self.assertTrue((self.root/'statistics.sqlite3').is_file())

    def test_highest_lowest_and_ties_in_every_view(self):
        today=date.today()
        for index in range(3):
            panel=self.window.statistics
            panel.period.setCurrentIndex(index)
            with patch.object(self.window.statistics_service,'refresh'):
                original=self.window.statistics_store.summaries
                for percentages in ((100,100,50,0,0),(25,25,25,25,25)):
                    rows=original(panel.period.currentData(),period_start(today,panel.period.currentData()))
                    for habit,value in zip(self.store.list_habits(),percentages):
                        rows[habit.id]['completion_percent']=value
                    with patch.object(self.window.statistics_store,'summaries',return_value=rows):
                        panel.refresh()
                    for row,value in enumerate(percentages):
                        roles=panel.table.item(row,2).data(Qt.ItemDataRole.UserRole)
                        self.assertEqual(roles,{'highest':value==max(percentages),'lowest':value==min(percentages)})
                        if value in (max(percentages),min(percentages)):
                            self.assertTrue(panel.table.item(row,2).font().bold())
                    self.assertEqual(panel.table.horizontalHeaderItem(3).text(),panel.period.currentText()+' average')
                rows=original(panel.period.currentData(),period_start(today,panel.period.currentData()))
                for row in rows.values():row['completion_percent']=None
                with patch.object(self.window.statistics_store,'summaries',return_value=rows):panel.refresh()
                self.assertTrue(all(panel.table.item(row,2).data(Qt.ItemDataRole.UserRole) is None for row in range(panel.table.rowCount())))


if __name__=='__main__':unittest.main()
