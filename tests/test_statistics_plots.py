"""Plot aggregation, current-year boundaries, UI refresh, and retained notes."""
from datetime import date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCharts import QCategoryAxis
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication,QGroupBox,QPlainTextEdit

from life_dashboard.habit_app import HabitWindow,STYLE
from life_dashboard.habit_store import HabitStore
from life_dashboard.statistics_service import StatisticsService
from life_dashboard.statistics_store import StatisticsStore
from life_dashboard.statistics_plots import timestamp
from life_dashboard.storage_migration import fingerprint


class PlotDataTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.habits=HabitStore(self.root/'habits.sqlite3');self.stats=StatisticsStore(self.root/'statistics.sqlite3')
        self.service=StatisticsService(self.stats,self.habits)
        # Keep built-in definitions out of these fixed-date denominators.
        self.habits.connection.execute("UPDATE habit_definitions SET created_on='2030-01-01'")
        self.habits.connection.execute("UPDATE habit_targets SET effective_date='2030-01-01'")
    def tearDown(self):self.stats.close();self.habits.close();self.temp.cleanup()
    def habit(self,name,start):
        h=self.habits.add_habit(name,'check',1,'')
        self.habits.connection.execute('UPDATE habit_definitions SET created_on=? WHERE id=?',(start.isoformat(),h.id))
        self.habits.connection.execute('UPDATE habit_targets SET effective_date=? WHERE habit_id=?',(start.isoformat(),h.id))
        return self.habits._habit(h.id)
    def log(self,h,day,value):
        self.habits.connection.execute('''INSERT INTO habit_logs
            (habit_id,log_date,value,recorded_kind,recorded_goal,recorded_goal_mode,recorded_unit)
            VALUES(?,?,?,'check',1,'check','')''',(h.id,day.isoformat(),value))

    def test_combined_weights_tracked_days_and_matches_individual_counts(self):
        start=date(2026,1,4);today=date(2026,1,7)
        first=self.habit('Four days',start);second=self.habit('One day',today)
        for offset in range(4):self.log(first,start+timedelta(days=offset),1)
        self.log(second,today,0);before=fingerprint(self.habits.path);self.service.refresh(today)
        for period in ('week','month'):
            combined=next(row for row in self.stats.completion_trend(period) if row['start']<=today<=row['end'])
            self.assertEqual((combined['completed'],combined['tracked'],combined['percent']),(4,5,80))
            individual=self.stats.completion_trend(period,first.id)[-1]
            self.assertEqual((individual['completed'],individual['tracked'],individual['percent']),(4,4,100))
            self.assertEqual(self.stats.completion_trend(period,second.id)[-1]['percent'],0)
        self.assertEqual(fingerprint(self.habits.path),before)

    def test_partial_first_week_and_no_data_are_distinct_from_zero(self):
        habit=self.habit('Later',date(2026,1,4));self.service.refresh(date(2026,1,6))
        points=self.stats.completion_trend('week',habit.id)
        self.assertEqual((points[0]['start'],points[0]['end'],points[0]['tracked'],points[0]['percent']),
                         (date(2026,1,1),date(2026,1,3),0,None))
        self.assertEqual((points[1]['tracked'],points[1]['percent']),(3,0))
        self.assertEqual(self.stats.completion_trend('month',habit.id)[0]['end'],date(2026,1,6))
        self.assertEqual(self.stats.completion_trend('week','missing'),[])
        with self.assertRaises(ValueError):self.stats.completion_trend('year')

    def test_leap_year_full_calendar_and_new_year_reset_preserve_original_history(self):
        habit=self.habit('Every day',date(2028,1,1));self.log(habit,date(2028,2,29),1)
        before=fingerprint(self.habits.path);self.service.refresh(date(2028,12,31))
        self.assertEqual(len(self.stats.completion_trend('month',habit.id)),12)
        self.assertEqual(len(self.stats.completion_trend('week',habit.id)),54)
        self.assertEqual(sum(row['tracked'] for row in self.stats.completion_trend('month',habit.id)),366)
        self.service.refresh(date(2029,1,1))
        points=self.stats.completion_trend('week',habit.id)
        self.assertEqual(len(points),1);self.assertEqual(points[0]['start'],date(2029,1,1))
        self.assertEqual((points[0]['tracked'],points[0]['percent']),(1,0))
        self.assertEqual(fingerprint(self.habits.path),before)


class PlotUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=TemporaryDirectory();self.store=HabitStore(Path(self.temp.name)/'habits.sqlite3')
        self.app.setStyleSheet(STYLE);self.window=HabitWindow(self.store);self.window.resize(1180,760);self.window.show();self.app.processEvents()
    def tearDown(self):
        self.window.close();self.window.deleteLater();self.app.processEvents();self.store.close();self.temp.cleanup()

    def open_plots(self):
        self.window.navigate_by_name('Statistics');self.window.statistics.views.setCurrentIndex(1)
        self.app.processEvents();return self.window.statistics.plots

    def test_both_frequencies_individual_and_combined_use_saved_summaries_and_full_year_axes(self):
        panel=self.open_plots();today=date.today()
        self.assertEqual(panel.habit.itemText(0),'All habits combined')
        self.assertEqual(panel.habit.count(),len(self.store.list_habits())+1)
        for selection in range(panel.habit.count()):
            panel.habit.setCurrentIndex(selection)
            for frequency in range(2):
                panel.frequency.setCurrentIndex(frequency)
                rows=[row for row in self.window.statistics_store.completion_trend(panel.frequency.currentData(),panel.habit.currentData()) if row['tracked']]
                created=panel.creation_dates.get(panel.habit.currentData()) if panel.habit.currentData() else min(panel.creation_dates.values())
                self.assertEqual(panel.points,[{**row,'start':max(row['start'],created)} for row in rows])
                chart=panel.chart.chart();series=chart.series()[0]
                self.assertEqual(series.count(),len(rows))
                self.assertTrue(all(row['start'].year==today.year and row['end']<=today for row in rows))
                axis=chart.axes(Qt.Orientation.Vertical)[0]
                self.assertEqual((axis.min(),axis.max()),(0,100))
                dates=next(axis for axis in chart.axes() if isinstance(axis,QCategoryAxis))
                self.assertEqual((dates.min(),dates.max()),(timestamp(date(today.year,1,1)),timestamp(date(today.year,12,31))))
                self.assertEqual(dates.categoriesLabels(),['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'])
                self.assertEqual(dates.endValue('Dec'),timestamp(date(today.year,12,1)))

    def test_correction_refreshes_plot_and_future_habit_has_no_fake_points(self):
        habit=self.store.add_habit('Read','check',1,'');panel=self.open_plots()
        panel.habit.setCurrentIndex(panel.habit.findData(habit.id))
        self.window.perform_habit(lambda:self.store.set_habit_value(habit,date.today(),1))
        self.assertEqual(panel.points[-1]['percent'],100)
        self.window.perform_habit(lambda:self.store.set_habit_value(habit,date.today(),0))
        self.assertEqual(panel.points[-1]['percent'],0)
        future=date.today()+timedelta(days=1)
        self.store.connection.execute('UPDATE habit_definitions SET created_on=? WHERE id=?',(future.isoformat(),habit.id))
        self.window.refresh_all()
        self.assertEqual(panel.points,[]);self.assertIn('No tracked days',panel.message.text())
        self.assertEqual(panel.chart.chart().series()[0].count(),0)

    def test_removing_notes_tab_keeps_exact_saved_text_and_existing_gifts_budget(self):
        panel=self.window.wishlists;store=self.window.wishlists_store
        person=store.add_profile('Alice');text='  Original notes\n\nUnicode — gift ideas\n'
        person=store.save_notes(person,text);general=store.categories(person.id)[0]['id']
        store.save_item(person,general,'A book',1230);person=store.get_profile(person.id)
        store.save_budget(person,5000);before=fingerprint(store.path)
        panel.refresh();self.assertEqual([panel.sections.tabText(i) for i in range(panel.sections.count())],['Gift ideas','Budget'])
        self.assertEqual(panel.findChildren(QPlainTextEdit),[]);self.assertEqual(fingerprint(store.path),before)
        self.assertEqual(store.get_profile(person.id).notes,text)
        self.assertEqual(store.budget(person.id)['amount'],5000)
        self.window.close();self.window.deleteLater();self.app.processEvents()
        self.window=HabitWindow(self.store);self.window.show()
        self.assertEqual(self.window.wishlists_store.get_profile(person.id).notes,text)
        self.assertEqual(len(self.window.wishlists_store.items(person.id)),1)

    def test_todo_preview_is_a_bordered_group_and_fits_supported_window(self):
        widget=self.window.todo_preview
        self.assertIsInstance(widget,QGroupBox);self.assertEqual(widget.title(),'To-Do')
        for index in range(5):self.window.todo_store.add(f'Task {index}')
        self.window.refresh_dashboard();self.app.processEvents()
        self.assertEqual(len(widget.tasks),5)
        self.assertLessEqual(widget.mapTo(self.window,widget.rect().bottomRight()).y(),self.window.height())


if __name__=='__main__':unittest.main()
