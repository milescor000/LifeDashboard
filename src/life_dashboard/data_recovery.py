"""Validated full backups and resumable restores of all current data owners."""
from contextlib import closing, ExitStack
from datetime import date, datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED, BadZipFile

from PySide6.QtCore import QLockFile
from .calendar_store import CalendarStore, StoreError
from .habit_store import HabitStore
from .macro_store import MacroStore
from .statistics_store import StatisticsStore
from .scripture_store import ScriptureStore
from .wishlists_store import WishlistsStore
from .todo_store import TodoStore
from .grades_store import GradesStore
from .quotes_store import QuotesStore
from .review_store import ReviewStore
from .pokemon_store import PokemonStore
from .animals_store import AnimalsStore
from .preferences import Preferences
from .storage_migration import fingerprint, sync_directory, write_manifest

LEGACY_DATABASES=('calendar.sqlite3','habits.sqlite3','settings.sqlite3')
PRE_STATISTICS_DATABASES=('calendar.sqlite3','habits.sqlite3','macro_tracker.sqlite3','settings.sqlite3')
PRE_SCRIPTURE_DATABASES=PRE_STATISTICS_DATABASES+('statistics.sqlite3',)
PRE_WISHLISTS_DATABASES=PRE_SCRIPTURE_DATABASES+('scripture_study.sqlite3',)
PRE_TODO_DATABASES=PRE_WISHLISTS_DATABASES+('wishlists.sqlite3',)
PRE_GRADES_QUOTES_DATABASES=PRE_TODO_DATABASES+('todos.sqlite3',)
PRE_REVIEW_DATABASES=PRE_GRADES_QUOTES_DATABASES+('grades.sqlite3','quotes.sqlite3')
PRE_POKEMON_DATABASES=PRE_REVIEW_DATABASES+('book_reviews.sqlite3','movie_reviews.sqlite3')
PRE_ANIMALS_DATABASES=PRE_POKEMON_DATABASES+('pokemon.sqlite3',)
DATABASES=PRE_ANIMALS_DATABASES+('animals.sqlite3',)
MAX_BYTES=512*1024*1024


def database_paths(directory):
    return {name:Path(directory)/name for name in DATABASES}


def file_hash(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
    return digest.hexdigest()


def validate_owner(name,path):
    """Validate the supported schema and data on an isolated copy, then close it."""
    fingerprint(path)
    with closing(sqlite3.connect(path)) as reader:
        version=reader.execute('PRAGMA user_version').fetchone()[0]
        tables={row[0] for row in reader.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if reader.execute("SELECT 1 FROM sqlite_master WHERE type IN ('view','trigger')").fetchone():
            raise StoreError('Backup contains unsupported views or triggers.')
    expected={'calendar.sqlite3':{'calendar_events','calendar_exclusions','calendar_overrides','calendar_legacy_entries'},
              'habits.sqlite3':{'habit_definitions','habit_daily_logs','habit_logs','legacy_habit_metadata'}|({'habit_targets'} if version>=2 else set()),
              'macro_tracker.sqlite3':{'macro_foods','macro_entries','macro_goals','macro_habit_links'},
              'statistics.sqlite3':{'statistics_state','habit_statistics'},
              'scripture_study.sqlite3':{'scripture_verses','scripture_progress','scripture_entries'},
              'wishlists.sqlite3':{'wishlist_profiles','wishlist_state'}|({'wishlist_categories','wishlist_items','wishlist_budgets'} if version>=2 else set()),
              'todos.sqlite3':{'todos'} | ({'todo_subtasks'} if version >= 3 else set()),
              'grades.sqlite3':{'grade_semesters','grade_classes','grade_weeks'},
              'quotes.sqlite3':{'quotes','quote_day'},
              'book_reviews.sqlite3':{'reviews'},'movie_reviews.sqlite3':{'reviews'},
              'pokemon.sqlite3':{'pokemon_themes','pokemon_nicknames'},
              'animals.sqlite3':{'animal_groups','animal_types','animals'},
              'settings.sqlite3':{'preferences'}}
    if tables!=expected[name]:raise StoreError(f'Unrecognized tables in {name}.')
    if name=='calendar.sqlite3':
        if version!=7:raise StoreError('Unsupported Calendar backup version.')
        store=CalendarStore(path,_staged=True)
        try:store.list_entries()
        finally:store.close()
    elif name=='habits.sqlite3':
        if version not in (1,2,3):raise StoreError('Unsupported Habits backup version.')
        store=HabitStore(path,_staged=True)
        try:
            definitions=store.list_habits()
            if 'study' not in {h.id for h in definitions}:raise StoreError('Backup is missing Study Time.')
            for h in definitions:
                if h.id=='study':
                    if (h.kind,h.goal,h.unit)!=('study',480,'minutes'):raise StoreError('Invalid linked study configuration.')
                else:store._validate_habit(h.name,h.kind,h.goal,h.goal_mode,h.goal_max)
                if h.term not in ('long','short'):raise StoreError('Invalid habit group.')
            for row in store.connection.execute('SELECT * FROM habit_logs'):
                date.fromisoformat(row['log_date'])
                if not math.isfinite(row['value']) or row['value']<0:raise StoreError('Invalid habit amount.')
            for row in store.connection.execute('SELECT * FROM habit_daily_logs'):
                date.fromisoformat(row['log_date'])
                if any(type(row[key]) is not int or row[key]<0 for key in ('focused_minutes','break_minutes')):
                    raise StoreError('Invalid raw study minutes.')
            for row in store.connection.execute('SELECT * FROM habit_targets'):
                date.fromisoformat(row['effective_date'])
                if not math.isfinite(row['goal']) or row['goal']<=0:raise StoreError('Invalid habit target.')
                if row['kind']=='check' and row['goal']!=1:raise StoreError('Invalid check-in target.')
                if row['habit_id']!='study' and row['kind'] not in ('check','quantity'):raise StoreError('Invalid habit target type.')
                if row['habit_id']=='study' and (row['kind'],row['goal'],row['unit'])!=('study',480,'minutes'):
                    raise StoreError('Invalid linked study target.')
            # The target timeline must be present for every definition.
            if any(not store.connection.execute('SELECT 1 FROM habit_targets WHERE habit_id=?',(h.id,)).fetchone() for h in definitions):
                raise StoreError('Backup has incomplete habit target history.')
        finally:store.close()
    elif name=='macro_tracker.sqlite3':
        if version!=1:raise StoreError('Unsupported Macro Tracker backup version.')
        store=MacroStore(path)
        try:
            for food in store.list_foods():
                if not food.name or any(not math.isfinite(value) or value<0 for value in (food.calories,food.protein,food.added_sugar)):
                    raise StoreError('Invalid saved food.')
            for row in store.connection.execute('SELECT * FROM macro_entries'):
                date.fromisoformat(row['log_date'])
                if row['servings']<=0 or any(not math.isfinite(row[key]) or row[key]<0 for key in ('calories','protein','added_sugar')):raise StoreError('Invalid food log entry.')
            for row in store.goal_history():
                date.fromisoformat(row['effective_date'])
                if row['calories_max']<row['calories_min']:raise StoreError('Invalid macro goal range.')
        finally:store.close()
    elif name=='statistics.sqlite3':
        if version!=1:raise StoreError('Unsupported Statistics backup version.')
        store=StatisticsStore(path)
        try:store.validate()
        finally:store.close()
    elif name=='scripture_study.sqlite3':
        if version!=1:raise StoreError('Unsupported Scripture Study backup version.')
        store=ScriptureStore(path)
        try:store.validate()
        finally:store.close()
    elif name=='wishlists.sqlite3':
        if version not in (1,2):raise StoreError('Unsupported Wishlists backup version.')
        store=WishlistsStore(path)
        try:store.validate()
        finally:store.close()
    elif name=='settings.sqlite3':
        store=Preferences(path)
        try:
            store.tab_order();store.hidden_tabs();store.dashboard_layout();store.navigation_groups();store.review_sort('book');store.review_sort('movie')
            for row in store.connection.execute('SELECT value FROM preferences'):json.loads(row[0])
        finally:store.close()
    elif name=='todos.sqlite3':
        if version not in (1,2,3):raise StoreError('Unsupported To-Do backup version.')
        store=TodoStore(path)
        try:store.validate()
        finally:store.close()
    elif name in ('grades.sqlite3','quotes.sqlite3'):
        if version not in ((1,2) if name=='grades.sqlite3' else (1,)):raise StoreError(f'Unsupported {name} backup version.')
        store=GradesStore(path) if name=='grades.sqlite3' else QuotesStore(path)
        try:store.validate()
        finally:store.close()
    elif name in ('book_reviews.sqlite3','movie_reviews.sqlite3'):
        if version!=1:raise StoreError('Unsupported Reviews backup version.')
        store=ReviewStore('book' if name=='book_reviews.sqlite3' else 'movie',path)
        try:store.validate()
        finally:store.close()
    elif name=='pokemon.sqlite3':
        if version!=1:raise StoreError('Unsupported Pokemon backup version.')
        store=PokemonStore(path)
        try:store.validate()
        finally:store.close()
    elif name=='animals.sqlite3':
        if version!=1:raise StoreError('Unsupported Animals backup version.')
        store=AnimalsStore(path)
        try:store.validate()
        finally:store.close()
    else:raise StoreError('Unknown backup owner.')
    fingerprint(path)


def validate_archive(archive,directory):
    """Extract only whitelisted files; verify bytes, records, and all preferences."""
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    if any(directory.iterdir()):raise StoreError('Backup validation requires an empty working directory.')
    try:
        with ZipFile(archive,'r') as bundle:
            entries=bundle.infolist()
            names={e.filename for e in entries}
            if len(entries)!=len(names):
                raise StoreError('Backup contains duplicate files.')
            if sum(e.file_size for e in entries)>MAX_BYTES or any(e.flag_bits&1 for e in entries):
                raise StoreError('Backup is too large or encrypted.')
            if bundle.getinfo('manifest.json').file_size>65536:raise StoreError('Invalid backup manifest.')
            manifest=json.loads(bundle.read('manifest.json'))
            fmt=manifest.get('format') if isinstance(manifest,dict) else None
            archive_databases=DATABASES if fmt==10 else PRE_ANIMALS_DATABASES if fmt==9 else PRE_POKEMON_DATABASES if fmt==8 else PRE_REVIEW_DATABASES if fmt==7 else PRE_GRADES_QUOTES_DATABASES if fmt==6 else PRE_TODO_DATABASES if fmt==5 else PRE_WISHLISTS_DATABASES if fmt==4 else PRE_SCRIPTURE_DATABASES if fmt==3 else PRE_STATISTICS_DATABASES if fmt==2 else LEGACY_DATABASES if fmt==1 else ()
            if (not isinstance(manifest,dict) or manifest.get('application')!='LifeDashboard'
                    or names!=set(archive_databases)|{'manifest.json'}
                    or not isinstance(manifest.get('files'),dict) or set(manifest['files'])!=set(archive_databases)):
                raise StoreError('Unrecognized full-backup format.')
            for name in archive_databases:
                path=directory/name
                with bundle.open(name) as source,path.open('wb') as target:
                    total=0
                    while block:=source.read(1024*1024):
                        total+=len(block)
                        if total>MAX_BYTES:raise StoreError('Backup exceeds the size limit.')
                        target.write(block)
                info=manifest['files'][name]
                if file_hash(path)!=info['sha256'] or fingerprint(path)!=info['records']:
                    raise StoreError(f'Backup verification failed for {name}.')
                validate_owner(name,path)
            if fmt==1:
                # Upgrade a legacy three-file backup with a new, correctly seeded
                # Macro Tracker database in the isolated validation directory.
                macro=MacroStore(directory/'macro_tracker.sqlite3')
                macro.close()
            if fmt in (1,2):
                # Summaries are derived; older archives retain all source data.
                statistics=StatisticsStore(directory/'statistics.sqlite3')
                statistics.close()
            if fmt in (1,2,3):
                scripture=ScriptureStore(directory/'scripture_study.sqlite3')
                scripture.close()
            if fmt in (1,2,3,4):
                wishlists=WishlistsStore(directory/'wishlists.sqlite3')
                wishlists.close()
            if fmt in (1,2,3,4,5):
                todos=TodoStore(directory/'todos.sqlite3');todos.close()
            if fmt in (1,2,3,4,5,6):
                grades=GradesStore(directory/'grades.sqlite3');grades.close()
                quotes=QuotesStore(directory/'quotes.sqlite3');quotes.close()
            if fmt in (1,2,3,4,5,6,7):
                for kind in ('book','movie'):
                    reviews=ReviewStore(kind,directory/f'{kind}_reviews.sqlite3');reviews.close()
            if fmt in (1,2,3,4,5,6,7,8):
                pokemon=PokemonStore(directory/'pokemon.sqlite3');pokemon.close()
            if fmt in (1,2,3,4,5,6,7,8,9):
                animals=AnimalsStore(directory/'animals.sqlite3');animals.close()
            with closing(sqlite3.connect(directory/'todos.sqlite3')) as links:
                links.execute('ATTACH DATABASE ? AS calendar_db',(str(directory/'calendar.sqlite3'),))
                if links.execute('''SELECT 1 FROM todos t LEFT JOIN calendar_db.calendar_events c ON c.id=t.calendar_event_id
                    WHERE t.calendar_event_id IS NOT NULL AND (c.id IS NULL OR c.category!='To-do' OR c.start_date!=c.end_date)''').fetchone():
                    raise StoreError('Invalid To-Do / Calendar link in backup.')
            return manifest
    except (BadZipFile,sqlite3.Error,ValueError,KeyError,TypeError,RuntimeError) as exc:
        raise StoreError(f'Invalid LifeDashboard backup: {exc}') from exc


def operation_lock(directory):
    lock=QLockFile(str(Path(directory)/'.data-recovery.lock'))
    if not lock.tryLock(10000):raise StoreError('Another backup or restore is running. Try again after it finishes.')
    return lock


def create_backup(directory,destination,*,_locked=False):
    directory=Path(directory);destination=Path(destination)
    paths=database_paths(directory)
    if destination.resolve() in {p.resolve() for p in paths.values()}:raise ValueError('Choose a backup file, not a database file.')
    if any(not p.is_file() for p in paths.values()):raise StoreError('A data file is missing; no partial backup was made.')
    lock=None if _locked else operation_lock(directory)
    temporary=destination.with_name(f'.{destination.name}.{uuid4().hex}.tmp')
    try:
        destination.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(prefix='lifedashboard-backup-') as work,ExitStack() as guards:
            work=Path(work)
            # Freeze all writers at one coherent point. Backup through separate
            # readers; backing up a connection's own write transaction can hang.
            for path in paths.values():
                guard=guards.enter_context(closing(sqlite3.connect(path,isolation_level=None,timeout=10)))
                guard.execute('BEGIN IMMEDIATE')
            files={}
            for name,path in paths.items():
                snapshot=work/name
                with closing(sqlite3.connect(path)) as reader,closing(sqlite3.connect(snapshot)) as target:
                    reader.backup(target)
                files[name]={'sha256':file_hash(snapshot),'records':fingerprint(snapshot)}
            manifest={'application':'LifeDashboard','format':10,'created_at':datetime.now(timezone.utc).isoformat(),'files':files}
            with ZipFile(temporary,'w',ZIP_DEFLATED) as bundle:
                bundle.writestr('manifest.json',json.dumps(manifest,indent=2))
                for name in DATABASES:bundle.write(work/name,name)
            with TemporaryDirectory(prefix='lifedashboard-verify-') as verify:
                validate_archive(temporary,verify)
            with temporary.open('rb') as stream:os.fsync(stream.fileno())
            os.replace(temporary,destination);sync_directory(destination.parent)
        return destination
    finally:
        temporary.unlink(missing_ok=True)
        if lock is not None:lock.unlock()


def _finish_restore(directory,manifest_path,manifest):
    file_names=set(manifest.get('files',{})) if isinstance(manifest,dict) and isinstance(manifest.get('files'),dict) else set()
    if (not isinstance(manifest,dict) or manifest.get('format')!=1 or manifest.get('phase')!='prepared'
            or file_names not in (set(DATABASES),set(PRE_ANIMALS_DATABASES),set(PRE_POKEMON_DATABASES),set(PRE_REVIEW_DATABASES),set(PRE_GRADES_QUOTES_DATABASES),set(PRE_TODO_DATABASES),set(PRE_WISHLISTS_DATABASES),set(PRE_SCRIPTURE_DATABASES),set(PRE_STATISTICS_DATABASES),set(LEGACY_DATABASES))):
        raise StoreError('Unrecognized restore state; data was not reset.')
    safety=directory/manifest['safety_backup']
    if safety.name!=manifest['safety_backup'] or not safety.is_file() or file_hash(safety)!=manifest['safety_hash']:
        raise StoreError('The pre-restore backup is missing or changed. Restore stopped.')
    # Verify every candidate before installing any new half. On resumption,
    # already installed candidates are recognized, never overwritten again.
    for name,entry in manifest['files'].items():
        if Path(entry['staged']).name!=entry['staged']:raise StoreError('Invalid restore path.')
        staged=directory/entry['staged'];target=directory/name
        if target.exists() and fingerprint(target)==entry['verified']:continue
        if not target.exists() or fingerprint(target)!=entry['previous']:
            raise StoreError('Current data changed during restore. It was not overwritten; the safety backup is retained.')
        if not staged.exists() or fingerprint(staged)!=entry['verified']:
            raise StoreError('Verified restore staging is missing or changed. The safety backup is retained.')
    # Refuse live WAL users and flush/remove sidecars before replacing main files.
    for name,entry in manifest['files'].items():
        target=directory/name
        if fingerprint(target)==entry['verified']:continue
        try:
            with closing(sqlite3.connect(target,isolation_level=None,timeout=1)) as connection:
                if connection.execute('PRAGMA journal_mode=DELETE').fetchone()[0]!='delete':
                    raise StoreError('Close other LifeDashboard instances before restoring.')
                connection.execute('BEGIN EXCLUSIVE');connection.execute('ROLLBACK')
        except sqlite3.OperationalError as exc:
            raise StoreError('Close other LifeDashboard instances and reopen to finish restoring. The safety backup is retained.') from exc
    for name,entry in manifest['files'].items():
        target=directory/name
        if fingerprint(target)==entry['verified']:continue
        if fingerprint(target)!=entry['previous']:
            raise StoreError('Current data changed during restore. It was not overwritten.')
        os.replace(directory/entry['staged'],target);sync_directory(directory)
        if fingerprint(target)!=entry['verified']:raise StoreError('Installed restore verification failed; the safety backup is retained.')
    manifest['phase']='complete';write_manifest(manifest_path,manifest)


def resume_restore(directory):
    directory=Path(directory);manifest_path=directory/'storage-restore.json'
    if not manifest_path.exists():return
    lock=operation_lock(directory)
    try:
        manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
        if not isinstance(manifest,dict) or manifest.get('format')!=1:raise StoreError('Unrecognized restore state.')
        if manifest.get('phase')=='complete':
            files=manifest.get('files',{})
            if not isinstance(files,dict) or set(files) not in (set(DATABASES),set(PRE_ANIMALS_DATABASES),set(PRE_POKEMON_DATABASES),set(PRE_REVIEW_DATABASES),set(PRE_GRADES_QUOTES_DATABASES),set(PRE_TODO_DATABASES),set(PRE_WISHLISTS_DATABASES),set(PRE_SCRIPTURE_DATABASES),set(PRE_STATISTICS_DATABASES),set(LEGACY_DATABASES)):
                raise StoreError('Unrecognized completed restore state.')
            if any(not (directory/name).exists() for name in files):
                raise StoreError('A restored database is missing. No empty replacement was created.')
        else:_finish_restore(directory,manifest_path,manifest)
    finally:lock.unlock()


def restore_backup(archive,directory,close_current):
    """Validate first, protect current records, then close handles and install."""
    directory=Path(directory);lock=operation_lock(directory)
    persistent=[];prepared=False
    try:
        with TemporaryDirectory(prefix='lifedashboard-restore-') as work:
            validate_archive(archive,work)
            paths=database_paths(directory)
            if any(not p.is_file() for p in paths.values()):raise StoreError('Current data is incomplete. Restore was not started.')
            safety=directory/f'LifeDashboard-before-restore-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:8]}.ldbackup'
            create_backup(directory,safety,_locked=True)
            with ZipFile(safety) as bundle:
                protected=json.loads(bundle.read('manifest.json'))['files']
            files={};token=uuid4().hex
            for name,path in paths.items():
                staged=directory/f'.restore-{token}-{name}'
                with closing(sqlite3.connect(Path(work)/name)) as source,closing(sqlite3.connect(staged)) as destination:
                    source.backup(destination)
                persistent.append(staged)
                files[name]={'staged':staged.name,'verified':fingerprint(staged),'previous':protected[name]['records']}
            manifest={'format':1,'phase':'prepared','safety_backup':safety.name,'safety_hash':file_hash(safety),'files':files}
            write_manifest(directory/'storage-restore.json',manifest);prepared=True
            close_current()
            _finish_restore(directory,directory/'storage-restore.json',manifest)
            return safety
    finally:
        if not prepared:
            for path in persistent:path.unlink(missing_ok=True)
        lock.unlock()
