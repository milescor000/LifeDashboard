"""Tab-owned persistence, guarded accounting, and fresh-process restarts."""
from datetime import date,timedelta
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from life_dashboard.calendar_store import CalendarEntry,CalendarStore,StoreError
from life_dashboard.habit_store import HabitStore


class HabitStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.path=Path(self.temp.name)/'habits.sqlite3'
        self.today=date.today()
        self.opened=[]

    def tearDown(self):
        for store in self.opened:store.close()
        self.temp.cleanup()

    def store(self):
        store=HabitStore(self.path);self.opened.append(store);return store

    def test_logged_time_credit_daily_reset_and_history(self):
        store=self.store();yesterday=self.today-timedelta(days=1)
        store.log_break(yesterday)
        self.assertEqual(store.get_day(yesterday).balance,-10)
        for _ in range(8):store.log_focus(self.today)
        log=store.get_day(self.today)
        self.assertEqual((log.focused,log.breaks,log.credited,log.break_credit,log.balance),(400,0,400,80,80))
        for _ in range(8):store.log_break(self.today)
        store.set_scripture_done(self.today,True)
        log=store.get_day(self.today)
        self.assertEqual((log.focused,log.breaks,log.credited,log.balance,log.scripture),(400,80,480,0,True))
        self.assertEqual(store.get_day(self.today+timedelta(days=1)).balance,0)
        self.assertEqual([log.day for log in store.list_days()],[self.today,yesterday])
        store.set_scripture_done(self.today,False)
        self.assertEqual(store.get_day(self.today).credited,480)

    def test_two_instances_increment_without_losing_fields_or_rounding(self):
        first,second=self.store(),self.store()
        first.set_scripture_done(self.today,True)
        for _ in range(101):
            first.log_focus(self.today);second.log_break(self.today)
        log=first.get_day(self.today)
        self.assertEqual((log.focused,log.breaks,log.credited,log.balance,log.scripture),(5050,1010,6060,0,True))
        self.assertIsInstance(log.focused,int)

    def test_calendar_and_habits_have_independent_owners(self):
        habits=self.store();habits.log_focus(self.today)
        calendar=CalendarStore(self.path.with_name('calendar.sqlite3'))
        try:
            entry=CalendarEntry('Separate entry',self.today,self.today)
            calendar.save(entry);entry.title='Edited';calendar.save(entry);calendar.delete(entry)
            self.assertEqual(habits.get_day(self.today).focused,50)
            self.assertFalse(any(r[0].startswith('calendar_') for r in habits.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")))
            self.assertFalse(any(r[0].startswith('habit_') for r in calendar.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")))
        finally:calendar.close()

    def test_unknown_newer_or_incomplete_habit_schema_is_not_reset(self):
        with sqlite3.connect(self.path) as c:
            c.execute('CREATE TABLE private_data(value TEXT)');c.execute("INSERT INTO private_data VALUES('kept')")
        for version in (0,1,2):
            with sqlite3.connect(self.path) as c:c.execute(f'PRAGMA user_version={version}')
            with self.assertRaises(StoreError):HabitStore(self.path)
            with sqlite3.connect(self.path) as c:self.assertEqual(c.execute('SELECT value FROM private_data').fetchone()[0],'kept')

    def test_new_process_can_reopen_both_owners(self):
        writer='''
from datetime import date
from pathlib import Path
from life_dashboard.habit_store import HabitStore
from life_dashboard.calendar_store import CalendarStore,CalendarEntry
import sys
p=Path(sys.argv[1]);s=HabitStore(p);c=CalendarStore(p.with_name('calendar.sqlite3'));d=date.today()
c.save(CalendarEntry('Restart entry',d,d,'Homework'))
s.log_focus(d);s.log_break(d);s.set_scripture_done(d,True)
h=s.add_habit('Sleep','quantity',8,'hours','short');s.set_habit_value(h,d,8.1256789)
s.close();c.close()
'''
        reader='''
from datetime import date
from pathlib import Path
from life_dashboard.habit_store import HabitStore
from life_dashboard.calendar_store import CalendarStore
import sys
p=Path(sys.argv[1]);s=HabitStore(p);c=CalendarStore(p.with_name('calendar.sqlite3'));d=date.today();log=s.get_day(d)
assert (log.focused,log.breaks,log.credited,log.balance,log.scripture)==(50,10,60,0,True)
assert c.list_entries()[0].title=='Restart entry'
h=next(h for h in s.list_habits() if h.name=='Sleep');assert h.term=='short';assert s.habit_value(h,d)==8.1256789
s.close();c.close()
'''
        for script in (writer,reader):
            result=subprocess.run([sys.executable,'-c',script,str(self.path)],text=True,capture_output=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)


if __name__=='__main__':unittest.main()
