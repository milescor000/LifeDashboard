"""Three-section UI, monthly editing, and restart with disposable storage."""
import calendar
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QDateTime, QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QLabel, QMessageBox, QPushButton, QScrollArea
from life_dashboard.calendar_store import CalendarEntry
from life_dashboard.calendar_ui import EventLabel
from life_dashboard.habit_app import HabitWindow, STYLE
from life_dashboard.habit_management import HabitEditor
from life_dashboard.habit_store import HabitStore
from life_dashboard.state import period


class HabitAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.error_guard=patch('life_dashboard.habit_app.QMessageBox.critical',side_effect=AssertionError('Unexpected data error'))
        self.error_guard.start();self.addCleanup(self.error_guard.stop)
        self.app.setStyleSheet(STYLE)
        self.temporary = TemporaryDirectory()
        self.path = Path(self.temporary.name) / 'habits.sqlite3'
        self.store = HabitStore(self.path)
        self.window = HabitWindow(self.store)
        self.window.resize(1180, 760)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.store.close()
        self.temporary.cleanup()

    def week_labels(self):
        return [event for column in range(7)
                for event in self.window.week_board.grid.itemAtPosition(1, column).widget().findChildren(EventLabel)]

    def row(self, ident):
        return next(i for i,h in enumerate(self.window.habits.habits) if h.id == ident)

    def choose_check(self,row,column,status='Completed'):
        self.window.habits.cell_clicked(row,column)
        menu=self.window.habits.active_check_menu
        next(action for action in menu.actions() if action.text()==status).trigger()
        menu.close()
        self.app.processEvents()

    def test_seven_sections_combined_widget_and_no_dashboard_scrollbar(self):
        w = self.window
        self.assertEqual([w.dashboard_nav.text()]+[w.tab_list.item(i).text() for i in range(w.tab_list.count())], ['Dashboard', 'Calendar', 'Habits','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals'])
        self.assertEqual(w.pages.count(), 14)
        self.assertEqual(w.calendar.view_mode.currentText(), 'Week')
        self.assertEqual(w.calendar_store.list_entries(), [])
        self.assertEqual(w.store.list_days(), [])
        self.assertEqual(self.week_labels(), [])
        self.assertEqual(w.pages.widget(0).findChildren(QScrollArea), [])
        self.assertFalse(any('Scripture' in item.text() for item in w.pages.widget(0).findChildren(QLabel)))
        self.assertFalse(w.previous_week.isEnabled())
        self.assertTrue(w.next_week.isEnabled())
        for column in range(7):
            cell = w.week_board.grid.itemAtPosition(1, column).widget()
            self.assertTrue(cell.isVisible())
            self.assertLessEqual(cell.mapTo(w, cell.rect().bottomRight()).y(), w.height())

    def test_current_next_week_boundaries_and_crowded_day_open(self):
        w = self.window
        start, end = period(date.today(), 'Week')
        for title, day, category in [('Prior', start-timedelta(days=1), 'Homework'),
                                      ('Sunday', start, 'ExamProject'), ('Saturday', end, 'Homework'),
                                      ('Next Sunday', start+timedelta(days=7), 'One-time'),
                                      ('Next Saturday', start+timedelta(days=13), 'To-do'),
                                      ('After', start+timedelta(days=14), 'Homework')]:
            w.calendar.save_entry(CalendarEntry(title, day, day, category))
        self.assertEqual({e.text() for e in self.week_labels()}, {'Sunday','Saturday'})
        self.assertIn('#ff7878', next(e for e in self.week_labels() if e.text() == 'Sunday').styleSheet())
        self.assertEqual([w.week_board.grid.itemAtPosition(1,c).widget().day.weekday() for c in range(7)], [6,0,1,2,3,4,5])
        w.next_week.click()
        self.assertFalse(w.next_week.isEnabled())
        self.assertEqual({e.text() for e in self.week_labels()}, {'Next Sunday','Next Saturday'})
        w.open_displayed_week()
        self.assertEqual((w.pages.currentIndex(),w.calendar.anchor), (1,start+timedelta(days=7)))
        w.navigate(0)
        w.previous_week.click()
        for i in range(30):
            w.calendar.save_entry(CalendarEntry(f'Crowded {i}', start, start,'Homework'))
        self.app.processEvents()
        first = w.week_board.grid.itemAtPosition(1,0).widget()
        self.assertGreater(first.event_list.visible_count,0)
        for row in first.event_list.rows[:first.event_list.visible_count]:
            self.assertLessEqual(row.geometry().bottom(),first.event_list.height())
        self.assertLess(first.event_list.visible_count,31)
        more = first.event_list.more
        self.assertTrue(more.isVisible())
        with patch.object(w.calendar,'open_event_day') as open_day:
            more.click()
            open_day.assert_called_once_with(start)
        self.assertEqual(w.pages.currentIndex(),1)

    def test_linked_study_logs_scripture_toggle_and_restart(self):
        w = self.window
        today = date.today()
        w.calendar.save_entry(CalendarEntry('Calendar survives restart', today, today,'Homework'))
        for _ in range(8):
            w.study.focus_button.click()
            w.study.break_button.click()
        self.assertEqual(w.study.progress.value(),480)
        self.assertIn('Credited: 8.00 / 8.00 h',w.study.details.text())
        w.navigate(2)
        panel = w.habits
        self.assertEqual(panel.grid.item(self.row('study'),today.day-1).text(),'8.00\n✓')
        self.choose_check(self.row('scripture'),today.day-1,'Completed')
        self.assertTrue(self.store.get_day(today).scripture)
        self.choose_check(self.row('scripture'),today.day-1,'Failed')
        self.assertFalse(self.store.get_day(today).scripture)
        self.choose_check(self.row('scripture'),today.day-1,'Completed')
        # A real modal study editor uses the same combined widget for this date.
        def undo_break():
            dialog = panel.study_dialogs[-1]
            dialog.study.remove_break_button.click()
            self.assertEqual(dialog.study.progress.value(),470)
            dialog.accept()
        QTimer.singleShot(0,undo_break)
        panel.cell_clicked(self.row('study'),today.day-1)
        self.assertEqual(w.study.progress.value(),470)
        w.close(); w.deleteLater(); self.app.processEvents(); self.store.close()
        self.store = HabitStore(self.path)
        self.window = HabitWindow(self.store); self.window.show(); self.app.processEvents()
        self.assertEqual(self.window.study.progress.value(),470)
        self.assertIn('✓',self.window.habits.grid.item(self.row('scripture'),today.day-1).text())
        self.assertEqual(self.window.calendar.session.events[0].title,'Calendar survives restart')

    def test_numeric_cell_editor_and_type_dropdown_preserve_values(self):
        w = self.window
        w.navigate(2)
        panel = w.habits
        editor = HabitEditor(panel)
        self.assertEqual([editor.kind.itemText(i) for i in range(editor.kind.count())], ['Done / not done','Numeric'])
        editor.name.setText('Sleep'); editor.kind.setCurrentIndex(1)
        editor.goal.setValue(8); editor.unit.setText('hours'); editor.save()
        editor.deleteLater(); self.app.processEvents()
        habit = next(h for h in self.store.list_habits() if h.name == 'Sleep')
        item = panel.grid.item(self.row(habit.id),date.today().day-1)
        panel.grid.scrollToItem(item); panel.grid.setCurrentItem(item); panel.grid.editItem(item)
        self.app.processEvents()
        spin = panel.grid.findChild(QDoubleSpinBox)
        self.assertIsNotNone(spin)
        spin.setValue(8.5)
        QTest.keyClick(spin,Qt.Key.Key_Return)
        self.app.processEvents(); self.app.processEvents()
        self.assertEqual(self.store.habit_value(habit,date.today()),8.5)
        self.assertEqual(panel.grid.item(self.row(habit.id),date.today().day-1).text(),'8.50\n✓')
        changed = HabitEditor(panel,habit)
        self.assertTrue(changed.kind.isEnabled())
        changed.kind.setCurrentIndex(0); changed.save(); changed.deleteLater()
        self.assertEqual(self.store.habit_value(habit,date.today()),8.5)
        self.assertEqual(panel.grid.item(self.row(habit.id),date.today().day-1).text(),'✓')
        self.choose_check(self.row(habit.id),date.today().day-1,'Failed')
        self.assertEqual(self.store.habit_value(habit,date.today()),0)

    def test_twenty_habit_limit_visible_in_monthly_grid(self):
        panel = self.window.habits
        for i in range(15):
            self.store.add_habit(f'Habit {i}')
        panel.refresh()
        self.assertEqual(panel.grid.rowCount(),20)
        self.assertIn('20 of 20',panel.count.text())
        self.assertFalse(panel.add_button.isEnabled())
        self.assertIn('All 20 slots',panel.limit_message.text())

    def test_month_dates_blank_before_creation_and_automatic_rollover(self):
        panel = self.window.habits
        today = date.today()
        self.assertEqual(panel.anchor,today.replace(day=1))
        self.assertEqual(panel.grid.columnCount(),calendar.monthrange(today.year,today.month)[1])
        self.assertEqual(panel.grid.item(self.row('study'),0).text(),'' if today.day>1 else '0.00\n○')
        self.assertEqual(panel.missed_count,0)
        self.assertEqual(panel.grid.verticalHeader().width(),140)
        panel.move_month(-1)
        self.assertEqual(panel.missed_count,0)
        self.assertTrue(all(panel.grid.item(r,c).text()=='' for r in range(2) for c in range(panel.grid.columnCount())))
        # February in a leap year includes every day, with headers anchored to dates.
        panel.anchor = date(2024,2,1); panel.refresh()
        self.assertEqual(panel.grid.columnCount(),29)
        self.assertIn('29',panel.grid.horizontalHeaderItem(28).text())
        next_month = (today.replace(day=28)+timedelta(days=4)).replace(day=1)
        panel.follow_month(next_month)
        self.assertEqual(panel.anchor,next_month)
        panel.refresh()
        panel.move_month(-1)
        panel.follow_month(next_month)  # Historical navigation persists within a month.
        self.assertNotEqual(panel.anchor,next_month)

    def test_missed_and_met_days_exclude_days_before_creation(self):
        panel = self.window.habits
        today=date.today()
        target=today-timedelta(days=1)
        created=target-timedelta(days=3)
        anchor=target.replace(day=1)
        habit = self.store.add_habit('Read', 'quantity', 20, 'pages')
        self.store.connection.execute('UPDATE habit_definitions SET created_on=? WHERE id=?',(created.isoformat(),habit.id))
        self.store.connection.execute('DELETE FROM habit_targets WHERE habit_id=?',(habit.id,))
        self.store.connection.execute('INSERT INTO habit_targets VALUES(?,?,?,?,?,?,?)',(habit.id,created.isoformat(),'quantity',20,'min',None,'pages'))
        current = next(h for h in self.store.list_habits() if h.id==habit.id)
        self.store.set_habit_value(current,target,25)
        before=created-timedelta(days=1)
        panel.anchor=before.replace(day=1)
        panel.refresh()
        row = self.row(habit.id)
        self.assertEqual(panel.grid.item(row,before.day-1).text(),'')
        panel.anchor=created.replace(day=1);panel.refresh()
        self.assertIn('×',panel.grid.item(row,created.day-1).text())
        panel.anchor=anchor;panel.refresh()
        self.assertIn('✓',panel.grid.item(row,target.day-1).text())
        with self.assertRaises(ValueError):self.store.set_habit_value(current,today-timedelta(days=2),10)

    def test_confirmed_delete_removes_logs_but_cancel_preserves_them(self):
        w = self.window
        habit = self.store.add_habit('Walk')
        self.store.set_habit_value(habit,date.today(),1)
        w.navigate(2); panel = w.habits
        panel.grid.setCurrentCell(self.row(habit.id),date.today().day-1)
        with patch('life_dashboard.habit_management.QMessageBox.question',return_value=QMessageBox.StandardButton.No):
            panel.delete_selected()
        self.assertEqual(self.store.habit_value(habit,date.today()),1)
        with patch('life_dashboard.habit_management.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):
            panel.delete_selected()
        self.assertNotIn(habit.id,[h.id for h in self.store.list_habits()])
        self.assertEqual(self.store.connection.execute('SELECT count(*) FROM habit_logs WHERE habit_id=?',(habit.id,)).fetchone()[0],0)

    def test_failed_save_shows_error_and_preserves_calendar_and_grid(self):
        w = self.window
        w.calendar.save_entry(CalendarEntry('Kept calendar',date.today(),date.today()))
        self.store.connection.execute("CREATE TRIGGER reject_habit BEFORE INSERT ON habit_logs BEGIN SELECT RAISE(ABORT, 'simulated failure'); END")
        with patch('life_dashboard.habit_app.QMessageBox.critical') as error:
            self.choose_check(self.row('scripture'),date.today().day-1,'Failed')
            error.assert_called_once()
        self.assertEqual(self.store.list_days(),[])
        self.assertIn('○',w.habits.grid.item(self.row('scripture'),date.today().day-1).text())
        self.assertEqual(w.calendar_store.list_entries()[0].title,'Kept calendar')

    def test_midnight_refresh_uses_new_record_and_resets_week_on_sunday(self):
        w = self.window
        previous = date.today()-timedelta(days=7)
        with self.assertRaises(ValueError):self.store.log_break(previous)
        w.today = previous
        w.week_index = 1
        w.check_day()
        self.assertEqual(w.week_index,0)
        self.assertEqual(w.today_log.balance,0)
        self.assertEqual(self.store.get_day(previous).balance,0)

    def test_unfilled_yesterday_stays_pending_until_its_editing_window_closes(self):
        from life_dashboard.storage_migration import fingerprint
        panel=self.window.habits;today=date.today();yesterday=today-timedelta(days=1)
        self.store.connection.execute("UPDATE habit_definitions SET created_on=? WHERE id='scripture'",((today-timedelta(days=3)).isoformat(),))
        before=fingerprint(self.store.path)
        panel.anchor=yesterday.replace(day=1);panel.refresh()
        self.assertEqual(panel.grid.item(self.row('scripture'),yesterday.day-1).text(),'○')
        following=today+timedelta(days=1)
        class FollowingDate(date):
            @classmethod
            def today(cls):return following
        with patch('life_dashboard.habit_management.date',FollowingDate):
            panel.refresh()
            self.assertEqual(panel.grid.item(self.row('scripture'),yesterday.day-1).text(),'×')
            panel.anchor=today.replace(day=1);panel.refresh()
            self.assertEqual(panel.grid.item(self.row('scripture'),today.day-1).text(),'○')
        self.assertEqual(fingerprint(self.store.path),before)

    def test_all_31_days_and_20_rows_fit_without_scroll_at_supported_sizes(self):
        w=self.window;panel=w.habits
        for i in range(15):self.store.add_habit(f'Extra {i}','quantity',8,'hours',term='short' if i>8 else 'long')
        self.store.connection.execute("UPDATE habit_definitions SET created_on='2020-01-01'")
        panel.anchor=date(2025,1,1);w.navigate(2)
        for width,height in ((1180,760),(1440,950)):
            w.resize(width,height);self.app.processEvents();panel.fit_grid();self.app.processEvents()
            self.assertEqual((panel.grid.rowCount(),panel.grid.columnCount()),(20,31))
            self.assertEqual(panel.grid.horizontalScrollBar().maximum(),0)
            self.assertEqual(panel.grid.verticalScrollBar().maximum(),0)
            last=panel.grid.visualItemRect(panel.grid.item(19,30))
            self.assertTrue(panel.grid.viewport().rect().contains(last))
            self.assertNotIn('.00',panel.grid.horizontalHeaderItem(30).text())
        self.assertFalse(hasattr(panel,'show_archived'))
        self.assertFalse(hasattr(panel,'restore_button'))
        self.assertFalse(hasattr(self.store,'archive_habit'))

    def test_eight_fixed_sections_keep_dimensions_and_uncapped_percentage(self):
        w=self.window;bar=w.study.progress;self.app.processEvents();size=bar.size()
        for _ in range(10):w.study.focus_button.click()
        self.app.processEvents()
        self.assertEqual(bar.size(),size)
        self.assertEqual(bar.segment_fills(),[1]*8)
        self.assertEqual(w.study.percentage.text(),'104.17%')
        self.assertIn('500.00 min',w.study.details.text())
        self.assertIn('8.33 / 8.00 h',w.study.details.text())
        for _ in range(10):w.study.break_button.click()
        self.assertEqual(w.study.percentage.text(),'125.00%')
        self.assertEqual(bar.size(),size)
        self.assertEqual(self.store.get_day(date.today()).credited,600)

    def test_numeric_editor_does_not_round_unchanged_saved_measurement_or_goal(self):
        w=self.window;panel=w.habits
        habit=self.store.add_habit('Precise','quantity',8.123456,'hours')
        self.store.set_habit_value(habit,date.today(),8.123456789)
        w.navigate(2);item=panel.grid.item(self.row(habit.id),date.today().day-1)
        self.assertEqual(item.text(),'8.12\n✓')
        panel.grid.setCurrentItem(item);panel.grid.editItem(item);self.app.processEvents()
        spin=panel.grid.findChild(QDoubleSpinBox)
        self.assertEqual(spin.decimals(),2)
        QTest.keyClick(spin,Qt.Key.Key_Return);self.app.processEvents();self.app.processEvents()
        self.assertEqual(self.store.habit_value(habit,date.today()),8.123456789)
        editor=HabitEditor(panel,habit);editor.name.setText('Precise renamed');editor.save();editor.deleteLater()
        saved=next(h for h in self.store.list_habits() if h.id==habit.id)
        self.assertEqual(saved.goal,8.123456)

    def test_previous_tracked_days_edit_and_before_creation_stays_blank(self):
        panel=self.window.habits
        today=date.today();target=today-timedelta(days=1);created=target-timedelta(days=3)
        anchor=created.replace(day=1)
        check=self.store.add_habit('Historical check')
        number=self.store.add_habit('Historical amount','quantity',8,'hours')
        for habit in (check,number):
            self.store.connection.execute('UPDATE habit_definitions SET created_on=? WHERE id=?',(created.isoformat(),habit.id))
            self.store.connection.execute('DELETE FROM habit_targets WHERE habit_id=?',(habit.id,))
            self.store.connection.execute('INSERT INTO habit_targets VALUES(?,?,?,?,?,?,?)',(habit.id,created.isoformat(),habit.kind,habit.goal,habit.goal_mode,habit.goal_max,habit.unit))
        check=next(h for h in self.store.list_habits() if h.id==check.id)
        number=next(h for h in self.store.list_habits() if h.id==number.id)
        before_day=created-timedelta(days=1)
        panel.anchor=before_day.replace(day=1);self.window.navigate(2)
        before=panel.grid.item(self.row(check.id),before_day.day-1)
        self.assertEqual(before.text(),'')
        self.assertEqual(before.flags(),Qt.ItemFlag.NoItemFlags)
        panel.anchor=target.replace(day=1);panel.refresh()
        self.choose_check(self.row(check.id),target.day-1,'Completed')
        self.assertEqual(self.store.habit_value(check,target),1)
        self.choose_check(self.row(check.id),target.day-1,'Failed')
        self.assertEqual(self.store.habit_value(check,target),0)
        item=panel.grid.item(self.row(number.id),target.day-1)
        self.assertTrue(item.flags() & Qt.ItemFlag.ItemIsEditable)
        panel.grid.setCurrentItem(item);panel.grid.editItem(item);self.app.processEvents()
        spin=panel.grid.findChild(QDoubleSpinBox);spin.setValue(8.25);QTest.keyClick(spin,Qt.Key.Key_Return)
        self.app.processEvents();self.app.processEvents()
        self.assertEqual(self.store.habit_value(number,target),8.25)
        self.store.connection.execute("UPDATE habit_definitions SET created_on=? WHERE id='study'",(created.isoformat(),))
        panel.refresh()
        def log_prior_focus():
            dialog=panel.study_dialogs[-1];dialog.study.focus_button.click();dialog.accept()
        QTimer.singleShot(0,log_prior_focus)
        panel.cell_clicked(self.row('study'),target.day-1)
        self.assertEqual(self.store.get_day(target).focused,50)
        self.assertEqual(self.store.get_day(date.today()).focused,0)
        self.assertEqual(panel.grid.item(self.row('study'),target.day-1).text(),'0.83\n○')

    def test_group_classification_drag_order_and_restart(self):
        w=self.window;panel=w.habits
        first=self.store.add_habit('Long A')
        short=self.store.add_habit('Short A',term='short')
        self.store.add_habit('Short B',term='short')
        w.navigate(2)
        header=panel.grid.verticalHeader()
        start=QPoint(60,header.sectionViewportPosition(0)+header.sectionSize(0)//2)
        end=QPoint(60,header.sectionViewportPosition(2)+header.sectionSize(2)//2)
        original=[h.id for h in self.store.list_habits()]
        QTest.mousePress(header.viewport(),Qt.MouseButton.LeftButton,pos=start)
        QTest.mouseMove(header.viewport(),end,50)
        QTest.mouseRelease(header.viewport(),Qt.MouseButton.LeftButton,pos=end)
        self.app.processEvents()
        order=[h.id for h in self.store.list_habits()]
        self.assertNotEqual(order,original)
        header.moveSection(0,4);header.finish_move()
        moved_order=[h.id for h in self.store.list_habits()]
        self.assertNotEqual(moved_order,order)
        fresh=next(h for h in self.store.list_habits() if h.id==first.id)
        editor=HabitEditor(panel,fresh);editor.term.setCurrentIndex(editor.term.findData('short'));editor.save();editor.deleteLater()
        self.assertEqual(len([h for h in self.store.list_habits() if h.term=='long']),5)
        expected=[h.id for h in self.store.list_habits()]
        w.close();w.deleteLater();self.app.processEvents()
        self.window=HabitWindow(self.store);self.window.show();self.app.processEvents()
        self.assertEqual([h.id for h in self.window.habits.habits],expected)

    def test_sidebar_order_persists_while_dashboard_stays_fixed(self):
        w=self.window
        item=w.tab_list.takeItem(1);w.tab_list.insertItem(0,item)
        self.assertTrue(w.tab_list.persist())
        self.assertEqual(w.preferences.tab_order(),['Dashboard','Habits','Calendar','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals'])
        w.navigate_by_name('Calendar');self.assertEqual(w.pages.currentIndex(),1)
        w.close();w.deleteLater();self.app.processEvents()
        self.window=HabitWindow(self.store);self.window.show();self.app.processEvents()
        self.assertEqual(self.window.dashboard_nav.text(),'Dashboard')
        self.assertEqual([self.window.tab_list.item(i).text() for i in range(13)],['Habits','Calendar','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals'])
        with self.assertRaises(ValueError):self.window.preferences.save_tab_order(['Habits','Dashboard','Calendar','Macro Tracker'])

    def test_dashboard_clock_refresh_uses_live_twelve_hour_time(self):
        first=QDateTime.fromString('2030-01-01T13:05:06',Qt.DateFormat.ISODate)
        with patch('life_dashboard.habit_app.QDateTime') as clock:
            clock.currentDateTime.return_value=first;self.window.update_clock()
            self.assertIn('1:05:06 PM',self.window.clock.text())
            clock.currentDateTime.return_value=first.addSecs(1);self.window.update_clock()
            self.assertIn('1:05:07 PM',self.window.clock.text())
        self.assertTrue(self.window.calendar.timer.isActive())

    def test_dashboard_uses_full_height_before_offering_expansion(self):
        w=self.window;start=period(date.today(),'Week')[0]
        for i in range(8):w.calendar.save_entry(CalendarEntry(f'Entry {i}',start,start,'Homework'))
        w.resize(1440,950);self.app.processEvents()
        events=w.week_board.grid.itemAtPosition(1,0).widget().event_list
        self.assertEqual(events.visible_count,8)
        self.assertFalse(events.more.isVisible())
        for i in range(30):w.calendar.save_entry(CalendarEntry(f'More {i}',start,start,'Homework'))
        self.app.processEvents();events=w.week_board.grid.itemAtPosition(1,0).widget().event_list
        large_count=events.visible_count
        self.assertGreater(large_count,3)
        self.assertTrue(events.more.isVisible())
        self.assertLess(events.height()-events.more.sizeHint().height()-sum(events.row_height(r)+6 for r in events.rows[:large_count]),events.row_height(events.rows[large_count])+6)
        for row in events.rows[:large_count]:
            self.assertLessEqual(row.geometry().bottom(),events.height())
            self.assertGreaterEqual(row.height(),events.row_height(row))
        w.resize(1180,760);self.app.processEvents()
        self.assertLessEqual(events.visible_count,large_count)


    def test_habit_name_selects_management_even_with_no_tracked_cells_in_month(self):
        w=self.window;panel=w.habits
        habit=self.store.add_habit('Header selected')
        panel.anchor=(date.today().replace(day=1)-timedelta(days=1)).replace(day=1)
        w.navigate(2);self.app.processEvents()
        row=self.row(habit.id);header=panel.grid.verticalHeader()
        self.assertTrue(all(panel.grid.item(row,c).flags()==Qt.ItemFlag.NoItemFlags for c in range(panel.grid.columnCount())))
        QTest.mouseClick(header.viewport(),Qt.MouseButton.LeftButton,pos=QPoint(50,header.sectionViewportPosition(row)+header.sectionSize(row)//2))
        self.app.processEvents()
        self.assertEqual(panel.selected().id,habit.id)
        self.assertTrue(panel.edit_button.isEnabled());self.assertTrue(panel.delete_button.isEnabled())
        with patch('life_dashboard.habit_management.HabitEditor') as editor:
            panel.edit_button.click();editor.assert_called_once_with(panel,panel.selected())
        self.assertEqual(self.store.habit_value(habit,date.today()),0)


if __name__ == '__main__':
    unittest.main()
