"""Weekly grade boundaries, daily quote stability, and separate-tab UI flows."""
from contextlib import closing
from datetime import date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import sqlite3
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QMessageBox

from life_dashboard.calendar_store import ConflictError,StoreError
from life_dashboard.grades_store import GradesStore,parse_percent,percent,week_start,MAX_GRADE
from life_dashboard.quotes_store import QuotesStore
from life_dashboard.grades import ClassDialog,GradeDialog
from life_dashboard.quotes import QuoteDialog
from life_dashboard.habit_store import HabitStore
from life_dashboard.habit_app import HabitWindow,STYLE
from life_dashboard.storage_migration import fingerprint


class GradesStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.path=Path(self.temp.name)/'grades.sqlite3';self.day=date(2026,12,5)
        self.store=GradesStore(self.path,today=lambda:self.day)
    def tearDown(self):self.store.close();self.temp.cleanup()

    def test_sunday_starts_blank_and_last_week_comparison_preserves_history(self):
        course=self.store.save_class('Math',9300,9000)
        self.store.save_week(course,self.day,8900,9600,0)
        self.day=date(2026,12,6)
        self.assertIsNone(self.store.week(course.id,self.day)['current_grade'])
        self.assertIsNone(self.store.week(course.id,self.day)['maximum_grade'])
        self.assertIsNone(self.store.change(course,self.day))
        self.store.save_week(course,self.day,9150,9250,0)
        self.assertEqual(self.store.change(course,self.day),250)
        self.assertEqual(self.store.potential(course,9250),'A−')
        self.assertEqual(self.store.potential(course,9300),'A')
        self.assertEqual(self.store.potential(course,8999),'Below A−')
        self.store.close();self.store=GradesStore(self.path,today=lambda:self.day)
        self.assertEqual(self.store.week(course.id,date(2026,12,5))['current_grade'],8900)
        self.assertEqual(self.store.change(course,self.day),250)
        self.day=date(2026,12,20);self.store.save_week(course,self.day,9500,None,0)
        self.assertIsNone(self.store.change(course,self.day));self.store.validate()

    def test_year_boundary_does_not_reset_classes_and_new_semester_archives(self):
        self.day=date(2026,12,31);course=self.store.save_class('Math',9300,9000)
        self.store.save_week(course,self.day,9000,9900,0)
        self.day=date(2027,1,1);self.assertEqual(self.store.week(course.id,self.day)['current_grade'],9000)
        self.day=date(2027,1,3);self.assertIsNone(self.store.week(course.id,self.day)['current_grade'])
        old=self.store.semester_id();self.store.new_semester(old)
        self.assertEqual(self.store.list_classes(),[])
        self.assertEqual(self.store.connection.execute('SELECT count(*) FROM grade_classes').fetchone()[0],1)
        self.assertEqual(self.store.week(course.id,date(2026,12,31))['current_grade'],9000)
        with self.assertRaises(ConflictError):self.store.save_week(course,self.day,9900,None,0)
        with self.assertRaises(ConflictError):self.store.new_semester(old)

    def test_stale_edits_sunday_form_and_semester_form_cannot_overwrite(self):
        course=self.store.save_class('Math',9300,9000)
        with closing(GradesStore(self.path,today=lambda:self.day)) as other:other.save_week(course,self.day,8800,None,0)
        before=fingerprint(self.path)
        with self.assertRaises(ConflictError):self.store.save_week(course,self.day,9500,None,0)
        self.assertEqual(fingerprint(self.path),before)
        opened=self.day;self.day+=timedelta(days=1)
        with self.assertRaises(ConflictError):self.store.save_week(course,opened,9500,None,1)
        self.assertEqual(self.store.week(course.id,opened)['current_grade'],8800)

    def test_exact_values_blank_zero_and_invalid_thresholds(self):
        self.assertEqual(parse_percent('91.25%'),9125);self.assertEqual(percent(9125),'91.25%')
        self.assertEqual(parse_percent('0'),0);self.assertIsNone(parse_percent(''))
        for text in ('NaN','Infinity','-1','1.001','1e4'):
            with self.assertRaises(ValueError):parse_percent(text)
        for values in ((9000,9300),(9000,9000),(10001,9000)):
            with self.assertRaises(ValueError):self.store.save_class('Bad',*values)
        c=self.store.save_class('Math',9300,9000)
        with self.assertRaises(ValueError):self.store.save_class(' MATH ',9300,9000)
        self.store.save_week(c,self.day,0,None,0);self.assertEqual(self.store.week(c.id,self.day)['current_grade'],0)

    def test_extra_credit_precision_letter_cutoffs_change_and_restart(self):
        course=self.store.save_class('Math',9300,9000)
        self.assertEqual(parse_percent('105.25%'),10525)
        self.assertEqual(percent(10525),'105.25%')
        self.store.save_week(course,self.day,10001,10525,0)
        self.day+=timedelta(days=1);self.store.save_week(course,self.day,10525,11050,0)
        self.assertEqual(self.store.change(course,self.day),524)
        for value,expected in ((11050,'A'),(9300,'A'),(9299,'A−'),(9000,'A−'),(8999,'Below A−'),(0,'Below A−'),(None,'—')):
            self.assertEqual(self.store.potential(course,value),expected)
        self.store.close();self.store=GradesStore(self.path,today=lambda:self.day)
        self.assertEqual(self.store.week(course.id,self.day)['current_grade'],10525)
        self.assertEqual(self.store.week(course.id,self.day)['maximum_grade'],11050)
        self.store.validate()
        self.assertEqual(parse_percent('92233720368547758.07'),MAX_GRADE)
        for text in ('92233720368547758.08','9999999999999999999999999999'):
            with self.assertRaises(ValueError):parse_percent(text)
        for value in (-1,1.5,True,MAX_GRADE+1):
            with self.assertRaises(ValueError):self.store.save_week(course,self.day,value,None,1)

    def test_newer_database_is_refused_without_reset(self):
        self.store.save_class('Keep',9300,9000);self.store.connection.execute('PRAGMA user_version=99');before=fingerprint(self.path)
        with self.assertRaises(StoreError):GradesStore(self.path)
        self.assertEqual(fingerprint(self.path),before)


class GradesMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.path=Path(self.temp.name)/'grades.sqlite3'
        with closing(sqlite3.connect(self.path,isolation_level=None)) as connection:
            connection.executescript((Path(__file__).parent/'fixtures/grades_v1.sql').read_text())
            connection.executemany('INSERT INTO grade_semesters VALUES(?,?,?)',[
                ('old','2026-08-01',0),('active','2026-12-01',1)])
            connection.executemany('INSERT INTO grade_classes(rowid,id,semester_id,name,a_threshold,a_minus_threshold,revision) VALUES(?,?,?,?,?,?,?)',[
                (5,'archived','old','Past class',9500,9000,7),(9,'math','active','Math',9300,9000,3),(12,'writing','active','Writing',9400,9100,2)])
            connection.executemany('INSERT INTO grade_weeks(rowid,class_id,week_start,current_grade,maximum_grade,revision) VALUES(?,?,?,?,?,?)',[
                (2,'math','2026-11-22',0,10000,2),(8,'math','2026-11-29',9125,None,4),(14,'archived','2026-08-02',None,9550,6)])
            self.original=GradesStore._snapshot(connection)
        self.before=fingerprint(self.path)

    def tearDown(self):self.temp.cleanup()

    def test_version_one_upgrade_verifies_backup_and_preserves_all_history_ids_order_and_revisions(self):
        with closing(GradesStore(self.path,today=lambda:date(2026,12,5))) as store:
            self.assertEqual(store.connection.execute('PRAGMA user_version').fetchone()[0],2)
            self.assertEqual(store._snapshot(store.connection),self.original)
            self.assertEqual([c.name for c in store.list_classes()],['Math','Writing'])
            course=store.list_classes()[0];store.save_week(course,date(2026,12,5),10525,11050,4)
            store.validate()
        backups=list(self.path.parent.glob('grades.before-v1-to-v2-*.sqlite3'))
        self.assertEqual(len(backups),1);self.assertEqual(fingerprint(backups[0]),self.before)
        with closing(GradesStore(self.path,today=lambda:date(2026,12,5))) as store:
            self.assertEqual(store.week('math',date(2026,12,5))['current_grade'],10525)
            self.assertEqual(store.week('archived',date(2026,8,2))['maximum_grade'],9550)
        self.assertEqual(len(list(self.path.parent.glob('grades.before-v1-to-v2-*.sqlite3'))),1)

    def test_failed_backup_never_changes_the_source(self):
        with patch('life_dashboard.grades_store.backup_database',side_effect=OSError('disk unavailable')):
            with self.assertRaises(OSError):GradesStore(self.path)
        self.assertEqual(fingerprint(self.path),self.before)

    def test_failed_migration_rolls_back_table_rename_and_retains_exact_backup(self):
        with patch.object(GradesStore,'_create_weeks',side_effect=sqlite3.OperationalError('simulated schema failure')):
            with self.assertRaises(sqlite3.OperationalError):GradesStore(self.path)
        self.assertEqual(fingerprint(self.path),self.before)
        backup=next(self.path.parent.glob('grades.before-v1-to-v2-*.sqlite3'))
        self.assertEqual(fingerprint(backup),self.before)


class QuotesStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.path=Path(self.temp.name)/'quotes.sqlite3';self.store=QuotesStore(self.path)
    def tearDown(self):self.store.close();self.temp.cleanup()

    def test_empty_add_stable_selection_restart_and_next_day(self):
        day=date(2026,12,1);self.assertIsNone(self.store.quote_of_day(day))
        first=self.store.save('First quote','Author');self.store.save('Second quote')
        with patch('life_dashboard.quotes_store.SystemRandom') as random:
            random.return_value.choice.side_effect=lambda items:items[0]
            chosen=self.store.quote_of_day(day);self.assertEqual(chosen.id,first.id)
        self.store.save('Added later');self.assertEqual(self.store.quote_of_day(day).id,chosen.id)
        self.store.close();self.store=QuotesStore(self.path);self.assertEqual(self.store.quote_of_day(day).id,chosen.id)
        with patch('life_dashboard.quotes_store.SystemRandom') as random:
            random.return_value.choice.side_effect=lambda items:items[-1]
            tomorrow=self.store.quote_of_day(day+timedelta(days=1));self.assertNotEqual(tomorrow.id,chosen.id)
        self.store.validate()

    def test_edit_delete_daily_quote_and_conflicts(self):
        q=self.store.save('Original');self.store.quote_of_day()
        updated=self.store.save('Edited','A',q);self.assertEqual(self.store.quote_of_day().text,'Edited')
        with self.assertRaises(ConflictError):self.store.save('Overwrite','',q)
        with self.assertRaises(ConflictError):self.store.delete(q)
        replacement=self.store.save('Replacement');self.store.delete(updated)
        self.assertEqual(self.store.quote_of_day().id,replacement.id)
        self.store.delete(replacement);self.assertIsNone(self.store.quote_of_day())
        with self.assertRaises(ValueError):self.store.save('   ')

    def test_newer_database_is_refused_without_reset(self):
        self.store.save('Keep');self.store.connection.execute('PRAGMA user_version=99');before=fingerprint(self.path)
        with self.assertRaises(StoreError):QuotesStore(self.path)
        self.assertEqual(fingerprint(self.path),before)


class GradesQuotesUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=TemporaryDirectory();self.habits=HabitStore(Path(self.temp.name)/'habits.sqlite3')
        self.app.setStyleSheet(STYLE);self.window=HabitWindow(self.habits);self.window.resize(1180,760);self.window.show();self.app.processEvents()
    def tearDown(self):
        self.window.close();self.window.deleteLater();self.app.processEvents();self.habits.close();self.temp.cleanup()

    def test_real_class_and_grade_forms_and_semester_confirmation(self):
        w=self.window;w.navigate_by_name('Grades');panel=w.grades
        def add():
            d=next(widget for widget in self.app.topLevelWidgets() if isinstance(widget,ClassDialog) and widget.isVisible())
            d.name.setText('Math');d.a.setText('93');d.a_minus.setText('90');d.accept()
        QTimer.singleShot(0,add);panel.add_button.click();self.assertEqual(panel.table.rowCount(),1)
        panel.table.selectRow(0)
        def enter():
            d=next(widget for widget in self.app.topLevelWidgets() if isinstance(widget,GradeDialog) and widget.isVisible())
            d.current.setText('91.25');d.maximum.setText('92.50');d.accept()
        QTimer.singleShot(0,enter);panel.enter_button.click()
        self.assertEqual(panel.table.item(0,1).text(),'91.25% • A−');self.assertEqual(panel.table.item(0,3).text(),'92.50% • A−')
        with patch('life_dashboard.grades.QMessageBox.question',return_value=QMessageBox.StandardButton.No):panel.semester_button.click()
        self.assertEqual(panel.table.rowCount(),1)
        with patch('life_dashboard.grades.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):panel.semester_button.click()
        self.assertEqual(panel.table.rowCount(),0)

    def test_extra_credit_dialog_previews_both_letters_and_table_omits_possible(self):
        panel=self.window.grades;course=panel.store.save_class('Math',9300,9000)
        panel.refresh();dialog=GradeDialog(panel,course)
        for current,maximum,current_letter,maximum_letter in (
                ('105.25','110.50','A','A'),('90','93','A−','A'),('89.99','89','Below A−','Below A−'),('','0','—','Below A−')):
            dialog.current.setText(current);dialog.maximum.setText(maximum)
            self.assertEqual(dialog.current_letter.text(),current_letter);self.assertEqual(dialog.potential.text(),maximum_letter)
        dialog.current.setText('105.25');dialog.maximum.setText('110.50');dialog.accept();dialog.deleteLater();panel.refresh()
        self.assertEqual(panel.table.item(0,1).text(),'105.25% • A')
        self.assertEqual(panel.table.item(0,3).text(),'110.50% • A')
        self.assertNotIn('possible',panel.table.item(0,3).text().lower())

    def test_grade_changes_green_red_white_and_sunday_refresh(self):
        store=self.window.grades_store;day=[date(2026,12,5)];store.today=lambda:day[0]
        course=store.save_class('Math',9300,9000);store.save_week(course,day[0],9000,9800,0)
        day[0]+=timedelta(days=1);panel=self.window.grades;panel.refresh()
        self.assertEqual(panel.table.item(0,1).text(),'—')
        for current,color in ((9200,'#8cf0ad'),(8900,'#ff7878'),(9000,'#ffffff')):
            store.save_week(course,day[0],current,9800,store.week(course.id,day[0])['revision']);panel.refresh()
            self.assertEqual(panel.table.item(0,2).foreground().color().name(),color)

    def test_quotes_crud_and_dashboard_stability(self):
        w=self.window;w.navigate_by_name('Quotes');panel=w.quotes
        def add():
            d=next(widget for widget in self.app.topLevelWidgets() if isinstance(widget,QuoteDialog) and widget.isVisible())
            d.text.setPlainText('A useful quote');d.author.setText('Someone');d.accept()
        QTimer.singleShot(0,add);panel.add_button.click();panel.table.selectRow(0)
        self.assertIn('A useful quote',w.quote_card.text.text())
        def edit():
            d=next(widget for widget in self.app.topLevelWidgets() if isinstance(widget,QuoteDialog) and widget.isVisible())
            d.text.setPlainText('An edited quote');d.accept()
        QTimer.singleShot(0,edit);panel.edit_button.click();self.assertIn('An edited quote',w.quote_card.text.text())
        with patch('life_dashboard.quotes.QMessageBox.question',return_value=QMessageBox.StandardButton.No):panel.delete_button.click()
        self.assertEqual(panel.table.rowCount(),1)
        with patch('life_dashboard.quotes.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):panel.delete_button.click()
        self.assertEqual(panel.table.rowCount(),0);self.assertIn('No saved quotes',w.quote_card.text.text())

    def test_twenty_statistics_rows_fill_viewport_and_dashboard_cards_are_reachable(self):
        w=self.window
        while len(self.habits.list_habits())<20:self.habits.add_habit('Habit '+str(len(self.habits.list_habits())),'check',1,'')
        for index in range(5):w.todo_store.add('Task '+str(index))
        w.refresh_all();w.navigate_by_name('Statistics');self.app.processEvents()
        table=w.statistics.table
        self.assertEqual(sum(table.rowHeight(row) for row in range(20)),table.viewport().height())
        self.assertEqual(table.verticalScrollBar().maximum(),0)
        w.navigate(0);self.app.processEvents()
        self.assertLess(w.quote_card.geometry().top(),w.dashboard_widgets.geometry().top())
        w.dashboard_scroll.ensureWidgetVisible(w.todo_preview)
        viewport = w.dashboard_scroll.viewport()
        self.assertTrue(viewport.rect().intersects(w.todo_preview.rect().translated(w.todo_preview.mapTo(viewport, w.todo_preview.rect().topLeft()))))
        for column in range(7):
            cell=w.week_board.grid.itemAtPosition(1,column).widget()
            self.assertLessEqual(cell.mapTo(w.schedule_widget,cell.rect().bottomRight()).y(),w.schedule_widget.height())

    def test_quote_save_failure_keeps_draft_for_retry(self):
        panel=self.window.quotes;observed=[]
        def exercise():
            d=next(widget for widget in self.app.topLevelWidgets() if isinstance(widget,QuoteDialog) and widget.isVisible())
            d.text.setPlainText('Keep my draft');d.author.setText('Author')
            with patch.object(panel.store,'save',side_effect=OSError('disk unavailable')):d.accept()
            observed.append((d.isVisible(),d.text.toPlainText(),d.error.text()));d.accept()
        QTimer.singleShot(0,exercise);panel.add_button.click()
        self.assertEqual(observed,[(True,'Keep my draft','disk unavailable')])
        self.assertEqual(panel.store.list_quotes()[0].text,'Keep my draft')

    def test_open_grade_form_crossing_sunday_keeps_draft_and_does_not_write_old_week(self):
        panel=self.window.grades;day=[date(2026,12,5)];panel.store.today=lambda:day[0]
        course=panel.store.save_class('Math',9300,9000);panel.refresh();panel.table.selectRow(0);observed=[]
        def exercise():
            d=next(widget for widget in self.app.topLevelWidgets() if isinstance(widget,GradeDialog) and widget.isVisible())
            d.current.setText('95');day[0]+=timedelta(days=1);d.accept()
            observed.append((d.isVisible(),d.current.text(),'new week' in d.error.text().lower()));d.reject()
        QTimer.singleShot(0,exercise);panel.enter_button.click()
        self.assertEqual(observed,[(True,'95',True)])
        self.assertIsNone(panel.store.week(course.id,date(2026,12,5))['current_grade'])
