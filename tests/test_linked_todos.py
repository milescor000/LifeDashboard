"""Linked completion, schema-1 preservation, and Statistics cleanup/layout."""
from contextlib import closing
from copy import deepcopy
from datetime import date,timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication,QLabel

from life_dashboard.calendar_store import CalendarStore,ConflictError
from life_dashboard.habit_app import HabitWindow,STYLE
from life_dashboard.habit_store import HabitStore
from life_dashboard.statistics_store import StatisticsStore
from life_dashboard.statistics_service import StatisticsService
from life_dashboard.storage_migration import fingerprint
from life_dashboard.todo_store import TodoStore


class LinkedTodoTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.todos=TodoStore(self.root/'todos.sqlite3');self.calendar=CalendarStore(self.root/'calendar.sqlite3')
    def tearDown(self):self.todos.close();self.calendar.close();self.temp.cleanup()
    def linked(self):
        task=self.todos.add('Linked task');self.todos.transfer(task,date.today(),self.calendar)
        return self.todos.get(task.id)

    def test_completing_from_either_owner_deletes_both_without_history(self):
        task=self.linked();self.todos.update(task,completed=True)
        self.assertIsNone(self.todos.get(task.id));self.assertEqual(self.calendar.list_entries(),[])
        task=self.linked();self.calendar.complete(self.calendar.list_entries()[0])
        self.assertEqual(self.todos.list_tasks(True),[]);self.assertEqual(self.calendar.list_entries(),[])
        self.assertEqual(self.todos.connection.execute('SELECT count(*) FROM todos').fetchone()[0],0)

    def test_rescheduling_renaming_moving_and_unlinking_never_duplicate_events(self):
        task=self.linked();ident=task.calendar_event_id
        self.todos.transfer(task,date.today()+timedelta(days=2),self.calendar)
        self.assertEqual(len(self.calendar.list_entries()),1)
        task=self.todos.update(self.todos.get(task.id),title='New title')
        entry=self.calendar.list_entries()[0];self.assertEqual(entry.title,'New title')
        entry.title='Calendar title';entry.start=entry.end=date.today()+timedelta(days=3);self.calendar.save(entry)
        self.assertEqual(self.todos.get(task.id).title,'Calendar title')
        bad=deepcopy(entry);bad.kind='Weekly'
        with self.assertRaises(ValueError):self.calendar.save(bad)
        self.calendar.delete(entry)
        remaining=self.todos.get(task.id);self.assertIsNotNone(remaining);self.assertIsNone(remaining.calendar_event_id)
        self.todos.transfer(remaining,date.today(),self.calendar)
        self.assertEqual(len(self.calendar.list_entries()),1)
        self.assertEqual(self.calendar.list_entries()[0].id,ident)

    def test_failed_completion_rolls_back_both_files_from_either_direction(self):
        task=self.linked();before=(fingerprint(self.todos.path),fingerprint(self.calendar.path))
        self.todos.connection.execute("CREATE TRIGGER fail_completion BEFORE DELETE ON todos BEGIN SELECT RAISE(ABORT,'simulated failure'); END")
        for action in (lambda:self.todos.update(task,completed=True),lambda:self.calendar.complete(self.calendar.list_entries()[0])):
            with self.assertRaises(sqlite3.IntegrityError):action()
            self.assertEqual((fingerprint(self.todos.path),fingerprint(self.calendar.path)),before)
        self.todos.connection.execute('DROP TRIGGER fail_completion')

    def test_stale_calendar_completion_cannot_delete_updated_task(self):
        task=self.linked();stale=self.calendar.list_entries()[0]
        self.todos.update(task,title='A newer title');before=(fingerprint(self.todos.path),fingerprint(self.calendar.path))
        with self.assertRaises(ConflictError):self.calendar.complete(stale)
        self.assertEqual((fingerprint(self.todos.path),fingerprint(self.calendar.path)),before)


class TodoMigrationTests(unittest.TestCase):
    def original(self,path):
        with closing(sqlite3.connect(path,isolation_level=None)) as connection:
            connection.executescript((Path(__file__).parent/'fixtures/todos_v1.sql').read_text())
            connection.execute("INSERT INTO todos(id,title,position,revision) VALUES('active','Keep this exact task',3,7)")
            connection.execute("INSERT INTO todos(id,title,position,completed) VALUES('done','Old completed task',1,1)")
            return connection.execute("SELECT * FROM todos WHERE id='active'").fetchone()

    def test_upgrade_backs_up_completed_history_and_keeps_active_records_exact(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'todos.sqlite3';original=self.original(path);before=fingerprint(path)
            with closing(TodoStore(path)) as store:
                row=tuple(store.connection.execute("SELECT id,title,position,completed,revision,created_at,updated_at FROM todos WHERE id='active'").fetchone())
                self.assertEqual(row,original);self.assertIsNone(store.get('done'))
                self.assertIsNone(store.get('active').calendar_event_id);self.assertEqual(store.connection.execute('PRAGMA user_version').fetchone()[0],2)
                store.validate()
            backups=list(Path(folder).glob('todos.before-v1-to-v2-*.sqlite3'))
            self.assertEqual(len(backups),1);self.assertEqual(fingerprint(backups[0]),before)
            with closing(TodoStore(path)) as store:self.assertEqual(len(store.list_tasks()),1)
            self.assertEqual(len(list(Path(folder).glob('todos.before-v1-to-v2-*.sqlite3'))),1)

    def test_failed_migration_keeps_source_and_backup(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'todos.sqlite3';self.original(path);before=fingerprint(path)
            with patch.object(TodoStore,'validate',side_effect=OSError('failed verification')):
                with self.assertRaises(OSError):TodoStore(path)
            self.assertEqual(fingerprint(path),before)
            self.assertEqual(fingerprint(next(Path(folder).glob('todos.before-v1-to-v2-*.sqlite3'))),before)


class StatisticsCleanupTests(unittest.TestCase):
    def test_deleting_habit_atomically_removes_all_its_statistics_rows(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            with closing(HabitStore(root/'habits.sqlite3')) as habits,closing(StatisticsStore(root/'statistics.sqlite3')) as stats:
                habit=habits.add_habit('Read','check',1,'');StatisticsService(stats,habits).refresh()
                self.assertGreater(stats.connection.execute('SELECT count(*) FROM habit_statistics WHERE habit_id=?',(habit.id,)).fetchone()[0],0)
                original=fingerprint(habits.path)
                stats.connection.execute("CREATE TRIGGER fail_cleanup BEFORE DELETE ON habit_statistics BEGIN SELECT RAISE(ABORT,'failed cleanup'); END")
                with self.assertRaises(sqlite3.IntegrityError):habits.delete_habit(habit)
                self.assertEqual(fingerprint(habits.path),original)
                stats.connection.execute('DROP TRIGGER fail_cleanup');habits.delete_habit(habit)
                self.assertEqual(stats.connection.execute('SELECT count(*) FROM habit_statistics WHERE habit_id=?',(habit.id,)).fetchone()[0],0)
                self.assertGreater(stats.connection.execute('SELECT count(*) FROM habit_statistics').fetchone()[0],0)


class RefinementUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=TemporaryDirectory();self.habits=HabitStore(Path(self.temp.name)/'habits.sqlite3')
        self.app.setStyleSheet(STYLE);self.window=HabitWindow(self.habits);self.window.resize(1180,760);self.window.show();self.app.processEvents()
    def tearDown(self):
        self.window.close();self.window.deleteLater();self.app.processEvents();self.habits.close();self.temp.cleanup()

    def test_calendar_checkbox_and_todo_checkbox_remove_both_sides_and_preview(self):
        w=self.window
        for source in ('calendar','todo'):
            task=w.todo_store.add('Complete '+source);w.todo_store.transfer(task,date.today(),w.calendar_store)
            w.calendar.reload_calendar();w.todos.refresh()
            self.assertEqual(w.todos.list.count(),1);self.assertEqual(len(w.todo_preview.tasks),1)
            if source=='calendar':
                occurrence=w.calendar.session.occurrences_on(date.today())[0];w.calendar.complete_event(occurrence)
            else:w.todos.list.item(0).setCheckState(Qt.CheckState.Checked)
            self.app.processEvents();self.app.processEvents()
            self.assertEqual(w.todo_store.list_tasks(),[]);self.assertEqual(w.calendar_store.list_entries(),[])
            self.assertEqual(w.todos.list.count(),0);self.assertEqual(w.todo_preview.tasks,[])

    def test_twenty_statistics_rows_fit_and_plots_start_on_creation_date(self):
        w=self.window
        while len(self.habits.list_habits())<20:self.habits.add_habit('Habit '+str(len(self.habits.list_habits())),'check',1,'')
        w.refresh_all();w.navigate_by_name('Statistics');self.app.processEvents()
        panel=w.statistics
        self.assertEqual(panel.table.rowCount(),20)
        self.assertEqual(panel.table.verticalScrollBar().maximum(),0)
        habit=self.habits.list_habits()[-1];panel.views.setCurrentIndex(1)
        panel.plots.habit.setCurrentIndex(panel.plots.habit.findData(habit.id))
        for frequency in (0,1):
            panel.plots.frequency.setCurrentIndex(frequency)
            self.assertEqual(panel.plots.points[0]['start'],habit.created_on)
        self.assertEqual(w.todo_preview.title(),'To-Do')
        self.assertFalse(any('LIFE\nDASHBOARD'==label.text() for label in w.findChildren(QLabel)))
