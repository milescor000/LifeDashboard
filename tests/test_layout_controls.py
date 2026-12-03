"""User-visible layout management, headings, paths, and recovery on temporary data."""
from datetime import date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication,QLabel,QPushButton,QMessageBox
from life_dashboard.habit_app import HabitWindow,STYLE
from life_dashboard.habit_store import HabitStore
from life_dashboard.layout_controls import ManageTabs,ArrangeWidgets
from life_dashboard.habit_management import HabitEditor
from life_dashboard.recovery_ui import RecoveryDialog
from life_dashboard.data_recovery import create_backup


class LayoutControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.store=HabitStore(self.root/'habits.sqlite3')
        self.app.setStyleSheet(STYLE);self.window=HabitWindow(self.store);self.window.show();self.app.processEvents()
        self.guard=patch('life_dashboard.habit_app.QMessageBox.critical',side_effect=AssertionError('Unexpected data error'))
        self.guard.start();self.addCleanup(self.guard.stop)

    def tearDown(self):
        self.window.close();self.window.deleteLater();self.app.processEvents()
        self.window.store.close();self.store.close();self.temp.cleanup()

    def restart(self):
        self.window.close();self.window.deleteLater();self.app.processEvents()
        self.window=HabitWindow(self.store);self.window.show();self.app.processEvents()

    def test_headings_match_and_each_data_button_shows_only_its_file_path(self):
        w=self.window
        for i,name in enumerate(('Dashboard','Calendar','Habits','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals')):
            headings=[label.text() for label in w.pages.widget(i).findChildren(QLabel) if label.objectName()=='heading']
            self.assertEqual(headings,[name])
        self.assertFalse(any('Data locations' in b.text() for b in w.findChildren(QPushButton)))
        for page,path,text in ((w.calendar,w.calendar_store.path,'Database location'),(w.habits,w.store.path,'Database location'),(w.macro_tracker,w.macro_store.path,'Database path'),(w.statistics,w.statistics_store.path,'Database path'),(w.scripture,w.scripture_store.path,'Database path'),(w.wishlists,w.wishlists_store.path,'Database path'),(w.todos,w.todo_store.path,'Database path'),(w.grades,w.grades_store.path,'Database path'),(w.quotes,w.quotes_store.path,'Database path'),(w.book_reviews,w.book_reviews_store.path,'Database path'),(w.movie_reviews,w.movie_reviews_store.path,'Database path'),(w.pokemon,w.pokemon_store.path,'Database path'),(w.animals,w.animals_store.path,'Database path')):
            control=next(b for b in page.findChildren(QPushButton) if b.text()==text)
            with patch('life_dashboard.calendar_app.QMessageBox.information') as show:
                control.click();self.assertEqual(show.call_args.args[2],str(path))

    def test_hidden_tabs_can_always_be_restored_and_visibility_survives_restart(self):
        w=self.window;dialog=ManageTabs(w)
        for i in range(dialog.tabs.count()):
            if dialog.tabs.item(i).text()!='Dashboard':dialog.tabs.item(i).setCheckState(Qt.CheckState.Unchecked)
        self.assertEqual(w.tab_list.count(),0);self.assertTrue(w.dashboard_nav.isVisible())
        self.assertTrue(next(b for b in w.findChildren(QPushButton) if b.text()=='Manage tabs').isVisible())
        with self.assertRaises(ValueError):w.preferences.save_hidden_tabs(['Dashboard'])
        dialog.deleteLater();self.restart();w=self.window
        self.assertEqual(w.tab_list.count(),0)
        dialog=ManageTabs(w)
        row=next(i for i in range(dialog.tabs.count()) if dialog.tabs.item(i).text()=='Calendar')
        dialog.tabs.item(row).setCheckState(Qt.CheckState.Checked)
        self.assertEqual(w.tab_list.item(0).text(),'Calendar')
        self.assertEqual(w.preferences.tab_order(),['Dashboard','Calendar','Habits','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals'])
        dialog.deleteLater()

    def test_all_widgets_can_be_hidden_reordered_and_restored_with_saved_preferences(self):
        w=self.window
        for key in ('study','schedule','todos'):
            action=next(a for a in w.widgets_menu.actions() if a.isCheckable() and a.text()=={'study':'Study Time','schedule':'Week calendar','todos':'To-Do'}[key])
            action.trigger();self.app.processEvents()
        self.assertTrue(w.study.isHidden());self.assertTrue(w.schedule_widget.isHidden())
        self.assertTrue(w.widgets_button.isVisible())
        dialog=ArrangeWidgets(w);dialog.down.click();self.app.processEvents()
        self.assertEqual(w.preferences.dashboard_layout()[0]['id'],'schedule')
        dialog.deleteLater();self.restart();w=self.window
        self.assertTrue(w.study.isHidden());self.assertTrue(w.schedule_widget.isHidden())
        dialog=ArrangeWidgets(w);dialog.widgets.item(0).setCheckState(Qt.CheckState.Checked);self.app.processEvents()
        self.assertFalse(w.schedule_widget.isHidden());self.assertTrue(w.study.isHidden())
        self.assertEqual(w.widget_layout.itemAt(0).widget(),w.schedule_widget)
        dialog.deleteLater()

    def test_final_study_section_has_the_same_closed_right_border(self):
        bar=self.window.study.progress;bar.resize(480,28);bar.setValue(600);self.app.processEvents()
        image=bar.grab().toImage();y=bar.height()//2
        self.assertEqual(image.pixelColor(bar.width()-1,y).name(),'#62816b')
        self.assertEqual(image.pixelColor(1,y).name(),'#62816b')
        self.assertEqual(len(bar.segment_fills()),8)

    def test_clock_actually_ticks_each_second(self):
        timer=self.window.clock_timer
        self.assertTrue(timer.isActive());self.assertEqual(timer.interval(),1000)
        before=self.window.clock.text();spy=QSignalSpy(timer.timeout)
        self.assertTrue(spy.wait(2000))
        if self.window.clock.text()==before:self.assertTrue(spy.wait(2000))
        self.assertNotEqual(self.window.clock.text(),before)

    def test_effective_target_editor_changes_only_selected_date_forward(self):
        h=self.store.add_habit('Sleep','quantity',8,'hours');tomorrow=date.today()+timedelta(days=1)
        self.window.navigate(2);editor=HabitEditor(self.window.habits,h)
        editor.effective.setDate(tomorrow);editor.goal.setValue(9);editor.save();editor.deleteLater()
        h=next(h for h in self.store.list_habits() if h.name=='Sleep')
        self.assertEqual(h.goal,8)
        self.assertEqual(self.store.target_for_day(h,tomorrow)['goal'],9)

    def test_restore_dialog_reopens_all_owners_and_reloads_layout(self):
        w=self.window;self.store.log_focus(date.today())
        w.preferences.save_hidden_tabs(['Calendar'])
        w.preferences.save_dashboard_layout([{'id':'schedule','visible':False},{'id':'study','visible':True}])
        archive=create_backup(self.root,self.root/'saved.ldbackup')
        self.store.log_break(date.today());w.preferences.save_hidden_tabs([])
        dialog=RecoveryDialog(w)
        with patch('life_dashboard.recovery_ui.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes),patch('life_dashboard.recovery_ui.QMessageBox.information'):
            self.assertTrue(dialog.restore_from(archive))
        self.store=w.store
        self.assertEqual(w.store.get_day(date.today()).credited,50)
        self.assertEqual(w.preferences.hidden_tabs(),['Calendar'])
        self.assertTrue(w.schedule_widget.isHidden())
        self.assertEqual([w.tab_list.item(i).text() for i in range(w.tab_list.count())],['Habits','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals'])
        self.assertTrue(w.clock_timer.isActive());self.assertTrue(w.calendar.timer.isActive())
        dialog.deleteLater()


if __name__=='__main__':unittest.main()
