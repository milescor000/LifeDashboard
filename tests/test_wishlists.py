"""Wishlist isolation, durable edits, guarded deletion, and failed-save safety."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication,QMessageBox

from life_dashboard.calendar_store import ConflictError,StoreError
from life_dashboard.habit_app import HabitWindow,STYLE
from life_dashboard.habit_store import HabitStore
from life_dashboard.storage_migration import fingerprint
from life_dashboard.wishlists_store import WishlistsStore


class WishlistsStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.path=Path(self.temp.name)/'wishlists.sqlite3'
        self.store=WishlistsStore(self.path)
    def tearDown(self):self.store.close();self.temp.cleanup()

    def test_empty_start_profile_isolation_selection_and_restart(self):
        self.assertEqual(self.store.list_profiles(),[]);self.assertIsNone(self.store.selected_id())
        alice=self.store.add_profile(' Alice ')
        alice=self.store.save_notes(alice,'A book\nScarf — blue\n<plain text>')
        bob=self.store.add_profile('Bob');bob=self.store.save_notes(bob,'Bicycle bell')
        self.store.select_profile(alice.id)
        self.store.close();self.store=WishlistsStore(self.path)
        self.assertEqual(self.store.selected_id(),alice.id)
        self.assertEqual(self.store.get_profile(alice.id).notes,'A book\nScarf — blue\n<plain text>')
        self.assertEqual(self.store.get_profile(bob.id).notes,'Bicycle bell')
        self.assertEqual(self.store.get_profile(alice.id).name,'Alice')
        self.store.validate()

    def test_blank_and_duplicate_names_are_rejected_without_replacing_notes(self):
        alice=self.store.add_profile('Alice');self.store.save_notes(alice,'Original notes')
        for name in ('','   ','Alice',' alice ','ALICE'):
            with self.assertRaises(ValueError):self.store.add_profile(name)
        self.assertEqual(len(self.store.list_profiles()),1)
        self.assertEqual(self.store.get_profile(alice.id).notes,'Original notes')

    def test_delete_only_removes_selected_profile_and_clears_last_selection(self):
        alice=self.store.add_profile('Alice');alice=self.store.save_notes(alice,'Book')
        bob=self.store.add_profile('Bob');bob=self.store.save_notes(bob,'Bell')
        self.store.select_profile(alice.id);self.store.delete_profile(alice)
        self.assertIsNone(self.store.get_profile(alice.id))
        self.assertEqual(self.store.get_profile(bob.id),bob)
        self.assertEqual(self.store.selected_id(),bob.id)
        self.store.delete_profile(bob)
        self.assertEqual(self.store.list_profiles(),[]);self.assertIsNone(self.store.selected_id())
        self.store.validate()

    def test_stale_edits_and_deletes_cannot_overwrite_another_instance(self):
        alice=self.store.add_profile('Alice')
        with closing(WishlistsStore(self.path)) as other:
            updated=other.save_notes(other.get_profile(alice.id),'Changed elsewhere')
            with self.assertRaises(ConflictError):self.store.save_notes(alice,'Stale edit')
            with self.assertRaises(ConflictError):self.store.delete_profile(alice)
            self.assertEqual(self.store.get_profile(alice.id),updated)

    def test_failed_save_rolls_back_notes_and_revision(self):
        person=self.store.add_profile('Person');before=fingerprint(self.path)
        self.store.connection.execute("CREATE TEMP TRIGGER reject_save BEFORE UPDATE ON wishlist_profiles BEGIN SELECT RAISE(ABORT,'simulated write failure'); END")
        with self.assertRaises(sqlite3.IntegrityError):self.store.save_notes(person,'Keep draft')
        self.assertEqual(fingerprint(self.path),before)

    def test_newer_and_unrecognized_schemas_are_not_reset(self):
        self.store.add_profile('Person');self.store.close()
        with closing(sqlite3.connect(self.path,isolation_level=None)) as connection:
            connection.execute('PRAGMA user_version=99')
        before=fingerprint(self.path)
        with self.assertRaises(StoreError):WishlistsStore(self.path)
        self.assertEqual(fingerprint(self.path),before)


class WishlistsUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.habits=HabitStore(self.root/'habits.sqlite3');self.app.setStyleSheet(STYLE)
        self.window=HabitWindow(self.habits);self.window.show();self.window.navigate_by_name('Wishlists');self.app.processEvents()
        self.panel=self.window.wishlists
    def tearDown(self):
        self.window.closing=True;self.window.close();self.window.deleteLater();self.app.processEvents()
        self.habits.close();self.temp.cleanup()

    def add_person(self,name):
        with patch('life_dashboard.wishlists.QInputDialog.getText',return_value=(name,True)):
            self.panel.add_button.click()
        return self.panel.profile

    def test_add_edit_switch_restart_and_delete_confirmation(self):
        self.assertIn('No people',self.panel.description.text());self.assertFalse(self.panel.editor.isEnabled())
        alice=self.add_person('Alice');self.panel.editor.setPlainText('A book\nA scarf')
        bob=self.add_person('Bob');self.assertEqual(self.panel.editor.toPlainText(),'')
        self.panel.editor.setPlainText('A bell')
        self.panel.people.setCurrentIndex(self.panel.people.findData(alice.id))
        self.assertEqual(self.panel.editor.toPlainText(),'A book\nA scarf')
        self.assertEqual(self.window.wishlists_store.get_profile(bob.id).notes,'A bell')
        self.window.close();self.window.deleteLater();self.app.processEvents()
        self.window=HabitWindow(self.habits);self.window.show();self.window.navigate_by_name('Wishlists');self.panel=self.window.wishlists
        self.assertEqual(self.panel.profile.id,alice.id)
        self.assertEqual(self.panel.editor.toPlainText(),'A book\nA scarf')
        with patch('life_dashboard.wishlists.QMessageBox.question',return_value=QMessageBox.StandardButton.No):self.panel.delete_button.click()
        self.assertIsNotNone(self.window.wishlists_store.get_profile(alice.id))
        with patch('life_dashboard.wishlists.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):self.panel.delete_button.click()
        self.assertEqual(self.panel.profile.id,bob.id);self.assertEqual(self.panel.editor.toPlainText(),'A bell')
        with patch('life_dashboard.wishlists.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):self.panel.delete_button.click()
        self.assertFalse(self.panel.editor.isEnabled());self.assertIn('No people',self.panel.description.text())

    def test_failed_autosave_retains_text_and_blocks_switching_until_retry(self):
        alice=self.add_person('Alice');self.panel.editor.setPlainText('Original')
        bob=self.add_person('Bob');self.panel.people.setCurrentIndex(self.panel.people.findData(alice.id))
        with patch.object(self.window.wishlists_store,'save_notes',side_effect=OSError('disk unavailable')):
            self.panel.editor.setPlainText('Unsaved gift ideas')
            self.assertTrue(self.panel.dirty);self.assertIn('Not saved',self.panel.status.text())
            self.panel.people.setCurrentIndex(self.panel.people.findData(bob.id))
            self.window.navigate(0);self.window.refresh_all()
            self.assertEqual(self.window.pages.currentIndex(),6)
            self.assertEqual(self.panel.profile.id,alice.id)
            self.assertEqual(self.panel.editor.toPlainText(),'Unsaved gift ideas')
            self.assertEqual(self.window.wishlists_store.get_profile(alice.id).notes,'Original')
            with patch('life_dashboard.habit_app.QMessageBox.warning'):
                self.window.close()
            self.assertFalse(self.window.closing)
        self.panel.retry_button.click()
        self.assertFalse(self.panel.dirty)
        self.assertEqual(self.window.wishlists_store.get_profile(alice.id).notes,'Unsaved gift ideas')
        self.panel.people.setCurrentIndex(self.panel.people.findData(bob.id))
        self.assertEqual(self.panel.editor.toPlainText(),'')

    def test_conflicting_external_edit_preserves_both_versions_until_reload_confirmed(self):
        alice=self.add_person('Alice');self.panel.editor.setPlainText('Original')
        with closing(WishlistsStore(self.window.wishlists_store.path)) as other:
            other.save_notes(other.get_profile(alice.id),'External update')
        self.panel.editor.setPlainText('Local draft')
        self.assertTrue(self.panel.dirty)
        self.assertEqual(self.window.wishlists_store.get_profile(alice.id).notes,'External update')
        with patch('life_dashboard.wishlists.QMessageBox.question',return_value=QMessageBox.StandardButton.No):self.panel.reload_saved()
        self.assertEqual(self.panel.editor.toPlainText(),'Local draft')
        with patch('life_dashboard.wishlists.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):self.panel.reload_saved()
        self.assertFalse(self.panel.dirty);self.assertEqual(self.panel.editor.toPlainText(),'External update')

    def test_statistics_exposes_only_week_month_year(self):
        panel=self.window.statistics
        self.assertEqual([panel.period.itemText(i) for i in range(panel.period.count())],['Weekly','Monthly','Yearly'])
        self.window.statistics_service.refresh(force=True)
        self.assertEqual(self.window.statistics_store.connection.execute("SELECT count(*) FROM habit_statistics WHERE period='up_to_date'").fetchone()[0],0)


if __name__=='__main__':unittest.main()
