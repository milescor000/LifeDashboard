"""Verified, resumable split of the old combined file into tab-owned databases.

Never upgrade the source's records in place: copy a consistent backup, upgrade it,
verify every migrated row, then atomically install each staged file. A durable
manifest lets the next launch finish an interrupted pair of file replacements.
"""
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from PySide6.QtCore import QLockFile

from .calendar_store import CalendarStore, StoreError
from .habit_store import HabitStore
from .habit_schema import seed_target_history
from .sqlite_store import backup_database

CALENDAR_TABLES = ('calendar_events','calendar_exclusions','calendar_overrides','calendar_legacy_entries')


def fingerprint(path):
    with closing(sqlite3.connect(f'{Path(path).resolve().as_uri()}?mode=ro',uri=True)) as c:
        if c.execute('PRAGMA quick_check').fetchone()[0] != 'ok' or c.execute('PRAGMA foreign_key_check').fetchall():
            raise StoreError(f'Integrity verification failed: {path}')
        tables = sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
        data = [(table, c.execute(f'PRAGMA table_info({table})').fetchall(), sorted(c.execute(f'SELECT * FROM {table}').fetchall(),key=repr)) for table in tables]
        payload = (c.execute('PRAGMA user_version').fetchone()[0],data)
    return hashlib.sha256(repr(payload).encode('utf-8')).hexdigest()


def sync_directory(directory):
    if os.name!='nt':
        descriptor = os.open(directory,os.O_RDONLY | getattr(os,'O_DIRECTORY',0))
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def write_manifest(path, value):
    temporary = path.with_suffix('.json.tmp')
    with temporary.open('w',encoding='utf-8') as stream:
        json.dump(value,stream,indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary,path)
    sync_directory(path.parent)


def copy_rows(source, destination, table, columns=None):
    columns = columns or [r[1] for r in source.execute(f'PRAGMA table_info({table})')]
    names = ','.join(columns)
    rows = source.execute(f'SELECT {names} FROM {table}').fetchall()
    destination.executemany(f"INSERT INTO {table}({names}) VALUES({','.join('?' for _ in columns)})",rows)
    actual = destination.execute(f'SELECT {names} FROM {table}').fetchall()
    if sorted(map(tuple,actual),key=repr) != sorted(map(tuple,rows),key=repr):
        raise StoreError(f'Migrated row verification failed for {table}; original retained.')


def verify_habit_copy(source, destination):
    copy_rows(source,destination,'habit_daily_logs')
    # Restore all definitions. Retain original names/flags in recovery metadata.
    names = set()
    columns = [r[1] for r in source.execute('PRAGMA table_info(habit_definitions)') if r[1]!='archived']
    rows = source.execute("SELECT * FROM habit_definitions ORDER BY CASE id WHEN 'study' THEN 0 WHEN 'scripture' THEN 1 ELSE 2 END,archived,created_at,id").fetchall()
    recovered = 0
    for position,row in enumerate(rows):
        values = dict(row)
        name = values['name']
        suffix = 1
        while name.casefold() in names:
            name = f"{values['name']} (recovered {suffix})"
            suffix += 1
        names.add(name.casefold())
        values['name'] = name
        fields = columns+['term','position']
        destination.execute(f"INSERT INTO habit_definitions({','.join(fields)}) VALUES({','.join('?' for _ in fields)})",
                            [values[k] for k in columns]+['long',position])
        destination.execute('INSERT INTO legacy_habit_metadata VALUES(?,?,?)',(row['id'],row['name'],row['archived']))
        actual = destination.execute('SELECT * FROM habit_definitions WHERE id=?',(row['id'],)).fetchone()
        if any(actual[k] != values[k] for k in columns):
            raise StoreError('Habit definition verification failed; original retained.')
        recovered += bool(row['archived'])
    copy_rows(source,destination,'habit_logs')
    seed_target_history(destination)
    return recovered


def finish_split(directory, manifest_path, manifest):
    if manifest.get('format') != 1 or manifest.get('phase') != 'prepared':
        raise StoreError('Unrecognized pending storage migration. Files were not reset.')
    backup = directory/manifest['backup']
    if backup.name != manifest['backup'] or not backup.exists() or fingerprint(backup)!=manifest['source_fingerprint']:
        raise StoreError('The verified original backup is missing or changed. Installation stopped.')
    source = directory/manifest['source']
    if source.exists() and fingerprint(source)==manifest['source_fingerprint']:
        # A leftover WAL must never be replayed onto a replacement main file.
        # Switching out of WAL also refuses an older instance holding it open.
        try:
            with closing(sqlite3.connect(source,isolation_level=None,timeout=1)) as quiesce:
                mode = quiesce.execute('PRAGMA journal_mode=DELETE').fetchone()[0]
                if mode!='delete':
                    raise StoreError('Close older app instances before completing storage migration.')
        except sqlite3.OperationalError as exc:
            raise StoreError('Close older app instances before completing storage migration. Original backup and verified staging files are retained.') from exc
    for entry in manifest['files']:
        for key in ('staged','target'):
            if Path(entry[key]).name != entry[key]:
                raise StoreError('Invalid storage migration path.')
        staged, target = directory/entry['staged'], directory/entry['target']
        if target.exists() and fingerprint(target) == entry['verified']:
            continue  # A previous launch installed this half before interruption.
        if not staged.exists() or fingerprint(staged) != entry['verified']:
            raise StoreError('A verified staged database is missing or changed. The original backup is retained; no file was reset.')
        if target.exists() and (target.name != manifest['source'] or fingerprint(target) != manifest['source_fingerprint']):
            raise StoreError('An existing destination changed during migration. It will not be overwritten.')
        os.replace(staged,target)
        sync_directory(directory)
        if fingerprint(target) != entry['verified']:
            raise StoreError('Installed database verification failed. The original backup is retained.')
    manifest['phase'] = 'complete'
    write_manifest(manifest_path,manifest)


def prepare_databases(calendar_path):
    calendar_path = Path(calendar_path)
    directory = calendar_path.parent
    if not directory.exists():
        return
    lock = QLockFile(str(directory/'.storage-migration.lock'))
    if not lock.tryLock(10000):
        raise StoreError('Another app is preparing local storage. Close older instances and retry.')
    try:
        from .data_recovery import resume_restore
        resume_restore(directory)
        manifest_path = directory/'storage-split.json'
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            if not isinstance(manifest,dict) or manifest.get('format')!=1 or manifest.get('phase') not in ('prepared','complete'):
                raise StoreError('Unrecognized storage migration manifest; existing files were not reset.')
            if manifest.get('source') != calendar_path.name:
                raise StoreError('A migration for another source is recorded here; no files were overwritten.')
            if manifest.get('phase') != 'complete':
                finish_split(directory,manifest_path,manifest)
                return
            if not all((directory/entry['target']).exists() for entry in manifest['files']):
                raise StoreError('A previously migrated database is missing. The original backup is retained; no empty replacement was created.')
        if not calendar_path.exists():
            return
        with closing(sqlite3.connect(calendar_path)) as inspect:
            version = inspect.execute('PRAGMA user_version').fetchone()[0]
            tables = {r[0] for r in inspect.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version >= 7 or 'habit_daily_logs' not in tables:
            return  # CalendarStore validates unsupported/incomplete schemas itself.
        if not 4 <= version <= 6:
            raise StoreError('Unsupported combined database; original retained.')
        habits_path = directory/'habits.sqlite3'
        if habits_path.exists():
            raise StoreError('Both a combined database and habits.sqlite3 exist without a pending verified migration. Neither was overwritten.')
        token = uuid4().hex
        staged_calendar = directory/f'.split-calendar-{token}.sqlite3'
        staged_habits = directory/f'.split-habits-{token}.sqlite3'
        upgraded_copy = directory/f'.split-source-{token}.sqlite3'
        # Block writes while taking and verifying the original snapshot. Other new
        # app instances also respect the directory lock. Close old builds first.
        guard = sqlite3.connect(calendar_path,isolation_level=None,timeout=10)
        try:
            guard.execute('BEGIN IMMEDIATE')
            with closing(sqlite3.connect(calendar_path)) as reader:
                backup = backup_database(reader,calendar_path,'before-split')
            original_digest = fingerprint(calendar_path)
            if fingerprint(backup) != original_digest:
                raise StoreError('Original backup verification failed; migration stopped.')
            with closing(sqlite3.connect(backup)) as source, closing(sqlite3.connect(upgraded_copy)) as target:
                source.backup(target)
            old = calendar = habits = None
            try:
                old = CalendarStore(upgraded_copy,_legacy=True)
                calendar = CalendarStore(staged_calendar,_staged=True)
                habits = HabitStore(staged_habits,_staged=True)
                expected = set(CALENDAR_TABLES)|{'habit_definitions','habit_daily_logs','habit_logs'}
                actual = {r[0] for r in old.connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
                if actual != expected:
                    raise StoreError('Unrecognized tables in the combined source. Original retained; no data was discarded.')
                with calendar.transaction():
                    for table in CALENDAR_TABLES:
                        copy_rows(old.connection,calendar.connection,table)
                with habits.transaction():
                    habits.connection.execute('DELETE FROM habit_definitions')
                    recovered = verify_habit_copy(old.connection,habits.connection)
            finally:
                for opened in (old,calendar,habits):
                    if opened is not None:
                        opened.close()
            manifest = {'format':1,'phase':'prepared','source':calendar_path.name,
                        'source_fingerprint':original_digest,'backup':backup.name,
                        'recovered_habits':recovered,'created_at':datetime.now().isoformat(),
                        'files':[{'staged':staged_habits.name,'target':habits_path.name,'verified':fingerprint(staged_habits)},
                                 {'staged':staged_calendar.name,'target':calendar_path.name,'verified':fingerprint(staged_calendar)}]}
            write_manifest(manifest_path,manifest)
        finally:
            guard.close()
        finish_split(directory,manifest_path,manifest)
        upgraded_copy.unlink(missing_ok=True)
    finally:
        lock.unlock()
