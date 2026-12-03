"""Full backups are verified before replacement and recover interrupted installs."""
from contextlib import closing
from datetime import date,datetime,timedelta
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile,ZIP_DEFLATED

from life_dashboard.calendar_store import CalendarStore,CalendarEntry,StoreError
from life_dashboard.habit_store import HabitStore
from life_dashboard.macro_store import MacroStore
from life_dashboard.macro_service import MacroService
from life_dashboard.preferences import Preferences
from life_dashboard.wishlists_store import WishlistsStore
from life_dashboard.todo_store import TodoStore
from life_dashboard.grades_store import GradesStore
from life_dashboard.quotes_store import QuotesStore
from life_dashboard.review_store import ReviewStore
from life_dashboard.pokemon_store import PokemonStore
from life_dashboard.animals_store import AnimalsStore
from life_dashboard.animals_policy import DETAIL_FIELDS,METRICS
from life_dashboard.scripture_store import ScriptureStore
from life_dashboard.scripture_service import ScriptureService
from life_dashboard.statistics_store import StatisticsStore
from life_dashboard.statistics_service import StatisticsService
from life_dashboard.state import OccurrenceOverride
from life_dashboard.storage_migration import fingerprint
from life_dashboard.data_recovery import create_backup,restore_backup,validate_archive,file_hash,DATABASES
from life_dashboard.data_recovery import LEGACY_DATABASES,PRE_STATISTICS_DATABASES,PRE_SCRIPTURE_DATABASES,PRE_WISHLISTS_DATABASES,PRE_TODO_DATABASES,PRE_GRADES_QUOTES_DATABASES,PRE_REVIEW_DATABASES,PRE_POKEMON_DATABASES,PRE_ANIMALS_DATABASES


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name);self.opened=[]
        self.open_stores();self.day=date.today()
        entry=CalendarEntry('Saved recurring',self.day,self.day,'Weekly','09:00')
        entry.excluded.add(self.day+timedelta(days=7))
        entry.overrides[self.day]=OccurrenceOverride(self.day+timedelta(days=1),'')
        self.cal.save(entry)
        self.hab.log_focus(self.day);self.hab.log_break(self.day)
        h=self.hab.add_habit('Precise','quantity',8.123456789,'hours','short')
        self.hab.set_habit_value(h,self.day,8.987654321)
        self.service.add_entry(self.day,self.macro.list_foods('Banana')[0],1.5)
        self.prefs.save_hidden_tabs(['Calendar'])
        self.prefs.save_dashboard_layout([{'id':'schedule','visible':False},{'id':'study','visible':True}])
        alice=self.wishlists.add_profile('Alice')
        self.wishlists.save_notes(alice,'A book\nA warm scarf')
        bob=self.wishlists.add_profile('Bob')
        self.wishlists.save_notes(bob,'A bicycle bell')
        self.wishlists.select_profile(alice.id)
        alice=self.wishlists.get_profile(alice.id)
        books=self.wishlists.save_category(alice,'Books')
        gift=self.wishlists.save_item(self.wishlists.get_profile(alice.id),books,'A priced book',1230)
        self.wishlists.select_item(self.wishlists.get_profile(alice.id),gift,True)
        self.wishlists.save_budget(self.wishlists.get_profile(alice.id),5000)
        first=self.todos.add('First task');second=self.todos.add('Priority task')
        self.todos.reorder(self.todos.list_tasks(),[second.id,first.id])
        self.todos.update(self.todos.get(first.id),completed=True)
        course=self.grades.save_class('Math',9300,9000);self.grades.save_week(course,self.day,9125,9850,0)
        self.quotes.save('A saved quote','Author');self.quotes.quote_of_day(self.day)
        self.books.save('Saved book',4.5,'Book author');self.movies.save('Saved movie',0)
        self.pokemon.save_theme(self.pokemon.theme('Fire'),'Mythical birds')
        self.pokemon.save_nickname('Fire','Moltres','Fawkes')
        group=self.animals.save_group('Reptiles');kind=self.animals.save_type(group.id,'Geckos')
        self.animals.save_animal(kind.id,'Crested gecko',{key:'Saved profile' for key in DETAIL_FIELDS},{key:3 for key in METRICS})
        self.prefs.save_review_sort('book','score_desc')
        self.archive=self.root/'saved.ldbackup'
        ticks=[0.0];started=datetime.now().astimezone()
        scripture_service=ScriptureService(self.scripture,self.hab,clock=lambda:ticks[0],wall=lambda:ticks[0],now=lambda:started+timedelta(seconds=ticks[0]))
        session=scripture_service.start()
        for _ in range(600):
            ticks[0]+=1;scripture_service.poll(session)
        scripture_service.complete(session,'A reflection retained by full backup.')
        StatisticsService(self.statistics,self.hab).refresh()
        self.expected=self.snapshot()
        create_backup(self.root,self.archive)

    def open_stores(self):
        self.cal=CalendarStore(self.root/'calendar.sqlite3');self.hab=HabitStore(self.root/'habits.sqlite3');self.prefs=Preferences(self.root/'settings.sqlite3')
        self.macro=MacroStore(self.root/'macro_tracker.sqlite3');self.service=MacroService(self.macro,self.hab)
        self.statistics=StatisticsStore(self.root/'statistics.sqlite3')
        self.scripture=ScriptureStore(self.root/'scripture_study.sqlite3')
        self.wishlists=WishlistsStore(self.root/'wishlists.sqlite3')
        self.todos=TodoStore(self.root/'todos.sqlite3')
        self.grades=GradesStore(self.root/'grades.sqlite3');self.quotes=QuotesStore(self.root/'quotes.sqlite3')
        self.books=ReviewStore('book',self.root/'book_reviews.sqlite3');self.movies=ReviewStore('movie',self.root/'movie_reviews.sqlite3')
        self.pokemon=PokemonStore(self.root/'pokemon.sqlite3')
        self.animals=AnimalsStore(self.root/'animals.sqlite3')
        self.opened.extend((self.cal,self.hab,self.prefs,self.macro,self.statistics,self.scripture,self.wishlists,self.todos,self.grades,self.quotes,self.books,self.movies,self.pokemon,self.animals))

    def close_stores(self):
        for s in self.opened:s.close()

    def tearDown(self):self.close_stores();self.temp.cleanup()

    def snapshot(self):return {name:fingerprint(self.root/name) for name in DATABASES}

    def mutate(self):
        animal=self.animals.ranked()[0]
        self.animals.save_animal(animal.type_id,'Changed animal',animal.details,{key:5 for key in METRICS},animal)
        self.pokemon.save_theme(self.pokemon.theme('Fire'),'Changed theme')
        self.pokemon.save_nickname('Water','Squirtle','Neptune')
        self.books.save('Updated book',5,'Book author',self.books.list_reviews()[0])
        self.movies.save('Later movie',3.5)
        course=self.grades.list_classes()[0]
        self.grades.save_week(course,self.day,9500,9900,self.grades.week(course.id,self.day)['revision'])
        self.quotes.save('A changed quote','Author',self.quotes.list_quotes()[0])
        self.todos.add('Later task')
        self.hab.log_focus(self.day)
        self.cal.save(CalendarEntry('Later record',self.day,self.day,'Homework'))
        self.prefs.save_hidden_tabs([])
        alice=next(profile for profile in self.wishlists.list_profiles() if profile.name=='Alice')
        self.wishlists.save_notes(alice,'A later gift idea')
        self.wishlists.save_budget(self.wishlists.get_profile(alice.id),9999)
        for gift in self.wishlists.items(alice.id,selected_only=True):
            self.wishlists.select_item(self.wishlists.get_profile(alice.id),gift['id'],False)

    def test_round_trip_preserves_exact_calendar_habits_and_all_preferences(self):
        self.mutate();previous=self.snapshot()
        safety=restore_backup(self.archive,self.root,self.close_stores)
        self.assertEqual(self.snapshot(),self.expected)
        self.assertTrue(safety.exists())
        with TemporaryDirectory() as verify:
            validate_archive(safety,verify)
            self.assertEqual({name:fingerprint(Path(verify)/name) for name in DATABASES},previous)
        self.open_stores()
        self.assertEqual(self.hab.get_day(self.day).credited,60)
        self.assertEqual(self.prefs.hidden_tabs(),['Calendar'])
        self.assertEqual(self.prefs.dashboard_layout()[0],{'id':'schedule','visible':False})
        h=next(h for h in self.hab.list_habits() if h.name=='Precise')
        self.assertEqual(self.hab.habit_value(h,self.day),8.987654321)
        self.assertEqual(self.hab.target_for_day(h,self.day)['goal'],8.123456789)
        self.assertEqual(self.scripture.history(1)[0]['notes'],'A reflection retained by full backup.')
        self.assertEqual(self.scripture.progress()['next_ordinal'],2)
        self.assertEqual([(p.name,p.notes) for p in self.wishlists.list_profiles()],[('Alice','A book\nA warm scarf'),('Bob','A bicycle bell')])
        alice=next(p for p in self.wishlists.list_profiles() if p.name=='Alice')
        self.assertEqual((self.wishlists.budget(alice.id)['amount'],self.wishlists.budget(alice.id)['spent']),(5000,1230))
        self.assertEqual([task.title for task in self.todos.list_tasks()],['Priority task'])
        self.assertEqual(len(self.todos.list_tasks(True)),1)
        self.assertEqual(self.grades.week(self.grades.list_classes()[0].id,self.day)['current_grade'],9125)
        self.assertEqual(self.quotes.quote_of_day(self.day).text,'A saved quote')
        self.assertEqual(self.books.list_reviews()[0].score_text,'4.50');self.assertEqual(self.movies.list_reviews()[0].score_text,'0.00')
        self.assertEqual(self.pokemon.theme('Fire').text,'Mythical birds')
        self.assertEqual(self.pokemon.list_nicknames('Fire')[0].nickname,'Fawkes')
        self.assertEqual(self.pokemon.list_nicknames('Water'),[])
        self.assertEqual(self.animals.ranked()[0].name,'Crested gecko');self.assertEqual(self.animals.ranked()[0].overall,30000)

    def test_thirteen_file_backup_initializes_animals_and_retains_current_profiles_in_safety_copy(self):
        with TemporaryDirectory() as folder:
            work=Path(folder);files={}
            for name in PRE_ANIMALS_DATABASES:
                files[name]=work/name
                with closing(sqlite3.connect(self.root/name)) as source,closing(sqlite3.connect(files[name])) as target:source.backup(target)
            old_order=['Dashboard','Pokemon','Calendar','Habits','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews']
            with closing(sqlite3.connect(files['settings.sqlite3'],isolation_level=None)) as connection:
                connection.execute("INSERT INTO preferences VALUES('tab_order',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(old_order),))
            info={name:{'sha256':file_hash(path),'records':fingerprint(path)} for name,path in files.items()}
            archive=work/'thirteen-files.ldbackup'
            with ZipFile(archive,'w',ZIP_DEFLATED) as bundle:
                bundle.writestr('manifest.json',json.dumps({'application':'LifeDashboard','format':9,'files':info}))
                for name,path in files.items():bundle.write(path,name)
            before=file_hash(archive);safety=restore_backup(archive,self.root,self.close_stores);self.open_stores()
            self.assertEqual(file_hash(archive),before);self.assertEqual(self.animals.groups(),[])
            self.assertEqual(self.animals.ranked(),[]);self.assertEqual(self.prefs.tab_order(),old_order+['Animals'])
            self.assertEqual(self.prefs.hidden_tabs(),['Calendar']);self.assertEqual(self.hab.get_day(self.day).credited,60)
            with TemporaryDirectory() as verify:
                manifest=validate_archive(safety,verify)
                self.assertEqual(manifest['format'],10);self.assertEqual(len(manifest['files']),14)
                with closing(AnimalsStore(Path(verify)/'animals.sqlite3')) as store:
                    self.assertEqual(store.ranked()[0].name,'Crested gecko')

    def test_checksummed_invalid_animal_score_is_rejected_before_restore(self):
        with TemporaryDirectory() as folder:
            work=Path(folder);manifest=validate_archive(self.archive,work);path=work/'animals.sqlite3'
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.execute('UPDATE animals SET overall=50000')
            manifest['files']['animals.sqlite3']={'sha256':file_hash(path),'records':fingerprint(path)}
            archive=self.root/'invalid-animal.ldbackup';self.rebuild_archive(archive,work,manifest)
            before=self.snapshot();close=unittest.mock.Mock()
            with self.assertRaisesRegex(StoreError,'animal profile or weighted score'):restore_backup(archive,self.root,close)
            close.assert_not_called();self.assertEqual(self.snapshot(),before)

    def test_previous_twelve_file_archive_initializes_pokemon_and_protects_current_nicknames(self):
        with TemporaryDirectory() as folder:
            work=Path(folder);files={}
            for name in PRE_POKEMON_DATABASES:
                files[name]=work/name
                with closing(sqlite3.connect(self.root/name)) as source,closing(sqlite3.connect(files[name])) as target:source.backup(target)
            old_order=['Dashboard','Book Reviews','Calendar','Habits','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Movie Reviews']
            with closing(sqlite3.connect(files['settings.sqlite3'],isolation_level=None)) as connection:
                connection.execute("INSERT INTO preferences VALUES('tab_order',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(old_order),))
            info={name:{'sha256':file_hash(path),'records':fingerprint(path)} for name,path in files.items()}
            archive=work/'twelve-files.ldbackup'
            with ZipFile(archive,'w',ZIP_DEFLATED) as bundle:
                bundle.writestr('manifest.json',json.dumps({'application':'LifeDashboard','format':8,'files':info}))
                for name,path in files.items():bundle.write(path,name)
            before=file_hash(archive)
            safety=restore_backup(archive,self.root,self.close_stores);self.open_stores()
            self.assertEqual(file_hash(archive),before)
            self.assertEqual(self.prefs.tab_order(),old_order+['Pokemon','Animals'])
            self.assertEqual(self.prefs.hidden_tabs(),['Calendar'])
            self.assertEqual(self.books.list_reviews()[0].title,'Saved book')
            self.assertEqual(self.pokemon.theme('Fire').text,'');self.assertEqual(self.pokemon.list_nicknames('Fire'),[])
            with TemporaryDirectory() as verify:
                manifest=validate_archive(safety,verify)
                self.assertEqual(manifest['format'],10);self.assertEqual(len(manifest['files']),14)
                with closing(PokemonStore(Path(verify)/'pokemon.sqlite3')) as store:
                    self.assertEqual(store.theme('Fire').text,'Mythical birds')
                    self.assertEqual(store.list_nicknames('Fire')[0].nickname,'Fawkes')

    def test_checksummed_invalid_pokemon_data_is_rejected_before_restore(self):
        with TemporaryDirectory() as folder:
            work=Path(folder);manifest=validate_archive(self.archive,work);path=work/'pokemon.sqlite3'
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.execute("UPDATE pokemon_nicknames SET nickname=' padded '")
            manifest['files']['pokemon.sqlite3']={'sha256':file_hash(path),'records':fingerprint(path)}
            archive=self.root/'invalid-pokemon.ldbackup';self.rebuild_archive(archive,work,manifest)
            before=self.snapshot();close=unittest.mock.Mock()
            with self.assertRaisesRegex(StoreError,'Pokemon nickname'):restore_backup(archive,self.root,close)
            close.assert_not_called();self.assertEqual(self.snapshot(),before)

    def test_old_grade_schema_archive_upgrades_in_staging_and_preserves_extra_credit_in_safety_copy(self):
        with TemporaryDirectory() as folder:
            work=Path(folder);manifest=validate_archive(self.archive,work);path=work/'grades.sqlite3';path.unlink()
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.executescript((Path(__file__).parent/'fixtures/grades_v1.sql').read_text())
                connection.execute("INSERT INTO grade_semesters VALUES('legacy',?,1)",(self.day.isoformat(),))
                connection.execute("INSERT INTO grade_classes VALUES('old-class','legacy','Original class',9300,9000,3)")
                from life_dashboard.grades_store import week_start
                connection.execute("INSERT INTO grade_weeks VALUES('old-class',?,9125,NULL,4)",(week_start(self.day).isoformat(),))
            manifest['files']['grades.sqlite3']={'sha256':file_hash(path),'records':fingerprint(path)}
            archive=self.root/'old-grades.ldbackup';self.rebuild_archive(archive,work,manifest);before=file_hash(archive)
            course=self.grades.list_classes()[0]
            self.grades.save_week(course,self.day,10525,11050,self.grades.week(course.id,self.day)['revision'])
            safety=restore_backup(archive,self.root,self.close_stores);self.open_stores()
            self.assertEqual(file_hash(archive),before)
            self.assertEqual(self.grades.connection.execute('PRAGMA user_version').fetchone()[0],2)
            restored=self.grades.week('old-class',self.day)
            self.assertEqual((restored['current_grade'],restored['maximum_grade'],restored['revision']),(9125,None,4))
            self.assertEqual(self.grades.list_classes()[0].name,'Original class')
            with TemporaryDirectory() as verify:
                validate_archive(safety,verify)
                with closing(GradesStore(Path(verify)/'grades.sqlite3')) as store:
                    self.assertEqual(store.week(course.id,self.day)['current_grade'],10525)
                    self.assertEqual(store.week(course.id,self.day)['maximum_grade'],11050)

    def test_corrupt_archive_never_touches_current_data_or_closes_stores(self):
        invalid=self.root/'bad.ldbackup';invalid.write_bytes(b'not a backup')
        self.mutate();current=self.snapshot();close=unittest.mock.Mock()
        with self.assertRaises(StoreError):restore_backup(invalid,self.root,close)
        close.assert_not_called();self.assertEqual(self.snapshot(),current)
        self.assertFalse(list(self.root.glob('LifeDashboard-before-restore-*.ldbackup')))

    def rebuild_archive(self,path,files,manifest):
        with ZipFile(path,'w',ZIP_DEFLATED) as z:
            z.writestr('manifest.json',json.dumps(manifest))
            for name in DATABASES:z.write(files/name,name)

    def test_checksummed_but_invalid_settings_are_rejected(self):
        with TemporaryDirectory() as work:
            work=Path(work);manifest=validate_archive(self.archive,work)
            settings=work/'settings.sqlite3'
            with closing(sqlite3.connect(settings,isolation_level=None)) as c:
                c.execute("INSERT INTO preferences VALUES('hidden_tabs',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(['Dashboard']),))
            manifest['files']['settings.sqlite3']={'sha256':file_hash(settings),'records':fingerprint(settings)}
            invalid=self.root/'wrong-settings.ldbackup';self.rebuild_archive(invalid,work,manifest)
            current=self.snapshot()
            with self.assertRaises(StoreError):restore_backup(invalid,self.root,self.close_stores)
            self.assertEqual(self.snapshot(),current)

    def test_no_partial_restore_or_path_traversal_archives(self):
        invalid=self.root/'partial.ldbackup'
        with ZipFile(invalid,'w') as z:
            z.writestr('../escape.txt','no');z.writestr('manifest.json','{}')
        current=self.snapshot()
        with self.assertRaises(StoreError):restore_backup(invalid,self.root,self.close_stores)
        self.assertEqual(self.snapshot(),current);self.assertFalse((self.root.parent/'escape.txt').exists())

    def test_interrupted_restore_resumes_before_normal_stores_open(self):
        self.mutate();previous=self.snapshot()
        import os
        original=os.replace
        def fail_habits(source,target):
            if Path(target)==self.root/'habits.sqlite3':raise OSError('simulated interruption')
            return original(source,target)
        with patch('life_dashboard.data_recovery.os.replace',side_effect=fail_habits):
            with self.assertRaises(OSError):restore_backup(self.archive,self.root,self.close_stores)
        self.assertEqual(json.loads((self.root/'storage-restore.json').read_text())['phase'],'prepared')
        # CalendarStore prepares recovery before allowing any normal owner access.
        self.open_stores()
        self.assertEqual(self.snapshot(),self.expected)
        self.assertEqual(json.loads((self.root/'storage-restore.json').read_text())['phase'],'complete')
        safety=next(self.root.glob('LifeDashboard-before-restore-*.ldbackup'))
        with TemporaryDirectory() as work:
            validate_archive(safety,work)
            self.assertEqual({name:fingerprint(Path(work)/name) for name in DATABASES},previous)
        self.hab.log_focus(self.day);later=fingerprint(self.root/'habits.sqlite3')
        self.close_stores();self.open_stores()
        self.assertEqual(fingerprint(self.root/'habits.sqlite3'),later)

    def test_newer_current_data_is_refused_instead_of_overwritten(self):
        self.mutate()
        def external_old_app_write():
            self.close_stores()
            with closing(sqlite3.connect(self.root/'calendar.sqlite3',isolation_level=None)) as c:
                c.execute("UPDATE calendar_events SET title='External write'")
        with self.assertRaisesRegex(StoreError,'changed during restore'):
            restore_backup(self.archive,self.root,external_old_app_write)
        with closing(sqlite3.connect(self.root/'calendar.sqlite3')) as c:
            self.assertEqual({r[0] for r in c.execute('SELECT title FROM calendar_events')},{'External write'})
        self.assertTrue(list(self.root.glob('LifeDashboard-before-restore-*.ldbackup')))

    def test_failed_backup_keeps_existing_archive_and_all_data(self):
        archive_before=self.archive.read_bytes();current=self.snapshot()
        with patch('life_dashboard.data_recovery.ZipFile.write',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):create_backup(self.root,self.archive)
        self.assertEqual(self.archive.read_bytes(),archive_before);self.assertEqual(self.snapshot(),current)

    def test_validation_cannot_overwrite_an_existing_profile(self):
        current=self.snapshot()
        with self.assertRaisesRegex(StoreError,'empty working directory'):
            validate_archive(self.archive,self.root)
        self.assertEqual(self.snapshot(),current)

    def test_legacy_three_database_backup_gets_a_seeded_macro_database(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);files={}
            for name in LEGACY_DATABASES:
                files[name]=work/name
                with closing(sqlite3.connect(self.root/name)) as source,closing(sqlite3.connect(files[name])) as target:
                    source.backup(target)
            with closing(sqlite3.connect(files['settings.sqlite3'],isolation_level=None)) as settings:
                settings.execute("UPDATE preferences SET value=? WHERE key='tab_order'",(json.dumps(['Dashboard','Calendar','Habits']),))
            info={name:{'sha256':file_hash(path),'records':fingerprint(path)} for name,path in files.items()}
            legacy=work/'legacy.ldbackup'
            with ZipFile(legacy,'w',ZIP_DEFLATED) as bundle:
                bundle.writestr('manifest.json',json.dumps({'application':'LifeDashboard','format':1,'created_at':'legacy','files':info}))
                for name,path in files.items():bundle.write(path,name)
            with TemporaryDirectory() as verify:
                validate_archive(legacy,verify)
                self.assertTrue((Path(verify)/'macro_tracker.sqlite3').is_file())
            restore_backup(legacy,self.root,self.close_stores)
            self.open_stores()
            self.assertEqual(self.prefs.tab_order(),['Dashboard','Calendar','Habits','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals'])
            self.assertEqual(len(self.macro.list_foods()),35)

    def test_previous_four_database_backup_restores_with_statistics_initialized(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);files={}
            for name in PRE_STATISTICS_DATABASES:
                files[name]=work/name
                with closing(sqlite3.connect(self.root/name)) as source,closing(sqlite3.connect(files[name])) as target:
                    source.backup(target)
            with closing(sqlite3.connect(files['settings.sqlite3'],isolation_level=None)) as settings:
                settings.execute("INSERT INTO preferences VALUES('tab_order',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(['Dashboard','Habits','Calendar','Macro Tracker']),))
            info={name:{'sha256':file_hash(path),'records':fingerprint(path)} for name,path in files.items()}
            archive=work/'previous.ldbackup'
            with ZipFile(archive,'w',ZIP_DEFLATED) as bundle:
                bundle.writestr('manifest.json',json.dumps({'application':'LifeDashboard','format':2,'files':info}))
                for name,path in files.items():bundle.write(path,name)
            with TemporaryDirectory() as verify:
                validate_archive(archive,verify)
                with closing(StatisticsStore(Path(verify)/'statistics.sqlite3')) as store:
                    store.validate()
            restore_backup(archive,self.root,self.close_stores)
            self.open_stores()
            self.assertEqual(self.prefs.tab_order(),['Dashboard','Habits','Calendar','Macro Tracker','Statistics','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals'])
            StatisticsService(self.statistics,self.hab).refresh()
            self.assertTrue(self.statistics.summaries('year',self.day.replace(month=1,day=1)))
            self.assertEqual(self.hab.get_day(self.day).credited,60)

    def test_checksummed_but_out_of_year_statistics_are_rejected(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);manifest=validate_archive(self.archive,work)
            path=work/'statistics.sqlite3'
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.execute("UPDATE habit_statistics SET period_start='2000-01-01' WHERE rowid=(SELECT min(rowid) FROM habit_statistics)")
            manifest['files']['statistics.sqlite3']={'sha256':file_hash(path),'records':fingerprint(path)}
            invalid=self.root/'invalid-statistics.ldbackup';self.rebuild_archive(invalid,work,manifest)
            before=self.snapshot()
            with self.assertRaisesRegex(StoreError,'calendar year'):
                restore_backup(invalid,self.root,self.close_stores)
            self.assertEqual(self.snapshot(),before)

    def test_previous_five_database_backup_initializes_scripture_without_losing_other_owners(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);files={}
            for name in PRE_SCRIPTURE_DATABASES:
                files[name]=work/name
                with closing(sqlite3.connect(self.root/name)) as source,closing(sqlite3.connect(files[name])) as target:
                    source.backup(target)
            with closing(sqlite3.connect(files['settings.sqlite3'],isolation_level=None)) as connection:
                connection.execute("INSERT INTO preferences VALUES('tab_order',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(['Dashboard','Statistics','Habits','Calendar','Macro Tracker']),))
            info={name:{'sha256':file_hash(path),'records':fingerprint(path)} for name,path in files.items()}
            old=work/'five-files.ldbackup'
            with ZipFile(old,'w',ZIP_DEFLATED) as bundle:
                bundle.writestr('manifest.json',json.dumps({'application':'LifeDashboard','format':3,'files':info}))
                for name,path in files.items():bundle.write(path,name)
            safety=restore_backup(old,self.root,self.close_stores)
            self.open_stores()
            self.assertEqual(self.prefs.tab_order(),['Dashboard','Statistics','Habits','Calendar','Macro Tracker','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals'])
            self.assertEqual(self.scripture.history(1),[])
            self.assertEqual(self.scripture.progress()['next_ordinal'],1)
            self.assertEqual(self.hab.get_day(self.day).credited,60)
            with TemporaryDirectory() as verify:
                validate_archive(safety,verify)
                with closing(ScriptureStore(Path(verify)/'scripture_study.sqlite3')) as store:
                    self.assertEqual(store.history(1)[0]['notes'],'A reflection retained by full backup.')

    def test_modified_scripture_source_is_rejected_before_restore(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);manifest=validate_archive(self.archive,work)
            path=work/'scripture_study.sqlite3'
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.execute("UPDATE scripture_verses SET text='Incorrect verse' WHERE ordinal=1")
            manifest['files']['scripture_study.sqlite3']={'sha256':file_hash(path),'records':fingerprint(path)}
            invalid=self.root/'wrong-verses.ldbackup';self.rebuild_archive(invalid,work,manifest)
            before=self.snapshot()
            with self.assertRaisesRegex(StoreError,'verified source catalog'):restore_backup(invalid,self.root,self.close_stores)
            self.assertEqual(self.snapshot(),before)

    def test_previous_six_database_archive_initializes_wishlists_and_protects_current_gifts(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);files={}
            for name in PRE_WISHLISTS_DATABASES:
                files[name]=work/name
                with closing(sqlite3.connect(self.root/name)) as source,closing(sqlite3.connect(files[name])) as target:
                    source.backup(target)
            with closing(sqlite3.connect(files['settings.sqlite3'],isolation_level=None)) as connection:
                connection.execute("INSERT INTO preferences VALUES('tab_order',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(['Dashboard','Statistics','Habits','Calendar','Macro Tracker','Scripture Study']),))
            info={name:{'sha256':file_hash(path),'records':fingerprint(path)} for name,path in files.items()}
            archive=work/'six-files.ldbackup'
            with ZipFile(archive,'w',ZIP_DEFLATED) as bundle:
                bundle.writestr('manifest.json',json.dumps({'application':'LifeDashboard','format':4,'files':info}))
                for name,path in files.items():bundle.write(path,name)
            safety=restore_backup(archive,self.root,self.close_stores)
            self.open_stores()
            self.assertEqual(self.wishlists.list_profiles(),[])
            self.assertEqual(self.prefs.tab_order(),['Dashboard','Statistics','Habits','Calendar','Macro Tracker','Scripture Study','Wishlists','To-Do','Grades','Quotes','Book Reviews','Movie Reviews','Pokemon','Animals'])
            self.assertEqual(self.scripture.history(1)[0]['notes'],'A reflection retained by full backup.')
            with TemporaryDirectory() as verify:
                validate_archive(safety,verify)
                with closing(WishlistsStore(Path(verify)/'wishlists.sqlite3')) as store:
                    self.assertEqual([p.name for p in store.list_profiles()],['Alice','Bob'])

    def test_checksummed_wishlist_with_invalid_name_is_rejected_before_restore(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);manifest=validate_archive(self.archive,work)
            path=work/'wishlists.sqlite3'
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.execute("UPDATE wishlist_profiles SET name=' Alice ' WHERE name='Alice'")
            manifest['files']['wishlists.sqlite3']={'sha256':file_hash(path),'records':fingerprint(path)}
            invalid=self.root/'invalid-wishlist.ldbackup';self.rebuild_archive(invalid,work,manifest)
            before=self.snapshot()
            with self.assertRaisesRegex(StoreError,'Wishlist profile'):restore_backup(invalid,self.root,self.close_stores)
            self.assertEqual(self.snapshot(),before)

    def test_previous_wishlist_schema_backup_is_upgraded_in_staging_without_changing_archive(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);manifest=validate_archive(self.archive,work)
            path=work/'wishlists.sqlite3';path.unlink()
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.executescript((Path(__file__).parent/'fixtures/wishlists_v1.sql').read_text())
                connection.execute("INSERT INTO wishlist_profiles(id,name,notes) VALUES('old','Original person',?)",('Book\nScarf',))
                connection.execute("UPDATE wishlist_state SET selected_profile_id='old'")
            manifest['files']['wishlists.sqlite3']={'sha256':file_hash(path),'records':fingerprint(path)}
            archive=self.root/'schema-one.ldbackup';self.rebuild_archive(archive,work,manifest)
            before=file_hash(archive)
            safety=restore_backup(archive,self.root,self.close_stores);self.open_stores()
            self.assertEqual(file_hash(archive),before);self.assertTrue(safety.is_file())
            self.assertEqual(self.wishlists.get_profile('old').notes,'Book\nScarf')
            self.assertEqual([row['title'] for row in self.wishlists.items('old')],['Book','Scarf'])
            self.assertEqual(self.hab.get_day(self.day).credited,60)
            with TemporaryDirectory() as verify:
                validate_archive(safety,verify)
                with closing(WishlistsStore(Path(verify)/'wishlists.sqlite3')) as store:
                    alice=next(p for p in store.list_profiles() if p.name=='Alice')
                    self.assertEqual(store.budget(alice.id)['spent'],1230)

    def test_previous_seven_database_backup_initializes_todos_and_preserves_current_tasks_in_safety_copy(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);files={}
            for name in PRE_TODO_DATABASES:
                files[name]=work/name
                with closing(sqlite3.connect(self.root/name)) as source,closing(sqlite3.connect(files[name])) as target:source.backup(target)
            info={name:{'sha256':file_hash(path),'records':fingerprint(path)} for name,path in files.items()}
            archive=work/'seven-files.ldbackup'
            with ZipFile(archive,'w',ZIP_DEFLATED) as bundle:
                bundle.writestr('manifest.json',json.dumps({'application':'LifeDashboard','format':5,'files':info}))
                for name,path in files.items():bundle.write(path,name)
            safety=restore_backup(archive,self.root,self.close_stores);self.open_stores()
            self.assertEqual(self.todos.list_tasks(True),[])
            self.assertEqual(self.scripture.progress()['next_ordinal'],2)
            self.assertEqual(len(self.wishlists.list_profiles()),2)
            with TemporaryDirectory() as verify:
                validate_archive(safety,verify)
                with closing(TodoStore(Path(verify)/'todos.sqlite3')) as store:self.assertEqual([t.title for t in store.list_tasks()],['Priority task'])

    def test_linked_tasks_round_trip_and_still_complete_from_calendar(self):
        task=self.todos.list_tasks()[0];self.todos.transfer(task,self.day,self.cal)
        archive=self.root/'linked.ldbackup';create_backup(self.root,archive)
        self.todos.update(self.todos.get(task.id),completed=True)
        restore_backup(archive,self.root,self.close_stores);self.open_stores()
        self.assertEqual(self.todos.get(task.id).calendar_event_id,task.id)
        event=next(event for event in self.cal.list_entries() if event.id==task.id)
        self.cal.complete(event);self.assertIsNone(self.todos.get(task.id))
        self.assertEqual(len(self.cal.list_entries()),1)

    def test_schema_one_todo_archive_preserves_active_tasks_and_source_archive(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);manifest=validate_archive(self.archive,work);path=work/'todos.sqlite3';path.unlink()
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.executescript((Path(__file__).parent/'fixtures/todos_v1.sql').read_text())
                connection.execute("INSERT INTO todos(id,title,position) VALUES('active','Old active task',0)")
                connection.execute("INSERT INTO todos(id,title,position,completed) VALUES('done','Old done task',1,1)")
            manifest['files']['todos.sqlite3']={'sha256':file_hash(path),'records':fingerprint(path)}
            archive=self.root/'old-todos.ldbackup';self.rebuild_archive(archive,work,manifest);before=file_hash(archive)
            restore_backup(archive,self.root,self.close_stores);self.open_stores()
            self.assertEqual(file_hash(archive),before)
            self.assertEqual([task.title for task in self.todos.list_tasks()],['Old active task'])
            self.assertIsNone(self.todos.get('done'));self.assertEqual(self.hab.get_day(self.day).credited,60)

    def test_broken_calendar_link_is_rejected_before_any_restore(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);manifest=validate_archive(self.archive,work);path=work/'todos.sqlite3'
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:
                connection.execute("UPDATE todos SET calendar_event_id='missing'")
            manifest['files']['todos.sqlite3']={'sha256':file_hash(path),'records':fingerprint(path)}
            archive=self.root/'broken-link.ldbackup';self.rebuild_archive(archive,work,manifest);before=self.snapshot()
            with self.assertRaisesRegex(StoreError,'Calendar link'):restore_backup(archive,self.root,self.close_stores)
            self.assertEqual(self.snapshot(),before)

    def test_previous_eight_database_archive_initializes_new_tabs_and_protects_current_data(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);files={}
            for name in PRE_GRADES_QUOTES_DATABASES:
                files[name]=work/name
                with closing(sqlite3.connect(self.root/name)) as source,closing(sqlite3.connect(files[name])) as target:source.backup(target)
            info={name:{'sha256':file_hash(path),'records':fingerprint(path)} for name,path in files.items()}
            archive=work/'eight-files.ldbackup'
            with ZipFile(archive,'w',ZIP_DEFLATED) as bundle:
                bundle.writestr('manifest.json',json.dumps({'application':'LifeDashboard','format':6,'files':info}))
                for name,path in files.items():bundle.write(path,name)
            safety=restore_backup(archive,self.root,self.close_stores);self.open_stores()
            self.assertEqual(self.grades.list_classes(),[]);self.assertEqual(self.quotes.list_quotes(),[])
            self.assertEqual(self.hab.get_day(self.day).credited,60)
            with TemporaryDirectory() as verify:
                validate_archive(safety,verify)
                with closing(GradesStore(Path(verify)/'grades.sqlite3')) as grades:self.assertEqual(grades.list_classes()[0].name,'Math')
                with closing(QuotesStore(Path(verify)/'quotes.sqlite3')) as quotes:self.assertEqual(quotes.list_quotes()[0].text,'A saved quote')

    def test_previous_ten_file_archive_initializes_reviews_and_keeps_full_safety_backup(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);files={}
            for name in PRE_REVIEW_DATABASES:
                files[name]=work/name
                with closing(sqlite3.connect(self.root/name)) as source,closing(sqlite3.connect(files[name])) as target:source.backup(target)
            info={name:{'sha256':file_hash(path),'records':fingerprint(path)} for name,path in files.items()}
            archive=work/'ten-files.ldbackup'
            with ZipFile(archive,'w',ZIP_DEFLATED) as bundle:
                bundle.writestr('manifest.json',json.dumps({'application':'LifeDashboard','format':7,'files':info}))
                for name,path in files.items():bundle.write(path,name)
            safety=restore_backup(archive,self.root,self.close_stores);self.open_stores()
            self.assertEqual(self.books.list_reviews(),[]);self.assertEqual(self.movies.list_reviews(),[])
            self.assertEqual(self.grades.list_classes()[0].name,'Math')
            with TemporaryDirectory() as verify:
                validate_archive(safety,verify)
                with closing(ReviewStore('book',Path(verify)/'book_reviews.sqlite3')) as store:self.assertEqual(store.list_reviews()[0].title,'Saved book')

    def test_groups_category_order_and_sorting_round_trip(self):
        self.prefs.save_navigation_groups([{'id':'productivity','name':'Productivity','tabs':['Calendar','To-Do'],'expanded':False}])
        person=next(p for p in self.wishlists.list_profiles() if p.name=='Alice')
        ordered=[c['id'] for c in reversed(self.wishlists.categories(person.id))]
        self.wishlists.reorder_categories(person,ordered)
        archive=self.root/'organized.ldbackup';create_backup(self.root,archive)
        self.prefs.save_navigation_groups([]);self.prefs.save_review_sort('book','title')
        self.wishlists.reorder_categories(self.wishlists.get_profile(person.id),list(reversed(ordered)))
        restore_backup(archive,self.root,self.close_stores);self.open_stores()
        self.assertEqual(self.prefs.navigation_groups()[0]['name'],'Productivity');self.assertFalse(self.prefs.navigation_groups()[0]['expanded'])
        self.assertEqual(self.prefs.review_sort('book'),'score_desc')
        self.assertEqual([c['id'] for c in self.wishlists.categories(person.id)],ordered)

    def test_invalid_review_is_rejected_before_restore(self):
        with TemporaryDirectory() as workdir:
            work=Path(workdir);manifest=validate_archive(self.archive,work);path=work/'movie_reviews.sqlite3'
            with closing(sqlite3.connect(path,isolation_level=None)) as connection:connection.execute("UPDATE reviews SET author='Movie author is invalid'")
            manifest['files']['movie_reviews.sqlite3']={'sha256':file_hash(path),'records':fingerprint(path)}
            archive=self.root/'invalid-review.ldbackup';self.rebuild_archive(archive,work,manifest);before=self.snapshot()
            with self.assertRaisesRegex(StoreError,'Invalid movie review'):restore_backup(archive,self.root,self.close_stores)
            self.assertEqual(self.snapshot(),before)


if __name__=='__main__':unittest.main()
