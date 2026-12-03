"""PRP policy parity, atomic category operations, CSV safety, and Animals UI."""
import ast
from contextlib import closing
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication,QEvent,QTimer,Qt
from PySide6.QtWidgets import QApplication,QMessageBox

from life_dashboard.animals import AnimalCategories,AnimalEditor,AnimalMoveDialog,AnimalProfile
from life_dashboard.animals_policy import DETAIL_FIELDS,METRICS,CSV_FIELDS,SCALE_GUIDES,overall_score
from life_dashboard.animals_store import AnimalsStore
from life_dashboard.animals_transfer import read_prp_folder,export_rankings
from life_dashboard.calendar_store import ConflictError,StoreError
from life_dashboard.data_recovery import create_backup
from life_dashboard.habit_app import HabitWindow,STYLE
from life_dashboard.habit_store import HabitStore
from life_dashboard.preferences import Preferences,TAB_IDS
from life_dashboard.recovery_ui import RecoveryDialog
from life_dashboard.storage_migration import fingerprint


def details():return {key:'Profile text for '+key for key in DETAIL_FIELDS}
def ratings(value=3):return {key:value for key in METRICS}


def write_prp(path,name='Crested gecko',value='3.123456'):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=CSV_FIELDS[:-2]);writer.writeheader()
        writer.writerow({'Name':name,**details(),**ratings(value),'Overall Score':'0'})


class AnimalPolicyTests(unittest.TestCase):
    def test_original_weights_and_full_scales_are_preserved_without_running_reference_code(self):
        self.assertEqual(overall_score(ratings(1)),10000);self.assertEqual(overall_score(ratings(5)),50000)
        self.assertEqual(overall_score(ratings('3.123456')),31235)
        for metric,expected in (('Availability',31667),('Hardiness',30875),('Noise',30500)):
            scores=ratings();scores[metric]=5;self.assertEqual(overall_score(scores),expected)
        source=Path(__file__).parents[1]/'resources/prp source code/text.py'
        tree=ast.parse(source.read_text());scales=[]
        for node in tree.body:
            if isinstance(node,ast.FunctionDef) and node.name.endswith('_scale'):
                scales.append('\n'.join(call.value.args[0].value for call in node.body
                    if isinstance(call,ast.Expr) and isinstance(call.value,ast.Call) and isinstance(call.value.func,ast.Name) and call.value.func.id=='print'))
        self.assertEqual(set(SCALE_GUIDES.values()),set(scales));self.assertEqual(len(SCALE_GUIDES),20)
        for value in (0,5.01,-1,'NaN','Infinity'):
            scores=ratings();scores['Availability']=value
            with self.assertRaises(ValueError):overall_score(scores)


class AnimalStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name);self.path=self.root/'animals.sqlite3';self.store=AnimalsStore(self.path)
    def tearDown(self):self.store.close();self.temp.cleanup()

    def category(self,group_name='Reptiles',type_name='Geckos'):
        group=self.store.save_group(group_name);kind=self.store.save_type(group.id,type_name);return group.id,kind.id
    def animal(self,ident,name='Crested gecko',value=3):return self.store.save_animal(ident,name,details(),ratings(value))

    def test_empty_start_crud_profile_precision_and_restart(self):
        self.assertEqual(self.store.groups(),[]);self.assertEqual(self.store.ranked(),[])
        group,kind=self.category();animal=self.animal(kind,value='3.123456')
        changed=self.store.save_animal(kind,'New common name',animal.details,animal.scores,animal)
        self.assertEqual(changed.scores['Corey'],'3.123456');self.assertEqual(changed.overall,31235)
        self.store.save_group('Lizards',self.store.get_group(group))
        self.store.save_type(group,'Arboreal',self.store.get_type(kind))
        self.store.close();self.store=AnimalsStore(self.path)
        loaded=self.store.get_animal(animal.id)
        self.assertEqual((loaded.name,loaded.group_name,loaded.type_name),('New common name','Lizards','Arboreal'))
        self.assertEqual(loaded.details,details());self.store.validate()
        self.store.delete_animal(loaded);self.assertEqual(self.store.ranked(),[])

    def test_names_are_unique_in_scope_and_duplicate_moves_or_merges_do_not_lose_data(self):
        group,first=self.category();second=self.store.save_type(group,'Other').id
        animal=self.animal(first);self.animal(second,'CRESTED GECKO')
        before=fingerprint(self.path)
        with self.assertRaises(ValueError):self.animal(first,'crested GECKO')
        with self.assertRaises(ValueError):self.store.move_animal(animal,second)
        with self.assertRaises(ValueError):self.store.merge_types(self.store.get_type(first),self.store.get_type(second))
        self.assertEqual(fingerprint(self.path),before);self.assertEqual(len(self.store.ranked()),2)

    def test_move_type_move_animal_and_merge_keep_ids_fields_and_rankings(self):
        group,first=self.category();other,second=self.category('Amphibians','Salamanders')
        a=self.animal(first,'A gecko',4);b=self.animal(first,'B gecko',2);c=self.animal(second,'Axolotl',3)
        self.store.save_type(other,'Geckos',self.store.get_type(first))
        self.assertEqual(self.store.get_animal(a.id).group_name,'Amphibians')
        moved=self.store.move_animal(a,second);self.assertEqual(moved.id,a.id);self.assertEqual(moved.details,a.details)
        self.store.merge_types(self.store.get_type(first),self.store.get_type(second))
        self.assertIsNone(self.store.get_type(first));self.assertEqual([a.id for a in self.store.ranked(type_id=second)],[a.id,c.id,b.id])
        self.assertEqual(self.store.get_animal(b.id).scores,b.scores);self.assertEqual(self.store.ranked(group_id=group),[])
        self.store.validate()

    def test_failed_move_and_stale_delete_cannot_change_saved_records(self):
        group,first=self.category();second=self.store.save_type(group,'Other').id;animal=self.animal(first)
        stale_type=self.store.get_type(first);stale_group=self.store.get_group(group)
        self.animal(first,'Another animal');before=fingerprint(self.path)
        with self.assertRaises(ConflictError):self.store.delete_type(stale_type)
        with self.assertRaises(ConflictError):self.store.delete_group(stale_group)
        with patch.object(self.store,'_touch',side_effect=OSError('simulated failure after move')):
            with self.assertRaises(OSError):self.store.move_animal(animal,second)
        self.assertEqual(fingerprint(self.path),before)
        updated=self.store.save_animal(first,'Edited',animal.details,animal.scores,animal)
        with self.assertRaises(ConflictError):self.store.delete_animal(animal)
        self.assertEqual(self.store.get_animal(updated.id).name,'Edited')

    def test_group_and_type_deletions_only_cascade_their_own_contents(self):
        group,kind=self.category();other,second=self.category('Birds','Parrots');keep=self.animal(second,'Conure')
        self.animal(kind);self.store.delete_type(self.store.get_type(kind))
        self.assertEqual(self.store.get_animal(keep.id),keep);self.assertIsNotNone(self.store.get_group(group))
        self.store.delete_group(self.store.get_group(group));self.assertEqual(len(self.store.groups()),1)
        self.assertEqual(self.store.get_group(other).name,'Birds')

    def test_rankings_are_global_top64_or_group_or_type_with_consistent_ties(self):
        group,kind=self.category();other,second=self.category('Birds','Parrots')
        for index in range(70):self.animal(kind,f'Animal {index:02d}',3)
        winner=self.animal(second,'Winner',5)
        self.assertEqual(len(self.store.ranked(limit=64)),64);self.assertEqual(self.store.ranked(limit=64)[0].id,winner.id)
        self.assertEqual(len(self.store.ranked(group_id=group)),70)
        self.assertEqual([a.name for a in self.store.ranked(type_id=kind)[:2]],['Animal 00','Animal 01'])
        self.assertEqual(len(self.store.ranked(group_id=other)),1)

    def test_prp_import_and_export_preserve_profiles_scales_and_original_files(self):
        source=self.root/'prp';path=source/'Reptiles'/'Geckos.csv';write_prp(path)
        (path.parent/'combined_summary.csv').write_text('generated report,ignore this')
        original=path.read_bytes();counts=self.store.import_catalog(read_prp_folder(source))
        self.assertEqual(counts,(1,1,1));animal=self.store.ranked()[0]
        self.assertEqual(animal.scores['Corey'],'3.123456');self.assertEqual(animal.overall,31235)
        self.assertEqual(path.read_bytes(),original)
        exported=export_rankings(self.root/'report.csv',self.store.ranked())
        with exported.open(encoding='utf-8-sig',newline='') as stream:row=next(csv.DictReader(stream))
        self.assertEqual(row['Overall Score'],'3.1235');self.assertEqual(row['Source Group'],'Reptiles')
        self.assertEqual(row['Scientific Name'],details()['Scientific Name']);self.assertEqual(row['Corey'],'3.123456')
        before=fingerprint(self.path)
        with self.assertRaises(ValueError):self.store.import_catalog(read_prp_folder(source))
        self.assertEqual(fingerprint(self.path),before)

    def test_invalid_import_or_partial_import_failure_keeps_existing_data(self):
        group,kind=self.category();self.animal(kind);before=fingerprint(self.path)
        with self.assertRaises(ValueError):self.store.import_catalog([('Birds','Parrots',[('Bad',details(),ratings('NaN'))])])
        catalog=[('Birds','Parrots',[('First',details(),ratings()),('Second',details(),ratings())])]
        original=self.store._insert_animal;calls=[]
        def fail(*args):
            result=original(*args);calls.append(result)
            if len(calls)==2:raise OSError('disk full')
            return result
        with patch.object(self.store,'_insert_animal',side_effect=fail):
            with self.assertRaises(OSError):self.store.import_catalog(catalog)
        self.assertEqual(fingerprint(self.path),before)
        bad=self.root/'bad'/'Birds'/'Parrots.csv';bad.parent.mkdir(parents=True);bad.write_text('Name,Availability\nBad,3\n')
        with self.assertRaises(ValueError):read_prp_folder(self.root/'bad')

    def test_failed_export_preserves_previous_output_and_newer_database_is_refused(self):
        group,kind=self.category();self.animal(kind);output=self.root/'report.csv';output.write_text('original output')
        with patch('life_dashboard.animals_transfer.os.replace',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):export_rankings(output,self.store.ranked())
        self.assertEqual(output.read_text(),'original output');self.assertEqual(list(self.root.glob('.animals-export-*')),[])
        self.store.connection.execute('PRAGMA user_version=99');before=fingerprint(self.path)
        with self.assertRaises(StoreError):AnimalsStore(self.path)
        self.assertEqual(fingerprint(self.path),before)

    def test_old_sidebar_settings_append_animals_without_changing_saved_groups(self):
        with closing(Preferences(self.root/'settings.sqlite3')) as prefs:
            import json
            order=list(TAB_IDS[:-1]);order[1:3]=reversed(order[1:3])
            prefs.connection.execute("INSERT INTO preferences VALUES('tab_order',?)",(json.dumps(order),))
            groups=[{'id':'library','name':'Library','tabs':['Pokemon'],'expanded':False}]
            prefs.save_navigation_groups(groups);prefs.save_hidden_tabs(['Calendar'])
            self.assertEqual(prefs.tab_order(),order+['Animals']);self.assertEqual(prefs.navigation_groups(),groups)
            self.assertEqual(prefs.hidden_tabs(),['Calendar'])


class AnimalsUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name);self.habits=HabitStore(self.root/'habits.sqlite3')
        self.app.setStyleSheet(STYLE);self.window=HabitWindow(self.habits);self.window.resize(1180,760);self.window.show()
        self.window.navigate_by_name('Animals');self.app.processEvents()
    def tearDown(self):
        self.window.closing=True;self.window.close();self.window.store.close();self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        self.app.processEvents();self.habits.close();self.temp.cleanup()
    def form(self,cls,fill,click):
        errors=[]
        def enter():
            dialog=next(d for d in self.app.topLevelWidgets() if isinstance(d,cls) and d.isVisible())
            try:fill(dialog);dialog.accept()
            except Exception as error:errors.append(error);dialog.reject()
        QTimer.singleShot(0,enter);click()
        if errors:raise errors[0]
    def seed(self):
        s=self.window.animals_store;group=s.save_group('Reptiles');kind=s.save_type(group.id,'Geckos')
        self.window.animals.refresh();return group.id,kind.id

    def test_real_category_controls_animal_editor_profile_and_cancelled_delete(self):
        panel=self.window.animals;self.assertEqual(self.window.pages.count(),14);self.assertFalse(panel.add_button.isEnabled())
        manager=AnimalCategories(panel)
        with patch('life_dashboard.animals.QInputDialog.getText',return_value=('Reptiles',True)):manager.controls['Add group'].click()
        with patch('life_dashboard.animals.QInputDialog.getText',return_value=('Geckos',True)):manager.controls['Add type'].click()
        manager.close();manager.deleteLater();self.assertTrue(panel.add_button.isEnabled())
        def fill(d):
            d.name.setText('Crested gecko');d.fields['Scientific Name'].setText('Correlophus ciliatus')
            for score in d.scores.values():score.load(3)
        self.form(AnimalEditor,fill,panel.add_button.click)
        self.assertEqual(panel.table.item(0,1).text(),'Crested gecko');self.assertEqual(panel.table.item(0,2).text(),'3.00')
        panel.table.selectRow(0);animal=panel.selected();profile=AnimalProfile(panel,animal)
        self.assertIn('Correlophus ciliatus',profile.text.toPlainText());self.assertIn('Kathryn: 3.00',profile.text.toPlainText())
        profile.reject();profile.deleteLater()
        with patch('life_dashboard.animals.QMessageBox.question',return_value=QMessageBox.StandardButton.No):panel.delete_button.click()
        self.assertEqual(panel.table.rowCount(),1)
        def edit(d):d.name.setText('Edited gecko');d.scores['Corey'].load(5)
        self.form(AnimalEditor,edit,panel.edit_button.click)
        self.assertEqual(panel.table.item(0,1).text(),'Edited gecko')
        with patch('life_dashboard.animals.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):panel.delete_button.click()
        self.assertEqual(panel.table.rowCount(),0)

    def test_form_failure_retains_fields_scores_and_unedited_import_precision(self):
        group,kind=self.seed();panel=self.window.animals;store=panel.store
        animal=store.save_animal(kind,'Precise',details(),ratings('3.123456'));panel.refresh()
        editor=AnimalEditor(panel,animal)
        self.assertEqual(editor.scores['Corey'].precise_value(),__import__('decimal').Decimal('3.123456'))
        with patch.object(store,'save_animal',side_effect=OSError('disk unavailable')):editor.accept()
        self.assertEqual(editor.name.text(),'Precise');self.assertIn('disk unavailable',editor.error.text())
        editor.accept();editor.deleteLater();self.assertEqual(store.get_animal(animal.id).scores['Corey'],'3.123456')

    def test_move_merge_scoped_rankings_and_full_restore_reopen_animals_owner(self):
        group,first=self.seed();store=self.window.animals_store;second=store.save_type(group,'Other').id
        animal=store.save_animal(first,'Crested gecko',details(),ratings(4));panel=self.window.animals;panel.show_type(first);panel.table.selectRow(0)
        self.form(AnimalMoveDialog,lambda d:d.destination.setCurrentIndex(d.destination.findData(second)),panel.move_button.click)
        self.assertEqual(panel.type.currentData(),second);self.assertEqual(panel.table.item(0,1).text(),'Crested gecko')
        with patch('life_dashboard.animals.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):
            dialog=AnimalMoveDialog(panel,store.get_type(first),'merge');dialog.destination.setCurrentIndex(dialog.destination.findData(second));dialog.accept();dialog.deleteLater()
        self.assertIsNone(store.get_type(first))
        archive=create_backup(self.root,self.root/'animals.ldbackup');store.delete_animal(store.get_animal(animal.id));panel.refresh()
        recovery=RecoveryDialog(self.window)
        with patch('life_dashboard.recovery_ui.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes),patch('life_dashboard.recovery_ui.QMessageBox.information'):
            self.assertTrue(recovery.restore_from(archive))
        self.window.navigate_by_name('Animals');self.assertEqual(panel.table.item(0,1).text(),'Crested gecko')
        recovery.deleteLater()

    def test_import_export_controls_and_three_ranking_views(self):
        path=self.root/'prp'/'Reptiles'/'Geckos.csv';write_prp(path);before=path.read_bytes();panel=self.window.animals
        with patch('life_dashboard.animals.QFileDialog.getExistingDirectory',return_value=str(path.parent.parent)),\
             patch('life_dashboard.animals.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes),\
             patch('life_dashboard.animals.QMessageBox.information'):
            panel.import_button.click()
        self.assertEqual(path.read_bytes(),before)
        for mode in range(3):
            panel.view.setCurrentIndex(mode);self.assertEqual(panel.table.rowCount(),1)
        output=self.root/'ranking.csv'
        with patch('life_dashboard.animals.QFileDialog.getSaveFileName',return_value=(str(output),'CSV')),patch('life_dashboard.animals.QMessageBox.information'):
            panel.export()
        self.assertTrue(output.is_file());self.assertIn('3.123456',output.read_text(encoding='utf-8-sig'))
