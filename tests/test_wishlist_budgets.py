"""Categorized gifts, exact budgets, migration, and destructive-action boundaries."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QTimer,Qt
from PySide6.QtWidgets import QApplication,QMessageBox

from life_dashboard.calendar_store import ConflictError
from life_dashboard.habit_app import HabitWindow,STYLE
from life_dashboard.habit_store import HabitStore
from life_dashboard.storage_migration import fingerprint
from life_dashboard.wishlists import GiftDialog,parse_money,money
from life_dashboard.wishlists_store import WishlistsStore


class BudgetStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.path=Path(self.temp.name)/'wishlists.sqlite3'
        self.store=WishlistsStore(self.path);self.alice=self.store.add_profile('Alice');self.bob=self.store.add_profile('Bob')
        self.general=self.store.categories(self.alice.id)[0]['id']
    def tearDown(self):self.store.close();self.temp.cleanup()
    def alice_now(self):return self.store.get_profile(self.alice.id)
    def add(self,title,price=None,category=None):return self.store.save_item(self.alice_now(),category or self.general,title,price)

    def test_categories_required_unique_per_person_and_safe_to_remove(self):
        self.assertEqual([c['name'] for c in self.store.categories(self.alice.id)],['General'])
        clothes=self.store.save_category(self.alice_now(),'Clothes')
        with self.assertRaises(ValueError):self.store.save_category(self.alice_now(),' clothes ')
        # The same category name is fine for a different person.
        self.store.save_category(self.store.get_profile(self.bob.id),'Clothes')
        gift=self.add('Scarf',category=clothes)
        with self.assertRaises(ValueError):self.store.delete_category(self.alice_now(),clothes)
        with self.assertRaises(ValueError):self.store.delete_category(self.alice_now(),self.general)
        with self.assertRaises(ValueError):self.store.save_item(self.alice_now(),self.store.categories(self.bob.id)[0]['id'],'Wrong person')
        self.store.save_item(self.alice_now(),self.general,'Scarf',None,gift)
        self.store.delete_category(self.alice_now(),clothes)
        self.store.save_category(self.alice_now(),'Ideas',self.general)
        self.assertEqual(self.store.categories(self.alice.id)[0]['name'],'Ideas');self.store.validate()

    def test_budget_totals_optional_price_zero_over_budget_and_restart(self):
        gifts=[self.add('A',10),self.add('B',20),self.add('Unknown'),self.add('Free',0)]
        for gift in gifts:self.store.select_item(self.alice_now(),gift,True)
        self.store.save_budget(self.alice_now(),25)
        state=self.store.budget(self.alice.id)
        self.assertEqual((state['amount'],state['spent'],state['unpriced']),(25,30,1))
        self.assertEqual(state['amount']-state['spent'],-5)
        # Editing a selected item's price updates the plan, not a stale snapshot.
        self.store.save_item(self.alice_now(),self.general,'A revised',15,gifts[0])
        self.store.select_item(self.alice_now(),gifts[1],False)
        self.store.close();self.store=WishlistsStore(self.path)
        self.assertEqual(self.store.budget(self.alice.id)['spent'],15)
        self.assertEqual(self.store.budget(self.bob.id)['items'],[])
        self.assertEqual(len(self.store.items(self.alice.id)),4)
        self.store.validate()

    def test_purchased_only_deletes_selected_for_one_person_and_resets_budget(self):
        selected=self.add('Book',1250);kept=self.add('Scarf',3000)
        bob_gift=self.store.save_item(self.store.get_profile(self.bob.id),self.store.categories(self.bob.id)[0]['id'],'Bell',500)
        self.store.select_item(self.store.get_profile(self.bob.id),bob_gift,True)
        self.store.save_budget(self.store.get_profile(self.bob.id),5000)
        bob_before=[dict(row) for row in self.store.items(self.bob.id)]
        self.store.select_item(self.alice_now(),selected,True);self.store.save_budget(self.alice_now(),2000)
        self.store.purchased(self.alice_now())
        self.assertEqual([row['id'] for row in self.store.items(self.alice.id)],[kept])
        self.assertEqual(self.store.budget(self.alice.id),{'amount':None,'spent':0,'unpriced':0,'items':[]})
        self.assertEqual([dict(row) for row in self.store.items(self.bob.id)],bob_before)
        self.assertEqual(self.store.budget(self.bob.id)['amount'],5000)
        self.assertEqual(len(self.store.categories(self.alice.id)),1)

    def test_purchase_failure_rolls_back_items_budget_and_revision(self):
        selected=self.add('Book',1250);self.store.select_item(self.alice_now(),selected,True)
        self.store.save_budget(self.alice_now(),2000);before=fingerprint(self.path)
        self.store.connection.execute("CREATE TEMP TRIGGER reject_reset BEFORE UPDATE ON wishlist_budgets BEGIN SELECT RAISE(ABORT,'simulated disk failure'); END")
        with self.assertRaises(sqlite3.IntegrityError):self.store.purchased(self.alice_now())
        self.assertEqual(fingerprint(self.path),before)

    def test_stale_purchase_cannot_delete_gifts_added_after_confirmation(self):
        gift=self.add('Book');self.store.select_item(self.alice_now(),gift,True);stale=self.alice_now()
        with closing(WishlistsStore(self.path)) as other:
            other.save_item(other.get_profile(stale.id),self.general,'Added elsewhere',100)
        before=fingerprint(self.path)
        with self.assertRaises(ConflictError):self.store.purchased(stale)
        self.assertEqual(fingerprint(self.path),before)

    def test_profile_deletion_cascades_categories_items_and_budget_only_for_that_person(self):
        gift=self.add('Book');self.store.select_item(self.alice_now(),gift,True)
        self.store.delete_profile(self.alice_now())
        self.assertEqual(self.store.categories(self.alice.id),[]);self.assertEqual(self.store.items(self.alice.id),[])
        self.assertEqual(self.store.connection.execute('SELECT count(*) FROM wishlist_budgets').fetchone()[0],1)
        self.assertIsNotNone(self.store.get_profile(self.bob.id));self.store.validate()

    def test_invalid_amounts_do_not_write(self):
        before=fingerprint(self.path)
        for value in (-1,True,1.5,10**15):
            with self.assertRaises(ValueError):self.store.save_budget(self.alice_now(),value)
            with self.assertRaises(ValueError):self.add('Invalid',value)
        self.assertEqual(fingerprint(self.path),before)
        for text in ('-1','NaN','Infinity','1.001','1e999999999','abc','100000000000000'):
            with self.assertRaises(ValueError):parse_money(text)
        self.assertEqual(parse_money('0'),0);self.assertIsNone(parse_money(' '))
        self.assertEqual(parse_money('12.30'),1230);self.assertEqual(money(10),'0.10')


class WishlistMigrationTests(unittest.TestCase):
    def test_v1_backup_preserves_exact_original_rows_and_converts_lines_once(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'wishlists.sqlite3'
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.executescript((Path(__file__).parent/'fixtures/wishlists_v1.sql').read_text())
                connection.execute("INSERT INTO wishlist_profiles(id,name,notes,revision) VALUES('a','Alice',?,7)",('  A book  \n\nScarf — blue\nA book\n',))
                connection.execute("UPDATE wishlist_state SET selected_profile_id='a'")
                original=connection.execute('SELECT * FROM wishlist_profiles').fetchall()
            before=fingerprint(path)
            with closing(WishlistsStore(path)) as store:
                self.assertEqual([tuple(row) for row in store.connection.execute('SELECT * FROM wishlist_profiles')],original)
                self.assertEqual(store.selected_id(),'a')
                self.assertEqual([row['title'] for row in store.items('a')],['A book','Scarf — blue','A book'])
                self.assertTrue(all(row['price_cents'] is None for row in store.items('a')))
                self.assertEqual(store.connection.execute('PRAGMA user_version').fetchone()[0],2)
                store.validate()
            backups=list(Path(folder).glob('wishlists.before-v1-to-v2-*.sqlite3'))
            self.assertEqual(len(backups),1);self.assertEqual(fingerprint(backups[0]),before)
            with closing(WishlistsStore(path)) as store:self.assertEqual(len(store.items('a')),3)
            self.assertEqual(len(list(Path(folder).glob('wishlists.before-v1-to-v2-*.sqlite3'))),1)

    def test_failed_upgrade_keeps_original_and_verified_backup(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'wishlists.sqlite3'
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.executescript((Path(__file__).parent/'fixtures/wishlists_v1.sql').read_text())
                connection.execute("INSERT INTO wishlist_profiles(id,name,notes) VALUES('a','Alice','Book')")
            before=fingerprint(path)
            with patch.object(WishlistsStore,'validate',side_effect=OSError('simulated failure')):
                with self.assertRaises(OSError):WishlistsStore(path)
            self.assertEqual(fingerprint(path),before)
            self.assertEqual(fingerprint(next(Path(folder).glob('wishlists.before-v1-to-v2-*.sqlite3'))),before)


class WishlistBudgetUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=TemporaryDirectory();self.habits=HabitStore(Path(self.temp.name)/'habits.sqlite3')
        self.app.setStyleSheet(STYLE);self.window=HabitWindow(self.habits);self.window.show();self.window.navigate_by_name('Wishlists')
        self.panel=self.window.wishlists
        with patch('life_dashboard.wishlists.QInputDialog.getText',return_value=('Alice',True)):self.panel.add_button.click()
    def tearDown(self):
        self.window.closing=True;self.window.close();self.window.deleteLater();self.app.processEvents();self.habits.close();self.temp.cleanup()
    def gift_dialog(self,title,price,edit=False):
        def fill():
            dialog=next(widget for widget in self.app.topLevelWidgets() if isinstance(widget,GiftDialog) and widget.isVisible())
            dialog.title.setText(title);dialog.price.setText(price);dialog.accept()
        QTimer.singleShot(0,fill)
        (self.panel.edit_item_button if edit else self.panel.add_item_button).click()

    def test_real_dialog_categories_editing_live_budget_and_confirmed_purchase(self):
        self.assertEqual(self.panel.categories.tabText(0),'General')
        with patch('life_dashboard.wishlists.QInputDialog.getText',return_value=('Books',True)):self.panel.add_category_button.click()
        self.assertEqual(self.panel.categories.tabText(self.panel.categories.currentIndex()),'Books')
        self.gift_dialog('Book','12.30');self.gift_dialog('Unpriced','')
        table=self.panel.categories.currentWidget();table.selectRow(0);self.gift_dialog('Book revised','15.50',edit=True)
        table=self.panel.categories.currentWidget();table.item(0,2).setCheckState(Qt.CheckState.Checked)
        table=self.panel.categories.currentWidget();table.item(1,2).setCheckState(Qt.CheckState.Checked)
        self.panel.budget_amount.setText('20.00');self.panel.budget_amount.textEdited.emit('20.00');self.assertTrue(self.panel.flush())
        self.assertIn('15.50',self.panel.budget_summary.text());self.assertIn('4.50',self.panel.budget_summary.text())
        self.assertIn('1 unpriced',self.panel.budget_summary.text());self.assertEqual(self.panel.budget_table.rowCount(),2)
        with patch('life_dashboard.wishlists.QMessageBox.question',return_value=QMessageBox.StandardButton.No):self.panel.purchase_button.click()
        self.assertEqual(self.panel.budget_table.rowCount(),2)
        with patch('life_dashboard.wishlists.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):self.panel.purchase_button.click()
        self.assertEqual(self.panel.budget_table.rowCount(),0);self.assertEqual(self.panel.budget_amount.text(),'')
        self.assertEqual(self.window.wishlists_store.items(self.panel.profile.id),[])

    def test_invalid_budget_retains_draft_and_blocks_navigation_until_corrected(self):
        self.panel.budget_amount.setText('20.005');self.panel.budget_amount.textEdited.emit('20.005')
        self.window.navigate(0);self.assertEqual(self.window.pages.currentIndex(),6)
        self.assertTrue(self.panel.budget_dirty);self.assertEqual(self.panel.budget_amount.text(),'20.005')
        self.panel.refresh();self.assertEqual(self.panel.budget_amount.text(),'20.005')
        self.panel.budget_amount.setText('20.00');self.panel.budget_amount.textEdited.emit('20.00');self.panel.retry_button.click()
        self.window.navigate(0);self.assertEqual(self.window.pages.currentIndex(),0)

    def test_remove_from_budget_keeps_gift_and_switching_keeps_separate_plans(self):
        self.gift_dialog('Book','10.00');table=self.panel.categories.currentWidget();table.item(0,2).setCheckState(Qt.CheckState.Checked)
        alice=self.panel.profile.id;self.panel.budget_table.selectRow(0);self.panel.remove_budget_button.click()
        self.assertEqual(len(self.window.wishlists_store.items(alice)),1);self.assertEqual(self.panel.budget_table.rowCount(),0)
        table=self.panel.categories.currentWidget();table.item(0,2).setCheckState(Qt.CheckState.Checked)
        with patch('life_dashboard.wishlists.QInputDialog.getText',return_value=('Bob',True)):self.panel.add_button.click()
        self.assertEqual(self.panel.budget_table.rowCount(),0)
        self.panel.people.setCurrentIndex(self.panel.people.findData(alice));self.assertEqual(self.panel.budget_table.rowCount(),1)

    def test_failed_gift_save_keeps_dialog_values_for_retry(self):
        checked=[]
        def exercise():
            dialog=next(widget for widget in self.app.topLevelWidgets() if isinstance(widget,GiftDialog) and widget.isVisible())
            dialog.title.setText('Keep this draft');dialog.price.setText('12.30')
            with patch.object(self.window.wishlists_store,'save_item',side_effect=OSError('disk unavailable')):dialog.accept()
            checked.append((dialog.isVisible(),dialog.title.text(),dialog.price.text(),dialog.error.text()))
            dialog.accept()
        QTimer.singleShot(0,exercise);self.panel.add_item_button.click()
        self.assertEqual(checked,[(True,'Keep this draft','12.30','disk unavailable')])
        self.assertEqual(self.window.wishlists_store.items(self.panel.profile.id)[0]['price_cents'],1230)


if __name__=='__main__':unittest.main()
