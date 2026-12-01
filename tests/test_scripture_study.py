"""Verse source, complete/interrupted sessions, linked saves, and restart safety."""
from contextlib import closing
from datetime import datetime,date,timedelta
import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QPushButton

from life_dashboard.habit_app import HabitWindow,STYLE
from life_dashboard.habit_store import HabitStore
from life_dashboard.scripture_catalog import catalog,books
from life_dashboard.scripture_store import ScriptureStore
from life_dashboard.scripture_service import ScriptureService,SessionInterrupted
from life_dashboard.scripture_study import ScriptureSessionDialog
from life_dashboard.storage_migration import fingerprint


class FakeClock:
    def __init__(self,start=None):
        self.tick=1000.;self.wall=10000.;self.current=start or datetime.now().astimezone()
    def advance(self,seconds):
        self.tick+=seconds;self.wall+=seconds;self.current+=timedelta(seconds=seconds)
    def finish(self,service,session):
        for _ in range(600):
            self.advance(1);service.poll(session)


class ScriptureTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.habits=HabitStore(self.root/'habits.sqlite3');self.store=ScriptureStore(self.root/'scripture_study.sqlite3')
        self.clock=FakeClock()
        self.service=ScriptureService(self.store,self.habits,clock=lambda:self.clock.tick,wall=lambda:self.clock.wall,now=lambda:self.clock.current)

    def tearDown(self):
        self.service.cancel();self.store.close();self.habits.close();self.temp.cleanup()

    def test_catalog_has_all_books_chapters_verses_and_matches_pdf_source(self):
        verses=catalog()
        self.assertEqual((len(books()),len({(v.book,v.chapter) for v in verses}),len(verses)),(15,239,6604))
        self.assertEqual(verses[0].reference,'1 Nephi 1:1');self.assertEqual(verses[-1].reference,'Moroni 10:34')
        self.assertIn('Nephi, having been born of goodly parents',verses[0].text)
        self.assertTrue(verses[-1].text.endswith('dead. Amen.'))
        self.assertFalse(any('\t' in v.text or 'Chapter ' in v.text or '\ufffd' in v.text for v in verses))
        root=Path(__file__).resolve().parents[1]
        data=json.loads(gzip.decompress((root/'src/life_dashboard/data/book_of_mormon.json.gz').read_bytes()))
        self.assertEqual(hashlib.sha256((root/'resources/Book of Mormon.pdf').read_bytes()).hexdigest(),data['source_sha256'])
        self.store.validate()

    def test_complete_is_atomic_idempotent_and_reopens_at_next_verse(self):
        session=self.service.start();self.clock.finish(self.service,session)
        notes='Thoughts <b>as plain text</b>\nSecond line — faith.'
        self.service.complete(session,notes)
        self.service.complete(session,'A repeated callback must not replace the entry.')
        self.assertEqual(len(self.store.history(1)),1);self.assertEqual(self.store.history(1)[0]['notes'],notes)
        self.assertEqual(self.store.progress()['next_ordinal'],2)
        self.assertTrue(self.habits.get_day(session.started_at.date()).scripture)
        original=fingerprint(self.store.path)
        self.store.close();self.store=ScriptureStore(self.root/'scripture_study.sqlite3')
        self.assertEqual(fingerprint(self.store.path),original)
        self.store.validate()

    def test_early_close_restarts_same_verse_without_completion(self):
        original=fingerprint(self.habits.path)
        session=self.service.start();self.clock.advance(1);self.service.poll(session)
        self.service.cancel(session)
        fresh=self.service.start()
        self.assertEqual(fresh.ordinal,session.ordinal);self.assertNotEqual(fresh.id,session.id)
        self.assertEqual(self.service.poll(fresh),600)
        self.assertEqual(self.store.history(1),[])
        self.assertEqual(fingerprint(self.habits.path),original)

    def test_cannot_bypass_timer_and_sleep_does_not_complete_session(self):
        session=self.service.start()
        with self.assertRaises(ValueError):self.service.complete(session,'Too early')
        self.clock.advance(601)
        with self.assertRaises(SessionInterrupted):self.service.poll(session)
        self.assertIsNone(self.service.active);self.assertEqual(self.store.history(1),[])
        self.assertEqual(self.store.progress()['next_ordinal'],1)

    def test_midnight_session_credits_start_date(self):
        yesterday=date.today()-timedelta(days=1)
        start=datetime.combine(yesterday,datetime.min.time(),tzinfo=self.clock.current.tzinfo).replace(hour=23,minute=55)
        self.clock.current=start
        self.habits.connection.execute("UPDATE habit_definitions SET created_on=? WHERE id='scripture'",(yesterday.isoformat(),))
        self.habits.connection.execute("UPDATE habit_targets SET effective_date=? WHERE habit_id='scripture'",(yesterday.isoformat(),))
        session=self.service.start();self.clock.finish(self.service,session);self.service.complete(session,'Across midnight')
        self.assertTrue(self.habits.get_day(yesterday).scripture)
        self.assertFalse(self.habits.get_day(date.today()).scripture)
        self.assertEqual(self.store.history(1)[0]['credit_date'],yesterday.isoformat())

    def test_storage_failure_rolls_back_both_databases_then_can_retry(self):
        session=self.service.start();self.clock.finish(self.service,session)
        before=(fingerprint(self.store.path),fingerprint(self.habits.path))
        self.store.connection.execute("CREATE TEMP TRIGGER fail_scripture BEFORE INSERT ON scripture_entries BEGIN SELECT RAISE(ABORT,'simulated disk failure'); END")
        with self.assertRaisesRegex(Exception,'simulated disk failure'):self.service.complete(session,'Keep these notes')
        self.assertEqual((fingerprint(self.store.path),fingerprint(self.habits.path)),before)
        self.assertIs(self.service.active,session)
        self.store.connection.execute('DROP TRIGGER fail_scripture')
        self.service.complete(session,'Keep these notes')
        self.assertEqual(self.store.history(1)[0]['notes'],'Keep these notes')

    def test_final_verse_wraps_without_overwriting_previous_pass(self):
        session=self.service.start();self.clock.finish(self.service,session);self.service.complete(session,'First pass')
        self.store.connection.execute('UPDATE scripture_progress SET next_ordinal=6604,revision=revision+1')
        last=self.service.start();self.clock.finish(self.service,last);self.service.complete(last,'The end')
        self.assertEqual((self.store.progress()['next_ordinal'],self.store.progress()['cycle']),(1,2))
        again=self.service.start();self.clock.finish(self.service,again);self.service.complete(again,'Second pass')
        self.assertEqual([row['notes'] for row in self.store.history(1)],['First pass','Second pass'])

    def test_other_instances_cannot_start_a_second_session(self):
        self.service.start()
        with closing(ScriptureStore(self.store.path)) as other_store:
            other=ScriptureService(other_store,self.habits)
            with self.assertRaisesRegex(Exception,'another app instance'):other.start()

    def test_linked_habit_rename_is_preserved_and_type_changes_do_not_lose_entries(self):
        self.habits.connection.execute("UPDATE habit_definitions SET name='Daily Scripture' WHERE id='scripture'")
        session=self.service.start();self.clock.finish(self.service,session)
        self.habits.connection.execute("UPDATE habit_targets SET kind='quantity' WHERE habit_id='scripture'")
        with self.assertRaisesRegex(ValueError,'Done / not done'):self.service.complete(session,'Not lost')
        self.assertEqual(self.store.history(1),[])
        self.habits.connection.execute("UPDATE habit_targets SET kind='check' WHERE habit_id='scripture'")
        self.service.complete(session,'Not lost')
        self.assertEqual(self.store.history(1)[0]['habit_id'],'scripture')
        self.assertEqual(self.habits._habit('scripture').name,'Daily Scripture')


class ScriptureUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=TemporaryDirectory();self.root=Path(self.temp.name)
        self.store=HabitStore(self.root/'habits.sqlite3')
        self.app.setStyleSheet(STYLE);self.window=HabitWindow(self.store)
        self.clock=FakeClock()
        service=self.window.scripture_service
        service.clock=lambda:self.clock.tick;service.wall=lambda:self.clock.wall;service.now=lambda:self.clock.current
        self.window.show();self.window.navigate_by_name('Scripture Study');self.app.processEvents()
    def tearDown(self):
        self.window.close();self.window.deleteLater();self.app.processEvents();self.store.close();self.temp.cleanup()

    def test_blank_restart_full_timer_completion_and_verse_navigation(self):
        panel=self.window.scripture
        self.assertLessEqual(self.window.tab_list.horizontalScrollBar().maximum(),0)
        self.assertFalse(any(b.text()=='General Conference Talk' for b in panel.findChildren(QPushButton)))
        self.assertTrue(panel.text.isHidden());self.assertTrue(panel.entries.isHidden())
        first=ScriptureSessionDialog(panel)
        self.assertTrue(first.verse_text.toPlainText())
        first.notes.setPlainText('Discard this draft');first.reject()
        self.assertEqual(self.window.scripture_store.history(1),[])
        second=ScriptureSessionDialog(panel)
        self.assertEqual((second.notes.toPlainText(),second.countdown.text()),('','10:00'))
        second.notes.setPlainText('A completed reflection')
        self.clock.finish(self.window.scripture_service,second.session);second.tick()
        self.assertEqual(second.result(),second.DialogCode.Accepted)
        self.assertEqual(panel.entries.toPlainText(),'')
        panel.display_button.click()
        self.assertIn('A completed reflection',panel.entries.toPlainText())
        self.assertEqual(self.window.scripture_store.progress()['next_ordinal'],2)
        row=next(i for i,h in enumerate(self.window.habits.habits) if h.id=='scripture')
        self.assertEqual(self.window.habits.grid.item(row,date.today().day-1).text(),'✓')
        panel.book.setCurrentText('Moroni');panel.chapter.setCurrentIndex(panel.chapter.findData(10));panel.verse.setCurrentIndex(panel.verse.findData(6604))
        self.assertTrue(panel.text.isHidden());self.assertEqual(panel.text.toPlainText(),'')
        self.window.refresh_all()
        self.assertEqual(panel.entries.toPlainText(),'')
        panel.display_button.click()
        self.assertIn('Moroni 10:34',panel.text.toPlainText())
        self.assertIn('No completed reflections',panel.entries.toPlainText())

    def test_failed_save_keeps_window_text_and_allows_retry(self):
        panel=self.window.scripture;dialog=ScriptureSessionDialog(panel)
        dialog.notes.setPlainText('Keep this reflection')
        self.clock.finish(self.window.scripture_service,dialog.session)
        with patch.object(self.window.scripture_service,'complete',side_effect=OSError('disk unavailable')):
            dialog.tick()
        self.assertEqual(dialog.notes.toPlainText(),'Keep this reflection')
        self.assertFalse(dialog.retry.isHidden());self.assertIn('disk unavailable',dialog.message.text())
        dialog.finish()
        self.assertEqual(self.window.scripture_store.history(1)[0]['notes'],'Keep this reflection')


if __name__=='__main__':unittest.main()
