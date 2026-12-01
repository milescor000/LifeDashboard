"""Durable priority ordering, Calendar transfer, and the Dashboard top five."""
from contextlib import closing
from datetime import date,timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QTimer,Qt
from PySide6.QtWidgets import QApplication,QMessageBox

from life_dashboard.calendar_store import CalendarStore,CalendarData,ConflictError,StoreError
from life_dashboard.habit_app import HabitWindow,STYLE
from life_dashboard.habit_store import HabitStore
from life_dashboard.preferences import Preferences
from life_dashboard.storage_migration import fingerprint
from life_dashboard.todo_store import TodoStore
from life_dashboard.todos import ScheduleDialog


class TodoStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.store=TodoStore(self.root/'todos.sqlite3');self.calendar=CalendarStore(self.root/'calendar.sqlite3')
    def tearDown(self):self.store.close();self.calendar.close();self.temp.cleanup()

    def test_empty_start_add_edit_reorder_complete_restore_and_restart(self):
        self.assertEqual(self.store.list_tasks(),[])
        first=self.store.add('First');second=self.store.add('Second');third=self.store.add('Third')
        self.store.reorder(self.store.list_tasks(),[third.id,first.id,second.id])
        second=self.store.update(self.store.get(second.id),title='Second edited',completed=True)
        self.assertEqual([task.title for task in self.store.list_tasks()],['Third','First'])
        self.store.close();self.store=TodoStore(self.root/'todos.sqlite3')
        self.assertEqual([task.id for task in self.store.list_tasks()],[third.id,first.id])
        self.assertEqual(self.store.get(second.id).title,'Second edited')
        self.store.update(self.store.get(second.id),completed=False)
        self.assertEqual(len(self.store.list_tasks()),3);self.store.validate()
        with self.assertRaises(ValueError):self.store.add('  ')

    def test_transfer_is_one_brown_untimed_single_day_entry_and_no_duplicate(self):
        task=self.store.add('Buy a book');day=date.today()+timedelta(days=3)
        ident=self.store.transfer(task,day,self.calendar)
        entries=self.calendar.list_entries();self.assertEqual(len(entries),1)
        entry=entries[0];self.assertEqual((entry.id,entry.title,entry.start,entry.end,entry.kind,entry.time),(ident,'Buy a book',day,day,'To-do',''))
        self.assertEqual(entry.category_info[2],'#daa878');self.assertEqual(entry.urgency,'life')
        self.assertEqual(self.store.list_tasks(),[])
        with self.assertRaises(ConflictError):self.store.transfer(task,day,self.calendar)
        self.assertEqual(len(self.calendar.list_entries()),1)

    def test_transfer_failure_rolls_back_both_databases(self):
        task=self.store.add('Must remain');before=(fingerprint(self.store.path),fingerprint(self.calendar.path))
        self.store.connection.execute("CREATE TEMP TRIGGER fail_delete BEFORE DELETE ON todos BEGIN SELECT RAISE(ABORT,'disk failure'); END")
        with self.assertRaises(sqlite3.IntegrityError):self.store.transfer(task,date.today(),self.calendar)
        self.assertEqual((fingerprint(self.store.path),fingerprint(self.calendar.path)),before)

    def test_stale_edits_transfers_and_reorders_preserve_newer_data(self):
        task=self.store.add('Original');snapshot=self.store.list_tasks()
        with closing(TodoStore(self.store.path)) as other:other.update(other.get(task.id),title='Updated elsewhere')
        before=fingerprint(self.store.path)
        for action in (lambda:self.store.update(task,title='Overwrite'),lambda:self.store.delete(task),
                       lambda:self.store.transfer(task,date.today(),self.calendar),lambda:self.store.reorder(snapshot,[task.id])):
            with self.assertRaises(ConflictError):action()
        self.assertEqual(fingerprint(self.store.path),before);self.assertEqual(self.calendar.list_entries(),[])

    def test_newer_schema_is_refused_without_reset(self):
        self.store.add('Keep');self.store.connection.execute('PRAGMA user_version=99');before=fingerprint(self.store.path)
        with self.assertRaises(StoreError):TodoStore(self.store.path)
        self.assertEqual(fingerprint(self.store.path),before)

    def test_old_tab_and_widget_preferences_keep_order_visibility_and_append_todos(self):
        with closing(Preferences(self.root/'settings.sqlite3')) as prefs:
            prefs.connection.execute("INSERT INTO preferences VALUES('tab_order',?)",('["Dashboard","Habits","Calendar","Macro Tracker","Statistics","Scripture Study","Wishlists"]',))
            prefs.connection.execute("INSERT INTO preferences VALUES('dashboard_layout',?)",('[{"id":"schedule","visible":false},{"id":"study","visible":true}]',))
            prefs.save_hidden_tabs(['Calendar'])
            self.assertEqual(prefs.tab_order()[-1],'To-Do')
            self.assertEqual(prefs.tab_order()[1],'Habits');self.assertEqual(prefs.hidden_tabs(),['Calendar'])
            self.assertEqual(prefs.dashboard_layout(),[{'id':'schedule','visible':False},{'id':'study','visible':True},{'id':'todos','visible':True}])


class TodoUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=TemporaryDirectory();self.habits=HabitStore(Path(self.temp.name)/'habits.sqlite3')
        self.app.setStyleSheet(STYLE);self.window=HabitWindow(self.habits);self.window.show();self.window.navigate_by_name('To-Do');self.app.processEvents()
        self.panel=self.window.todos
        self.guard=patch('life_dashboard.habit_app.QMessageBox.critical',side_effect=AssertionError('Unexpected data error'));self.guard.start()
    def tearDown(self):
        self.guard.stop();self.window.close();self.window.deleteLater();self.app.processEvents();self.habits.close();self.temp.cleanup()
    def add(self,title):self.panel.title.setText(title);self.panel.add_button.click()

    def test_add_prioritize_top_five_complete_edit_and_restart(self):
        for index in range(7):self.add(f'Task {index}')
        self.assertEqual(len(self.window.todo_preview.tasks),5)
        self.panel.list.setCurrentRow(6)
        for _ in range(6):self.panel.up.click()
        self.assertEqual(self.window.todo_preview.tasks[0].title,'Task 6')
        with patch('life_dashboard.todos.QInputDialog.getText',return_value=('Highest',True)):self.panel.edit_button.click()
        self.assertEqual(self.window.todo_preview.tasks[0].title,'Highest')
        self.panel.list.item(0).setCheckState(Qt.CheckState.Checked)
        self.assertEqual(self.panel.list.count(),6);self.assertNotIn('Highest',[t.title for t in self.window.todo_preview.tasks])
        self.panel.show_completed.setChecked(True)
        self.assertEqual(self.panel.list.count(),7);self.assertFalse(self.panel.up.isEnabled())
        self.panel.list.item(0).setCheckState(Qt.CheckState.Unchecked)
        self.panel.show_completed.setChecked(False)
        self.window.close();self.window.deleteLater();self.app.processEvents()
        self.window=HabitWindow(self.habits);self.window.show();self.panel=self.window.todos
        self.assertEqual(self.window.todo_preview.tasks[0].title,'Highest')

    def test_transfer_dialog_cancel_and_success_refresh_calendar_and_dashboard(self):
        self.add('Scheduled work');self.panel.list.setCurrentRow(0)
        def cancel():
            dialog=next(w for w in self.app.topLevelWidgets() if isinstance(w,ScheduleDialog) and w.isVisible());dialog.reject()
        QTimer.singleShot(0,cancel);self.panel.schedule_button.click();self.assertEqual(self.panel.list.count(),1)
        day=date.today()+timedelta(days=1)
        def transfer():
            dialog=next(w for w in self.app.topLevelWidgets() if isinstance(w,ScheduleDialog) and w.isVisible());dialog.day.setDate(day);dialog.accept()
        QTimer.singleShot(0,transfer);self.panel.schedule_button.click()
        self.assertEqual(self.panel.list.count(),0);self.assertEqual(self.window.todo_preview.tasks,[])
        event=self.window.calendar_store.list_entries()[0]
        self.assertEqual((event.kind,event.start,event.title),('To-do',day,'Scheduled work'))
        self.assertTrue(any(item.title=='Scheduled work' for item in self.window.schedule_data.events))

    def test_wishlists_separates_gifts_budget_and_notes_and_retains_unsaved_amount(self):
        w=self.window;w.navigate_by_name('Wishlists');panel=w.wishlists
        self.assertEqual([panel.sections.tabText(i) for i in range(panel.sections.count())],['Gift ideas','Budget','Profile notes'])
        self.assertTrue(panel.budget_group.isHidden());self.assertFalse(panel.categories.isHidden())
        with patch('life_dashboard.wishlists.QInputDialog.getText',return_value=('Alice',True)):panel.add_button.click()
        panel.sections.setCurrentIndex(1);self.assertTrue(panel.budget_group.isVisible())
        panel.budget_amount.setText('20.005');panel.budget_amount.textEdited.emit('20.005')
        w.navigate_by_name('To-Do');self.assertEqual(w.pages.currentWidget(),panel)
        self.assertEqual(panel.budget_amount.text(),'20.005')
        panel.budget_amount.setText('20.00');panel.budget_amount.textEdited.emit('20.00');panel.flush()
        w.navigate_by_name('To-Do');self.assertEqual(w.pages.currentWidget(),w.todos)


if __name__=='__main__':unittest.main()
