"""Separate review logs, saved grouping, and profile-specific category order."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QTimer,Qt,QPointF
from PySide6.QtWidgets import QApplication,QMessageBox

from life_dashboard.calendar_store import ConflictError,StoreError
from life_dashboard.habit_app import HabitWindow,STYLE
from life_dashboard.habit_store import HabitStore
from life_dashboard.navigation import HEADER_ROLE,GROUP_MIME
from life_dashboard.navigation_groups import ManageGroups
from life_dashboard.preferences import Preferences,TAB_IDS
from life_dashboard.review_store import ReviewStore,rating_steps
from life_dashboard.reviews import ReviewDialog
from life_dashboard.storage_migration import fingerprint


class ReviewStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.books=ReviewStore('book',self.root/'book_reviews.sqlite3');self.movies=ReviewStore('movie',self.root/'movie_reviews.sqlite3')
    def tearDown(self):self.books.close();self.movies.close();self.temp.cleanup()

    def test_independent_logs_exact_half_points_all_sorts_and_restart(self):
        self.assertEqual(self.books.list_reviews(),[]);self.assertEqual(self.movies.list_reviews(),[])
        self.books.save('zebra',0,'Z');self.books.save('Alpha',4.5,'A');self.books.save('Beta',5,'B')
        self.movies.save('Only a movie',.5)
        self.assertEqual([r.title for r in self.books.list_reviews()],['Alpha','Beta','zebra'])
        self.assertEqual([r.score_steps for r in self.books.list_reviews('score_desc')],[10,9,0])
        self.assertEqual([r.score_steps for r in self.books.list_reviews('score_asc')],[0,9,10])
        self.assertEqual(self.movies.list_reviews()[0].score_text,'0.50')
        self.books.close();self.books=ReviewStore('book',self.root/'book_reviews.sqlite3')
        self.assertEqual(len(self.books.list_reviews()),3);self.assertEqual(len(self.movies.list_reviews()),1)
        self.books.validate();self.movies.validate()

    def test_invalid_scores_missing_author_and_stale_changes_preserve_data(self):
        for value in (-.5,.25,5.5,'NaN','Infinity','oops'):
            with self.assertRaises(ValueError):rating_steps(value)
        with self.assertRaises(ValueError):self.books.save('A book',4)
        with self.assertRaises(ValueError):self.movies.save('A movie',4,'Not allowed')
        review=self.books.save('A book',4,'Author');updated=self.books.save('New title',4.5,'Author',review)
        before=fingerprint(self.books.path)
        with self.assertRaises(ConflictError):self.books.save('Overwrite',1,'Other',review)
        with self.assertRaises(ConflictError):self.books.delete(review)
        self.assertEqual(fingerprint(self.books.path),before)
        self.books.delete(updated);self.assertEqual(self.books.list_reviews(),[])

    def test_newer_schema_is_refused_without_reset(self):
        self.books.save('Keep',5,'Author');self.books.connection.execute('PRAGMA user_version=99');before=fingerprint(self.books.path)
        with self.assertRaises(StoreError):ReviewStore('book',self.books.path)
        self.assertEqual(fingerprint(self.books.path),before)


class GroupPreferenceTests(unittest.TestCase):
    def test_groups_reject_duplicate_assignments_dashboard_and_bad_names_without_writes(self):
        with TemporaryDirectory() as folder,closing(Preferences(Path(folder)/'settings.sqlite3')) as prefs:
            group={'id':'p','name':'Productivity','tabs':['Calendar','To-Do'],'expanded':True}
            prefs.save_navigation_groups([group]);before=fingerprint(prefs.path)
            for groups in ([{**group,'name':''}],[{**group,'tabs':['Dashboard']}],
                           [group,{**group,'id':'b','name':'Other'}],[group,{**group,'id':'b','name':'productivity','tabs':[]}],
                           [{**group,'name':'Ungrouped'}]):
                with self.assertRaises(ValueError):prefs.save_navigation_groups(groups)
            self.assertEqual(fingerprint(prefs.path),before)
            prefs.save_review_sort('book','score_desc');self.assertEqual(prefs.review_sort('movie'),'title')
            self.assertEqual(prefs.review_sort('book'),'score_desc')

    def test_reordering_preserves_whole_groups_and_rejects_missing_or_duplicate_ids(self):
        with TemporaryDirectory() as folder,closing(Preferences(Path(folder)/'settings.sqlite3')) as prefs:
            groups=[{'id':'a','name':'Work','tabs':['Calendar','To-Do'],'expanded':True},
                    {'id':'b','name':'Goals','tabs':['Habits'],'expanded':False}]
            prefs.save_navigation_groups(groups);prefs.reorder_navigation_groups(['b','a'])
            self.assertEqual(prefs.navigation_groups(),list(reversed(groups)))
            before=fingerprint(prefs.path)
            for order in (['a'],['a','a'],['a','missing'],['a',None]):
                with self.assertRaises(ValueError):prefs.reorder_navigation_groups(order)
            self.assertEqual(fingerprint(prefs.path),before)


class ReviewGroupUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=TemporaryDirectory();self.habits=HabitStore(Path(self.temp.name)/'habits.sqlite3')
        self.app.setStyleSheet(STYLE);self.window=HabitWindow(self.habits);self.window.resize(1180,760);self.window.show();self.app.processEvents()
    def tearDown(self):
        self.window.closing=True;self.window.close();self.window.deleteLater();self.app.processEvents();self.habits.close();self.temp.cleanup()
    def restart(self):
        self.window.close();self.window.deleteLater();self.app.processEvents();self.window=HabitWindow(self.habits);self.window.show();self.app.processEvents()

    def add_review(self,panel,title,steps,author=None):
        def fill():
            dialog=next(d for d in self.app.topLevelWidgets() if isinstance(d,ReviewDialog) and d.isVisible())
            dialog.title.setText(title);dialog.score.setCurrentIndex(steps)
            if author is not None:dialog.author.setText(author)
            else:self.assertIsNone(dialog.author)
            dialog.accept()
        QTimer.singleShot(0,fill);panel.add_button.click()

    def test_real_forms_separate_tabs_sort_edit_delete_and_saved_preferences(self):
        w=self.window;w.navigate_by_name('Book Reviews');books=w.book_reviews
        self.add_review(books,'Z book',2,'Z author');self.add_review(books,'A book',9,'A author')
        books.sort.setCurrentIndex(1);self.assertEqual(books.table.item(0,0).text(),'A book')
        w.navigate_by_name('Movie Reviews');movies=w.movie_reviews;self.add_review(movies,'A movie',0)
        self.assertEqual(movies.table.columnCount(),2);self.assertEqual(movies.table.item(0,1).text(),'0.00')
        self.assertEqual(books.table.columnCount(),3);self.assertEqual(len(w.book_reviews_store.list_reviews()),2)
        self.restart();w=self.window;self.assertEqual(w.book_reviews.sort.currentData(),'score_desc')
        w.navigate_by_name('Movie Reviews');movies=w.movie_reviews;movies.table.selectRow(0)
        with patch('life_dashboard.reviews.QMessageBox.question',return_value=QMessageBox.StandardButton.No):movies.delete_button.click()
        self.assertEqual(movies.table.rowCount(),1)
        with patch('life_dashboard.reviews.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):movies.delete_button.click()
        self.assertEqual(movies.table.rowCount(),0);self.assertEqual(len(w.book_reviews_store.list_reviews()),2)

    def test_failed_review_save_keeps_form_fields_for_retry(self):
        panel=self.window.book_reviews;observed=[]
        def fill():
            dialog=next(d for d in self.app.topLevelWidgets() if isinstance(d,ReviewDialog) and d.isVisible())
            dialog.title.setText('Keep draft');dialog.author.setText('Author');dialog.score.setCurrentIndex(7)
            with patch.object(panel.store,'save',side_effect=OSError('disk unavailable')):dialog.accept()
            observed.append((dialog.isVisible(),dialog.title.text(),dialog.error.text()));dialog.accept()
        QTimer.singleShot(0,fill);panel.add_button.click()
        self.assertEqual(observed,[(True,'Keep draft','disk unavailable')]);self.assertEqual(panel.store.list_reviews()[0].score_text,'3.50')

    def test_group_creation_assignment_collapse_rename_delete_and_restart(self):
        w=self.window;dialog=ManageGroups(w)
        with patch('life_dashboard.navigation_groups.QInputDialog.getText',return_value=('Productivity',True)):dialog.add_button.click()
        ident=dialog.selected_id()
        for name in ('Calendar','To-Do'):
            item=next(dialog.tabs.item(i) for i in range(dialog.tabs.count()) if dialog.tabs.item(i).text()==name)
            item.setCheckState(Qt.CheckState.Checked)
        self.assertEqual(set(w.preferences.navigation_groups()[0]['tabs']),{'Calendar','To-Do'})
        w.tab_list.toggle_group(ident);self.assertFalse(w.preferences.navigation_groups()[0]['expanded'])
        self.assertTrue(next(w.tab_list.item(i) for i in range(w.tab_list.count()) if w.tab_list.item(i).text()=='Calendar').isHidden())
        w.navigate_by_name('Calendar');self.assertEqual(w.pages.currentWidget(),w.calendar)
        self.assertTrue(w.preferences.navigation_groups()[0]['expanded'])
        with patch('life_dashboard.navigation_groups.QInputDialog.getText',return_value=('Work',True)):dialog.rename_button.click()
        dialog.close();dialog.deleteLater();self.restart();w=self.window
        self.assertEqual(w.preferences.navigation_groups()[0]['name'],'Work')
        dialog=ManageGroups(w)
        with patch('life_dashboard.navigation_groups.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):dialog.delete_button.click()
        self.assertEqual(w.preferences.navigation_groups(),[])
        self.assertEqual(set(w.tab_list.item(i).text() for i in range(w.tab_list.count())),set(TAB_IDS[1:]))
        dialog.close();dialog.deleteLater()

    def test_cross_group_tab_drag_is_rejected_without_changing_membership_or_hidden_tabs(self):
        w=self.window;groups=[{'id':'p','name':'Productivity','tabs':['Calendar','To-Do'],'expanded':True},
                             {'id':'g','name':'Goals','tabs':['Habits'],'expanded':True}]
        w.preferences.save_navigation_groups(groups);w.preferences.save_hidden_tabs(['To-Do']);w.tab_list.reload()
        row=next(i for i in range(w.tab_list.count()) if w.tab_list.item(i).text()=='Calendar')
        item=w.tab_list.takeItem(row)
        target=next(i for i in range(w.tab_list.count()) if w.tab_list.item(i).text()=='Habits')
        before=fingerprint(w.preferences.path);w.tab_list.insertItem(target,item)
        with patch.object(w,'show_error') as error:self.assertFalse(w.tab_list.persist())
        self.assertIn('remove',str(error.call_args.args[0]))
        self.assertEqual(fingerprint(w.preferences.path),before)
        self.assertEqual(w.preferences.navigation_groups(),groups);self.assertEqual(w.preferences.hidden_tabs(),['To-Do'])
        self.assertEqual(set(w.preferences.tab_order()),set(TAB_IDS))

    def test_within_group_tab_drag_keeps_hidden_tab_positions(self):
        w=self.window;w.preferences.save_navigation_groups([
            {'id':'a','name':'Work','tabs':['Calendar','To-Do','Grades'],'expanded':True}])
        w.preferences.save_hidden_tabs(['To-Do']);w.tab_list.reload()
        row=next(i for i in range(w.tab_list.count()) if w.tab_list.item(i).text()=='Grades')
        item=w.tab_list.takeItem(row);target=next(i for i in range(w.tab_list.count()) if w.tab_list.item(i).text()=='Calendar')
        w.tab_list.insertItem(target,item);self.assertTrue(w.tab_list.persist())
        self.assertEqual(w.preferences.navigation_groups()[0]['tabs'],['Grades','To-Do','Calendar'])

    def test_sidebar_group_drag_moves_whole_group_with_collapsed_hidden_and_empty_groups(self):
        w=self.window;groups=[{'id':'work','name':'Work','tabs':['Calendar','To-Do'],'expanded':True},
                            {'id':'goals','name':'Goals','tabs':['Habits'],'expanded':False},
                            {'id':'empty','name':'Empty','tabs':[],'expanded':True}]
        w.preferences.save_navigation_groups(groups);w.preferences.save_hidden_tabs(['To-Do']);w.tab_list.reload()
        before={s.path:fingerprint(s.path) for s in (w.store,w.calendar_store,w.pokemon_store)}
        header=next(w.tab_list.item(i) for i in range(w.tab_list.count()) if w.tab_list.item(i).data(Qt.ItemDataRole.UserRole)=='goals' and w.tab_list.item(i).data(HEADER_ROLE))
        self.assertTrue(header.flags()&Qt.ItemFlag.ItemIsDragEnabled);w.tab_list.setCurrentItem(header)
        with patch('life_dashboard.navigation.QDrag') as drag:
            w.tab_list.startDrag(Qt.DropAction.MoveAction)
            mime=drag.return_value.setMimeData.call_args.args[0]
            self.assertEqual(bytes(mime.data(GROUP_MIME)),b'goals')
        target=next(w.tab_list.item(i) for i in range(w.tab_list.count()) if w.tab_list.item(i).data(Qt.ItemDataRole.UserRole)=='work' and w.tab_list.item(i).data(HEADER_ROLE))
        from unittest.mock import Mock
        event=Mock();event.mimeData.return_value=mime;event.source.return_value=w.tab_list
        event.position.return_value=QPointF(w.tab_list.visualItemRect(target).topLeft())
        w.tab_list.dropEvent(event);event.accept.assert_called_once()
        self.assertEqual(w.preferences.navigation_groups(),[groups[1],groups[0],groups[2]])
        # Dropping onto a standalone tab places the group after the other groups.
        standalone=next(w.tab_list.item(i) for i in range(w.tab_list.count()) if w.tab_list.item(i).text()=='Pokemon')
        event.position.return_value=QPointF(w.tab_list.visualItemRect(standalone).center())
        w.tab_list.dropEvent(event)
        self.assertEqual(w.preferences.navigation_groups(),[groups[0],groups[2],groups[1]])
        self.assertEqual({path:fingerprint(path) for path in before},before)
        self.restart();self.assertEqual(self.window.preferences.navigation_groups(),[groups[0],groups[2],groups[1]])
        self.assertEqual(self.window.preferences.hidden_tabs(),['To-Do'])

    def test_manager_group_drag_and_failed_save_restore_saved_order(self):
        w=self.window;groups=[{'id':'a','name':'Work','tabs':['Calendar'],'expanded':True},
                            {'id':'b','name':'Goals','tabs':['Habits'],'expanded':False}]
        w.preferences.save_navigation_groups(groups);dialog=ManageGroups(w)
        item=dialog.groups.takeItem(1);dialog.groups.insertItem(0,item);dialog.groups.setCurrentRow(0)
        dialog.groups.order_changed.emit()
        self.assertEqual(w.preferences.navigation_groups(),list(reversed(groups)));self.assertEqual(dialog.selected_id(),'b')
        item=dialog.groups.takeItem(1);dialog.groups.insertItem(0,item)
        with patch.object(w.preferences,'reorder_navigation_groups',side_effect=OSError('disk unavailable')),patch('life_dashboard.navigation_groups.QMessageBox.warning'):
            dialog.groups.order_changed.emit()
        self.assertEqual([dialog.groups.item(i).data(Qt.ItemDataRole.UserRole) for i in range(2)],['b','a'])
        self.assertEqual(w.preferences.navigation_groups(),list(reversed(groups)))
        dialog.close();dialog.deleteLater()

    def test_manager_lists_only_own_and_unassigned_tabs_and_requires_removal_before_reassignment(self):
        w=self.window;w.preferences.save_navigation_groups([
            {'id':'a','name':'Work','tabs':['Calendar','To-Do'],'expanded':True},
            {'id':'b','name':'Goals','tabs':['Habits'],'expanded':True}])
        w.preferences.save_hidden_tabs(['To-Do']);dialog=ManageGroups(w)
        names=lambda:[dialog.tabs.item(i).text() for i in range(dialog.tabs.count())]
        self.assertNotIn('Habits',names());self.assertIn('Calendar',names());self.assertNotIn('Dashboard',names())
        dialog.groups.setCurrentRow(1);self.assertNotIn('Calendar',names());self.assertNotIn('To-Do',names())
        dialog.groups.setCurrentRow(0)
        next(dialog.tabs.item(i) for i in range(dialog.tabs.count()) if dialog.tabs.item(i).text()=='Calendar').setCheckState(Qt.CheckState.Unchecked)
        dialog.groups.setCurrentRow(1);self.assertIn('Calendar',names())
        next(dialog.tabs.item(i) for i in range(dialog.tabs.count()) if dialog.tabs.item(i).text()=='Calendar').setCheckState(Qt.CheckState.Checked)
        saved=w.preferences.navigation_groups()
        self.assertEqual(saved[0]['tabs'],['To-Do']);self.assertEqual(saved[1]['tabs'],['Habits','Calendar'])
        # An already-open checklist cannot steal a tab assigned elsewhere later.
        stale=next(dialog.tabs.item(i) for i in range(dialog.tabs.count()) if dialog.tabs.item(i).text()=='Quotes')
        saved[0]['tabs'].append('Quotes');w.preferences.save_navigation_groups(saved)
        with patch('life_dashboard.navigation_groups.QMessageBox.warning') as warning:stale.setCheckState(Qt.CheckState.Checked)
        warning.assert_called_once();self.assertEqual(w.preferences.navigation_groups(),saved)
        self.assertNotIn('Quotes',names());self.assertEqual(w.preferences.hidden_tabs(),['To-Do'])
        dialog.close();dialog.deleteLater();self.restart()
        self.assertEqual(self.window.preferences.navigation_groups(),saved)

    def test_standalone_tabs_have_no_heading_and_reordering_keeps_them_outside_groups(self):
        w=self.window
        groups=[{'id':'p','name':'Productivity','tabs':['Calendar'],'expanded':True},
                {'id':'g','name':'Goals','tabs':['Habits','To-Do'],'expanded':False}]
        w.preferences.save_navigation_groups(groups);w.preferences.save_hidden_tabs(['To-Do']);w.tab_list.reload()
        visible_headers=[w.tab_list.item(i).text() for i in range(w.tab_list.count())
                         if w.tab_list.item(i).data(HEADER_ROLE) and not w.tab_list.item(i).isHidden()]
        self.assertEqual(visible_headers,['▾ Productivity','▸ Goals'])
        row=next(i for i in range(w.tab_list.count()) if w.tab_list.item(i).text()=='Movie Reviews')
        item=w.tab_list.takeItem(row)
        target=next(i for i in range(w.tab_list.count()) if w.tab_list.item(i).text()=='Book Reviews')
        w.tab_list.insertItem(target,item);self.assertTrue(w.tab_list.persist())
        self.assertEqual(w.preferences.navigation_groups(),groups)
        self.assertEqual(w.preferences.hidden_tabs(),['To-Do'])
        order=w.preferences.tab_order();self.assertLess(order.index('Movie Reviews'),order.index('Book Reviews'))
        self.restart();w=self.window
        self.assertEqual(w.preferences.navigation_groups(),groups);self.assertEqual(w.preferences.tab_order(),order)
        standalone=next(w.tab_list.item(i) for i in range(w.tab_list.count()) if w.tab_list.item(i).text()=='Movie Reviews')
        self.assertFalse(standalone.isHidden());self.assertIsNone(standalone.data(Qt.ItemDataRole.UserRole))

    def test_deleted_group_members_become_standalone_with_other_groups_remaining(self):
        w=self.window;w.book_reviews_store.save('Keep this review',4,'Author')
        before={store.path:fingerprint(store.path) for store in (w.calendar_store,w.store,w.book_reviews_store,w.movie_reviews_store)}
        w.preferences.save_navigation_groups([
            {'id':'p','name':'Productivity','tabs':['Calendar','To-Do'],'expanded':False},
            {'id':'g','name':'Goals','tabs':['Habits'],'expanded':True}])
        w.preferences.save_hidden_tabs(['To-Do']);w.tab_list.reload();dialog=ManageGroups(w)
        with patch('life_dashboard.navigation_groups.QMessageBox.question',return_value=QMessageBox.StandardButton.No):dialog.delete_button.click()
        self.assertEqual(len(w.preferences.navigation_groups()),2)
        with patch('life_dashboard.navigation_groups.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):dialog.delete_button.click()
        dialog.close();dialog.deleteLater()
        self.assertTrue(w.tab_list.persist());self.assertEqual(w.preferences.navigation_groups()[0]['tabs'],['Habits'])
        calendar=next(w.tab_list.item(i) for i in range(w.tab_list.count()) if w.tab_list.item(i).text()=='Calendar')
        self.assertIsNone(calendar.data(Qt.ItemDataRole.UserRole));self.assertFalse(calendar.isHidden())
        self.assertEqual(w.preferences.hidden_tabs(),['To-Do'])
        self.assertEqual({path:fingerprint(path) for path in before},before)
        self.restart();w=self.window
        self.assertEqual([g['id'] for g in w.preferences.navigation_groups()],['g'])
        self.assertEqual(w.preferences.navigation_groups()[0]['tabs'],['Habits'])
        self.assertEqual(w.book_reviews_store.list_reviews()[0].title,'Keep this review')

    def test_category_drag_and_arrow_order_are_profile_specific_and_persistent(self):
        w=self.window;store=w.wishlists_store;alice=store.add_profile('Alice');general=store.categories(alice.id)[0]['id']
        first=store.save_category(alice,'Books');alice=store.get_profile(alice.id);second=store.save_category(alice,'Clothes')
        bob=store.add_profile('Bob');bob_order=[c['id'] for c in store.categories(bob.id)]
        store.select_profile(alice.id);w.wishlists.refresh(alice.id);panel=w.wishlists
        panel.categories.tabBar().moveTab(2,0)
        self.assertEqual([c['id'] for c in store.categories(alice.id)],[second,general,first])
        panel.categories.setCurrentIndex(0);panel.category_right.click()
        expected=[general,second,first];self.assertEqual([c['id'] for c in store.categories(alice.id)],expected)
        self.assertEqual([c['id'] for c in store.categories(bob.id)],bob_order)
        self.restart();self.assertEqual([c['id'] for c in self.window.wishlists_store.categories(alice.id)],expected)

    def test_invalid_budget_blocks_category_reorder_without_losing_draft(self):
        store=self.window.wishlists_store;person=store.add_profile('Alice');store.save_category(person,'Books')
        panel=self.window.wishlists;panel.refresh(person.id);before=[c['id'] for c in store.categories(person.id)]
        panel.budget_amount.setText('1.234');panel.budget_amount.textEdited.emit('1.234')
        panel.categories.tabBar().moveTab(1,0)
        self.assertEqual([panel.categories.widget(i).property('category_id') for i in range(2)],before)
        self.assertEqual(panel.budget_amount.text(),'1.234');self.assertTrue(panel.budget_dirty)
        panel.budget_dirty=False;panel.refresh()
