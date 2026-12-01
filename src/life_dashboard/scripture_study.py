"""Timed Scripture sessions and book/chapter/verse reflection navigation."""
from datetime import datetime
import math

from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QComboBox,QDialog,QHBoxLayout,QLabel,QMessageBox,QPlainTextEdit,QTextBrowser,QVBoxLayout,QWidget

from .calendar_app import button,label
from .scripture_catalog import catalog,books
from .scripture_service import SessionInterrupted


class ScriptureSessionDialog(QDialog):
    def __init__(self,panel):
        super().__init__(panel.host)
        self.panel=panel;self.service=panel.host.scripture_service
        self.session=self.service.start();self.saving=False
        self.setWindowTitle('Book of Mormon Verse')
        self.resize(800,650)
        layout=QVBoxLayout(self)
        verse=self.service.store.verse(self.session.ordinal)
        heading=label(verse.reference);heading.setObjectName('heading');layout.addWidget(heading)
        self.countdown=label('10:00');layout.addWidget(self.countdown)
        layout.addWidget(label(f'Habit credit: {self.session.started_at:%b %d, %Y} • Complete the full timer to save and advance.',True))
        self.verse_text=QTextBrowser();self.verse_text.setPlainText(verse.text);layout.addWidget(self.verse_text,1)
        layout.addWidget(label('Thoughts, impressions, and lessons learned'))
        self.notes=QPlainTextEdit();self.notes.setPlaceholderText('One reflection for this session…');layout.addWidget(self.notes,2)
        self.message=label('Closing early discards these notes. The same verse will restart with a blank text box and a fresh timer.',True)
        layout.addWidget(self.message)
        controls=QHBoxLayout();controls.addWidget(button('End session without saving',self.reject))
        controls.addStretch();self.retry=button('Retry saving completed session',self.finish)
        self.retry.hide();controls.addWidget(self.retry);layout.addLayout(controls)
        self.timer=QTimer(self);self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(250);self.timer.timeout.connect(self.tick);self.timer.start()

    def tick(self):
        try:remaining=self.service.poll(self.session)
        except SessionInterrupted as error:
            self.timer.stop();self.notes.clear();self.reject()
            QMessageBox.information(self.panel,'Study session interrupted',str(error))
            return
        seconds=math.ceil(remaining)
        self.countdown.setText(f'{seconds//60:02d}:{seconds%60:02d}')
        if remaining==0:
            self.timer.stop();self.finish()

    def finish(self):
        if self.saving:return
        self.saving=True
        try:self.service.complete(self.session,self.notes.toPlainText())
        except self.panel.host.errors as error:
            self.message.setText(f'Not saved: {error}\nYour text is still here. Correct the problem and retry; progress has not advanced.')
            self.retry.show()
        else:
            self.panel.select_verse(self.session.ordinal)
            self.panel.host.refresh_after_save()
            self.accept()
        finally:self.saving=False

    def done(self,result):
        self.timer.stop();self.service.cancel(self.session)
        self.notes.clear()
        super().done(result)


class ScriptureStudyPanel(QWidget):
    def __init__(self,host):
        super().__init__()
        self.host=host;self.dialog=None;self.displayed_ordinal=None
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0)
        heading=QHBoxLayout();title=label('Scripture Study');title.setObjectName('heading');heading.addWidget(title,1)
        heading.addWidget(button('Database path',lambda:QMessageBox.information(self,'Scripture Study database',str(self.host.scripture_store.path))))
        layout.addLayout(heading)
        self.progress=label('');layout.addWidget(self.progress)
        row=QHBoxLayout();self.start_button=button('Book of Mormon Verse',self.start_session);row.addWidget(self.start_button)
        coming=label('General Conference Talk • Coming Soon');coming.setWordWrap(False)
        row.addWidget(coming,1);layout.addLayout(row)
        layout.addWidget(label('Browse verses and completed reflections'))
        controls=QHBoxLayout();self.book=QComboBox();self.book.addItems(books());self.chapter=QComboBox();self.verse=QComboBox()
        for name,control in (('Book',self.book),('Chapter',self.chapter),('Verse',self.verse)):
            controls.addWidget(label(name));controls.addWidget(control,1 if name=='Book' else 0)
        self.display_button=button('Display verse',self.display_selected)
        controls.addWidget(self.display_button)
        layout.addLayout(controls)
        self.empty=label('Choose a book, chapter, and verse, then press Display verse to view its text and saved reflections.',True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.empty,1)
        self.text=QTextBrowser();layout.addWidget(self.text,1)
        self.entries=QTextBrowser();layout.addWidget(self.entries,2)
        self.book.currentIndexChanged.connect(self.load_chapters)
        self.chapter.currentIndexChanged.connect(self.load_verses)
        self.verse.currentIndexChanged.connect(self.clear_history)
        self.load_chapters()
        self.select_verse(self.host.scripture_store.progress()['next_ordinal'])

    def select_verse(self,ordinal):
        verse=self.host.scripture_store.verse(ordinal)
        self.book.setCurrentText(verse.book)
        self.chapter.setCurrentIndex(self.chapter.findData(verse.chapter))
        self.verse.setCurrentIndex(self.verse.findData(ordinal))
        self.clear_history()

    def load_chapters(self,*args):
        self.chapter.blockSignals(True);self.chapter.clear()
        for chapter in sorted({v.chapter for v in catalog() if v.book==self.book.currentText()}):
            self.chapter.addItem(str(chapter),chapter)
        self.chapter.blockSignals(False);self.load_verses()

    def load_verses(self,*args):
        self.verse.blockSignals(True);self.verse.clear()
        for verse in catalog():
            if verse.book==self.book.currentText() and verse.chapter==self.chapter.currentData():
                self.verse.addItem(str(verse.verse),verse.ordinal)
        self.verse.blockSignals(False);self.clear_history()

    def clear_history(self,*args):
        self.displayed_ordinal=None
        self.text.clear();self.entries.clear()
        self.text.hide();self.entries.hide();self.empty.show()

    def display_selected(self):
        self.displayed_ordinal=self.verse.currentData()
        self.show_history()

    def show_history(self,*args):
        ordinal=self.displayed_ordinal
        if ordinal is None:return
        self.empty.hide();self.text.show();self.entries.show()
        verse=self.host.scripture_store.verse(ordinal)
        self.text.setPlainText(f'{verse.reference}\n\n{verse.text}')
        history=self.host.scripture_store.history(ordinal)
        self.entries.setPlainText('\n\n────────────────────\n\n'.join(
            f"Reading {row['cycle']} • {datetime.fromisoformat(row['completed_at']):%b %d, %Y %I:%M %p}\n"
            f"Habit date: {row['credit_date']}\n\n{row['notes'] or '(No notes entered.)'}" for row in history)
            if history else 'No completed reflections for this verse yet. Start Book of Mormon Verse to follow your reading sequence.')

    def refresh(self):
        progress=self.host.scripture_store.progress();verse=self.host.scripture_store.verse(progress['next_ordinal'])
        self.progress.setText(f"Next session: {verse.reference} • Reading {progress['cycle']}")
        self.show_history()

    def start_session(self):
        if self.dialog is not None:
            self.dialog.raise_();self.dialog.activateWindow();return
        try:self.dialog=ScriptureSessionDialog(self)
        except self.host.errors as error:
            self.host.scripture_service.cancel()
            self.host.show_error(error);return
        try:self.dialog.exec()
        finally:
            self.dialog.deleteLater();self.dialog=None
            if not self.host.closing:self.refresh()
