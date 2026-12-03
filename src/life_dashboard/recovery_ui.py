"""One full backup/restore dialog; no per-tab partial restore flows."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtWidgets import QDialog,QFileDialog,QMessageBox,QVBoxLayout
from .calendar_app import button,label
from .calendar_store import CalendarStore
from .habit_store import HabitStore
from .preferences import Preferences
from .macro_store import MacroStore
from .macro_service import MacroService
from .statistics_store import StatisticsStore
from .statistics_service import StatisticsService
from .scripture_store import ScriptureStore
from .scripture_service import ScriptureService
from .wishlists_store import WishlistsStore
from .todo_store import TodoStore
from .grades_store import GradesStore
from .quotes_store import QuotesStore
from .review_store import ReviewStore
from .pokemon_store import PokemonStore
from .animals_store import AnimalsStore
from .data_recovery import create_backup,restore_backup,validate_archive


class RecoveryDialog(QDialog):
    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.root=host.store.path.parent
        self.setWindowTitle('Backup / restore')
        self.setMinimumWidth(380)
        self.stores_closed=False
        layout=QVBoxLayout(self)
        layout.addWidget(label('Includes all tab databases, wishlists, Scripture reflections, and saved preferences.'))
        layout.addWidget(button('Create full backup…',self.backup))
        layout.addWidget(button('Restore full backup…',self.restore))
        layout.addWidget(button('Close',self.accept))

    def backup(self):
        if not self.host.wishlists.flush():return
        default=Path.home()/f'LifeDashboard-{datetime.now():%Y%m%d-%H%M%S}.ldbackup'
        filename,_=QFileDialog.getSaveFileName(self,'Create full backup',str(default),'LifeDashboard backup (*.ldbackup)')
        if not filename:return
        if not filename.lower().endswith('.ldbackup'):filename+='.ldbackup'
        try:
            result=create_backup(self.root,filename)
        except self.host.errors as exc:
            QMessageBox.critical(self,'Backup failed',str(exc));return
        QMessageBox.information(self,'Backup saved',str(result))

    def close_stores(self):
        self.host.calendar.timer.stop()
        self.host.clock_timer.stop()
        self.stores_closed=True
        if self.host.scripture.dialog is not None:self.host.scripture.dialog.reject()
        self.host.scripture_service.cancel()
        for store in (self.host.animals_store,self.host.pokemon_store,self.host.book_reviews_store,self.host.movie_reviews_store,self.host.grades_store,self.host.quotes_store,self.host.todo_store,self.host.wishlists_store,self.host.scripture_store,self.host.statistics_store,self.host.macro_store,self.host.calendar_store,self.host.store,self.host.preferences):store.close()

    def reopen_stores(self):
        opened=[]
        try:
            calendar=CalendarStore(self.root/'calendar.sqlite3');opened.append(calendar)
            habits=HabitStore(self.root/'habits.sqlite3');opened.append(habits)
            preferences=Preferences(self.root/'settings.sqlite3');opened.append(preferences)
            macro=MacroStore(self.root/'macro_tracker.sqlite3');opened.append(macro)
            service=MacroService(macro,habits)
            statistics=StatisticsStore(self.root/'statistics.sqlite3');opened.append(statistics)
            scripture=ScriptureStore(self.root/'scripture_study.sqlite3');opened.append(scripture)
            scripture_service=ScriptureService(scripture,habits)
            wishlists=WishlistsStore(self.root/'wishlists.sqlite3');opened.append(wishlists)
            todos=TodoStore(self.root/'todos.sqlite3');opened.append(todos)
            grades=GradesStore(self.root/'grades.sqlite3');opened.append(grades)
            quotes=QuotesStore(self.root/'quotes.sqlite3');opened.append(quotes)
            books=ReviewStore('book',self.root/'book_reviews.sqlite3');opened.append(books)
            movies=ReviewStore('movie',self.root/'movie_reviews.sqlite3');opened.append(movies)
            pokemon=PokemonStore(self.root/'pokemon.sqlite3');opened.append(pokemon)
            animals=AnimalsStore(self.root/'animals.sqlite3');opened.append(animals)
        except Exception:
            for store in opened:store.close()
            raise
        host=self.host
        host.calendar_store=calendar;host.store=habits;host.preferences=preferences
        host.macro_store=macro;host.macro_service=service;host.macro_tracker.service=service
        host.statistics_store=statistics;host.statistics_service=StatisticsService(statistics,habits)
        host.scripture_store=scripture;host.scripture_service=scripture_service
        host.wishlists_store=wishlists
        host.wishlists.profile=None
        host.todo_store=todos
        host.grades_store=grades;host.quotes_store=quotes
        host.book_reviews_store=books;host.movie_reviews_store=movies
        host.pokemon_store=pokemon
        host.animals_store=animals
        host.calendar.store=calendar
        self.stores_closed=False
        host.tab_list.reload()
        host.habits.selected_header_id=None
        host.habits.current_month()
        host.week_index=0;host.schedule_key=None
        host.apply_widget_layout();host.calendar.reload_calendar();host.refresh_all();host.navigate(0)
        host.calendar.timer.start()
        host.clock_timer.start(1000)

    def restore(self):
        filename,_=QFileDialog.getOpenFileName(self,'Restore full backup',str(Path.home()),'LifeDashboard backup (*.ldbackup)')
        if not filename:return
        self.restore_from(filename)

    def restore_from(self,filename):
        if not self.host.wishlists.flush():return False
        try:
            with TemporaryDirectory(prefix='lifedashboard-review-') as work:
                manifest=validate_archive(filename,work)
        except self.host.errors as exc:
            QMessageBox.critical(self,'Invalid backup',str(exc));return False
        answer=QMessageBox.question(self,'Restore full backup',
            f"Restore {Path(filename).name}?\nSaved: {manifest.get('created_at','Unknown')}\n\n"
            'This replaces all tab data, including wishlists, Scripture reflections, and preferences. A full backup of the current data will be kept first.',
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if answer!=QMessageBox.StandardButton.Yes:return False
        try:
            safety=restore_backup(filename,self.root,self.close_stores)
            self.reopen_stores()
        except self.host.errors as exc:
            if self.stores_closed:
                self.host.closing=True
                QMessageBox.critical(self,'Restore interrupted',
                    f'{exc}\n\nClose other app instances, then reopen LifeDashboard to finish. '
                    f'The pre-restore backup is retained in:\n{self.root}')
                self.reject();self.host.close()
            else:QMessageBox.critical(self,'Restore failed',str(exc))
            return False
        QMessageBox.information(self,'Restore complete',f'Previous data backup:\n{safety}')
        return True
