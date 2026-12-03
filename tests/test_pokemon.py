"""Pokemon themes/nicknames, safe saves, upgrade preferences, and real forms."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from life_dashboard.calendar_store import ConflictError, StoreError
from life_dashboard.habit_app import HabitWindow, STYLE
from life_dashboard.habit_store import HabitStore
from life_dashboard.pokemon import NicknameDialog, ThemeDialog
from life_dashboard.pokemon_store import POKEMON_TYPES, PokemonStore
from life_dashboard.preferences import Preferences, TAB_IDS
from life_dashboard.storage_migration import fingerprint


class PokemonStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(); self.path = Path(self.temp.name) / 'pokemon.sqlite3'
        self.store = PokemonStore(self.path)

    def tearDown(self): self.store.close(); self.temp.cleanup()

    def test_all_types_start_empty_and_each_theme_and_nickname_survives_restart(self):
        self.assertEqual(len(POKEMON_TYPES), 18)
        for name in POKEMON_TYPES:
            self.assertEqual(self.store.theme(name).text, '')
            self.assertEqual(self.store.list_nicknames(name), [])
        self.store.save_theme(self.store.theme('Fire'), 'Mythical birds\nPhoenix names')
        self.store.save_theme(self.store.theme('Water'), 'Ocean deities')
        self.store.save_nickname('Fire', 'Moltres', 'Fawkes')
        self.store.save_nickname('Water', 'Squirtle', 'Neptune')
        self.store.save_nickname('Fairy', 'Flabébé', 'Rosé')
        self.store.close(); self.store = PokemonStore(self.path)
        self.assertEqual(self.store.theme('Fire').text, 'Mythical birds\nPhoenix names')
        self.assertEqual(self.store.theme('Water').text, 'Ocean deities')
        self.assertEqual(self.store.list_nicknames('Fire')[0].nickname, 'Fawkes')
        self.assertEqual(self.store.list_nicknames('Fairy')[0].pokemon, 'Flabébé')
        self.store.validate()

    def test_corrections_move_only_one_record_and_keep_themes_and_other_records(self):
        self.store.save_theme(self.store.theme('Water'), 'Sea names')
        first = self.store.save_nickname('Water', 'Squirtle', 'Neptune')
        second = self.store.save_nickname('Water', 'Mudkip', 'Triton')
        changed = self.store.save_nickname('Ground', 'Swampert', 'Triton II', second)
        self.assertEqual([e.id for e in self.store.list_nicknames('Water')], [first.id])
        self.assertEqual(changed.id, second.id)
        self.assertEqual(self.store.list_nicknames('Ground')[0].nickname, 'Triton II')
        self.store.delete_nickname(changed)
        self.assertEqual(self.store.list_nicknames('Ground'), [])
        self.assertEqual(self.store.theme('Water').text, 'Sea names')

    def test_invalid_and_stale_saves_or_deletes_do_not_overwrite_existing_data(self):
        theme = self.store.theme('Fire'); self.store.save_theme(theme, 'Mythical birds')
        entry = self.store.save_nickname('Fire', 'Moltres', 'Fawkes')
        self.store.save_nickname('Fire', 'Moltres', 'Phoenix', entry)
        before = fingerprint(self.path)
        for values in (('Unknown', 'X', 'Y'), ('Fire', '', 'Y'), ('Fire', 'X', '  ')):
            with self.assertRaises(ValueError): self.store.save_nickname(*values)
        with self.assertRaises(ConflictError): self.store.save_theme(theme, 'Overwrite')
        with self.assertRaises(ConflictError): self.store.save_nickname('Fire', 'X', 'Y', entry)
        with self.assertRaises(ConflictError): self.store.delete_nickname(entry)
        self.assertEqual(fingerprint(self.path), before)

    def test_newer_schema_and_incomplete_themes_are_refused_without_reset(self):
        self.store.save_nickname('Fire', 'Moltres', 'Fawkes')
        self.store.connection.execute('PRAGMA user_version=99'); before = fingerprint(self.path)
        with self.assertRaises(StoreError): PokemonStore(self.path)
        self.assertEqual(fingerprint(self.path), before)
        self.store.connection.execute('PRAGMA user_version=1')
        self.store.connection.execute("DELETE FROM pokemon_themes WHERE pokemon_type='Water'")
        before = fingerprint(self.path)
        with self.assertRaises(StoreError): PokemonStore(self.path)
        self.assertEqual(fingerprint(self.path), before)

    def test_twelve_tab_settings_upgrade_preserves_order_groups_and_visibility(self):
        with closing(Preferences(self.path.with_name('settings.sqlite3'))) as prefs:
            order = list(TAB_IDS[:12]); order[1:3] = reversed(order[1:3])
            prefs.connection.execute("INSERT INTO preferences VALUES('tab_order',?)", (json.dumps(order),))
            groups = [{'id': 'library', 'name': 'Library', 'tabs': ['Book Reviews'], 'expanded': False}]
            prefs.save_navigation_groups(groups); prefs.save_hidden_tabs(['Movie Reviews'])
            self.assertEqual(prefs.tab_order(), order + ['Pokemon','Animals'])
            self.assertEqual(prefs.navigation_groups(), groups)
            self.assertEqual(prefs.hidden_tabs(), ['Movie Reviews'])


class PokemonUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = TemporaryDirectory(); self.habits = HabitStore(Path(self.temp.name) / 'habits.sqlite3')
        self.app.setStyleSheet(STYLE); self.window = HabitWindow(self.habits)
        self.window.resize(1180, 760); self.window.show(); self.window.navigate_by_name('Pokemon'); self.app.processEvents()

    def tearDown(self):
        self.window.closing = True; self.window.close(); self.window.deleteLater()
        self.app.processEvents(); self.habits.close(); self.temp.cleanup()

    def form(self, cls, fill, click):
        def enter():
            dialog = next(w for w in self.app.topLevelWidgets() if isinstance(w, cls) and w.isVisible())
            fill(dialog); dialog.accept()
        QTimer.singleShot(0, enter); click()

    def test_type_themes_add_edit_delete_and_restart_using_real_controls(self):
        w = self.window; panel = w.pokemon
        self.assertEqual(w.pages.count(), 14); self.assertEqual(panel.type.count(), 18)
        self.assertIn('No nicknames', panel.empty.text()); self.assertFalse(panel.edit_button.isEnabled())
        before = {s.path: fingerprint(s.path) for s in (w.store, w.calendar_store, w.book_reviews_store)}
        panel.type.setCurrentText('Fire')
        self.form(ThemeDialog, lambda d: d.text.setPlainText('Mythical birds'), panel.theme_button.click)
        self.assertEqual(panel.theme_text.toPlainText(), 'Mythical birds')
        def add(dialog): dialog.pokemon.setText('Moltres'); dialog.nickname.setText('Fawkes')
        self.form(NicknameDialog, add, panel.add_button.click)
        self.assertEqual([panel.table.horizontalHeaderItem(i).text() for i in range(2)], ['Used nickname', 'Pokemon / species'])
        self.assertEqual([panel.table.item(0, i).text() for i in range(2)], ['Fawkes', 'Moltres'])
        panel.table.selectRow(0)
        def edit(dialog): dialog.type.setCurrentText('Flying'); dialog.nickname.setText('Phoenix')
        self.form(NicknameDialog, edit, panel.edit_button.click)
        self.assertEqual(panel.pokemon_type(), 'Flying'); self.assertEqual(panel.table.rowCount(), 1)
        panel.type.setCurrentText('Fire'); self.assertEqual(panel.table.rowCount(), 0)
        self.assertEqual(panel.theme_text.toPlainText(), 'Mythical birds')
        w.close(); w.deleteLater(); self.app.processEvents()
        self.window = HabitWindow(self.habits); w = self.window; w.show(); w.navigate_by_name('Pokemon')
        panel = w.pokemon; panel.type.setCurrentText('Flying'); panel.table.selectRow(0)
        self.assertEqual([panel.table.item(0, i).text() for i in range(2)], ['Phoenix', 'Moltres'])
        self.assertEqual({path: fingerprint(path) for path in before}, before)
        with patch('life_dashboard.pokemon.QMessageBox.question', return_value=QMessageBox.StandardButton.No): panel.delete_button.click()
        self.assertEqual(panel.table.rowCount(), 1)
        with patch('life_dashboard.pokemon.QMessageBox.question', return_value=QMessageBox.StandardButton.Yes): panel.delete_button.click()
        self.assertEqual(panel.table.rowCount(), 0)

    def test_failed_saves_and_cancel_leave_drafts_and_saved_records_unchanged(self):
        panel = self.window.pokemon; before = fingerprint(panel.store.path)
        dialog = ThemeDialog(panel); dialog.text.setPlainText('Keep this theme draft')
        with patch.object(panel.store, 'save_theme', side_effect=OSError('disk unavailable')): dialog.accept()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Rejected)
        self.assertEqual(dialog.text.toPlainText(), 'Keep this theme draft'); self.assertIn('disk unavailable', dialog.error.text())
        dialog.reject(); dialog.deleteLater()
        dialog = NicknameDialog(panel); dialog.pokemon.setText('Eevee'); dialog.nickname.setText('Nova')
        with patch.object(panel.store, 'save_nickname', side_effect=OSError('disk unavailable')): dialog.accept()
        self.assertEqual(dialog.nickname.text(), 'Nova'); self.assertIn('disk unavailable', dialog.error.text())
        dialog.reject(); dialog.deleteLater()
        self.assertEqual(fingerprint(panel.store.path), before)
