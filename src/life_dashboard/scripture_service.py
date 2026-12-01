"""Ten-minute session lifecycle and atomic Scripture / Habits saves."""
from dataclasses import dataclass
from datetime import datetime
import time
from uuid import uuid4

from PySide6.QtCore import QLockFile

from .calendar_store import ConflictError, StoreError
from .habit_store import HabitStore
from .scripture_catalog import catalog
from .sqlite_store import data_write_lock

SESSION_SECONDS=600
MAX_HEARTBEAT_GAP=5


class SessionInterrupted(ValueError):
    pass


@dataclass
class ScriptureSession:
    id: str
    ordinal: int
    cycle: int
    revision: int
    started_at: datetime
    habit_id: str
    started_tick: float
    last_tick: float
    last_wall: float
    ready: bool=False


class ScriptureService:
    def __init__(self,store,habits,*,clock=time.monotonic,wall=time.time,now=None):
        self.store=store;self.habits=habits;self.clock=clock;self.wall=wall
        self.now=now or (lambda:datetime.now().astimezone())
        self.active=None;self.lock=None
        attached={row[1] for row in store.connection.execute('PRAGMA database_list')}
        if 'habits_db' not in attached:
            store.connection.execute('ATTACH DATABASE ? AS habits_db',(str(habits.path),))

    def start(self):
        if self.active is not None:raise ValueError('A Scripture study session is already open.')
        lock=QLockFile(str(self.store.path.parent/'.scripture-session.lock'))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):raise StoreError('A Scripture study session is open in another app instance. Finish or close that session first.')
        try:
            habits=self.habits.list_habits()
            habit=next((h for h in habits if h.id=='scripture'),None)
            if habit is None:habit=next((h for h in habits if h.name.casefold()=='scripture study'),None)
            if habit is None:raise ValueError('Add a Done / not done habit named Scripture Study in Habits, then start again.')
            started=self.now();day=started.date()
            if day<habit.created_on or self.habits.target_for_day(habit,day)['kind']!='check':
                raise ValueError('Scripture Study must use Done / not done for today. Update its type in Habits first.')
            progress=self.store.progress();tick=self.clock()
            session=ScriptureSession(uuid4().hex,progress['next_ordinal'],progress['cycle'],progress['revision'],
                                     started,habit.id,tick,tick,self.wall())
            self.active=session;self.lock=lock
            return session
        except Exception:
            lock.unlock();raise

    def poll(self,session):
        if session is not self.active:raise SessionInterrupted('This session is no longer active. Start the same verse again.')
        if session.ready:return 0
        tick=self.clock();wall=self.wall()
        gap=tick-session.last_tick;wall_gap=wall-session.last_wall
        if gap<0 or gap>MAX_HEARTBEAT_GAP or wall_gap<0 or wall_gap>MAX_HEARTBEAT_GAP:
            self.cancel(session)
            raise SessionInterrupted('The session was interrupted. Restart the same verse with a blank text box and a new ten-minute timer.')
        session.last_tick=tick;session.last_wall=wall
        remaining=max(0,SESSION_SECONDS-(tick-session.started_tick))
        if remaining==0:session.ready=True
        return remaining

    def complete(self,session,notes):
        existing=self.store.connection.execute('SELECT * FROM scripture_entries WHERE id=?',(session.id,)).fetchone()
        if existing is not None:return dict(existing)
        if session is not self.active or not session.ready or self.clock()-session.started_tick<SESSION_SECONDS:
            raise ValueError('Complete the full ten-minute study timer before saving a session.')
        finished=self.now()
        if finished<session.started_at:raise ValueError('The computer clock changed; restore it before retrying the save.')
        with data_write_lock(self.store.path):
            connection=self.store.connection
            connection.execute('BEGIN IMMEDIATE')
            try:
                progress=self.store.progress()
                if (progress['next_ordinal'],progress['cycle'],progress['revision'])!=(session.ordinal,session.cycle,session.revision):
                    raise ConflictError('Reading progress changed in another app. The session has not been saved or advanced.')
                HabitStore.complete_scripture_session(connection,session.habit_id,session.started_at.date())
                connection.execute('''INSERT INTO scripture_entries
                    (id,verse_ordinal,cycle,started_at,completed_at,credit_date,duration_seconds,notes,habit_id)
                    VALUES(?,?,?,?,?,?,600,?,?)''',(session.id,session.ordinal,session.cycle,session.started_at.isoformat(),
                    finished.isoformat(),session.started_at.date().isoformat(),notes,session.habit_id))
                last=session.ordinal==len(catalog())
                connection.execute('UPDATE scripture_progress SET next_ordinal=?,cycle=?,revision=revision+1 WHERE id=1',
                    (1 if last else session.ordinal+1,session.cycle+int(last)))
                connection.execute('COMMIT')
            except Exception:
                if connection.in_transaction:connection.execute('ROLLBACK')
                raise
        result=dict(connection.execute('SELECT * FROM scripture_entries WHERE id=?',(session.id,)).fetchone())
        self.cancel(session)
        return result

    def cancel(self,session=None):
        if session is not None and session is not self.active:return
        self.active=None
        if self.lock is not None:
            self.lock.unlock();self.lock=None
