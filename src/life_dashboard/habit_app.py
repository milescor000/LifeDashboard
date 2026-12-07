"""LifeDashboard sections with separate local SQLite owners and derived Statistics."""
import argparse
from datetime import date, timedelta
import sqlite3
import sys

from PySide6.QtCore import QDateTime, QTimer, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QHBoxLayout, QMainWindow, QMessageBox, QScrollArea, QFrame, QLayout, QStackedWidget, QVBoxLayout, QWidget, QMenu, QToolButton

from .calendar_app import CalendarWindow, STYLE as CALENDAR_STYLE, button, label
from .calendar_store import CalendarData, CalendarStore, StoreError, database_path
from .calendar_ui import CalendarBoard
from .habit_management import MonthlyHabitsPanel
from .habit_store import HabitStore
from .state import period
from .study_widget import StudyWidget
from .macro_store import MacroStore
from .macro_service import MacroService
from .macro_tracker import MacroTrackerPanel
from .statistics_store import StatisticsStore
from .statistics_service import StatisticsService
from .statistics import StatisticsPanel
from .scripture_store import ScriptureStore
from .scripture_service import ScriptureService
from .scripture_study import ScriptureStudyPanel
from .wishlists_store import WishlistsStore
from .wishlists import WishlistsPanel
from .todo_store import TodoStore
from .todos import TodosPanel,TodoPreview
from .grades_store import GradesStore
from .grades import GradesPanel
from .quotes_store import QuotesStore
from .quotes import QuotesPanel,QuoteCard
from .review_store import ReviewStore
from .reviews import ReviewsPanel
from .pokemon_store import PokemonStore
from .pokemon import PokemonPanel
from .animals_store import AnimalsStore
from .animals import AnimalsPanel
from .preferences import Preferences, TAB_IDS, WIDGET_NAMES
from .layout_controls import ArrangeWidgets, ManageTabs
from .navigation import TabList

STYLE = CALENDAR_STYLE + """
QGroupBox { border: 1px solid #3a5141; border-radius: 6px; margin-top: 12px; padding: 12px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; color: #8cf0ad; }
QPushButton:checked { background: #8cf0ad; color: #071109; font-weight: bold; }
QListWidget { background: #090b0a; border: none; }
QListWidget::item { padding: 10px; margin-bottom: 5px; border: 1px solid #486f53; border-radius: 4px; }
QListWidget::item:selected { background: #294c34; color: white; }
QTableWidget { background: #0e1611; border: 1px solid #35483b; }
QHeaderView::section { background: #1b2e21; border: 1px solid #35483b; padding: 6px; }
"""
ERRORS = (sqlite3.Error, StoreError, OSError, ValueError, KeyError)


class CalendarPanel(CalendarWindow):
    """Embed the existing calendar window as a section, retaining its behavior."""
    data_changed = Signal()

    def reload_calendar(self):
        loaded = super().reload_calendar()
        if loaded:
            self.data_changed.emit()
        return loaded


class DashboardScheduleHost:
    """Reuse Calendar's renderer and actions for the displayed Dashboard week."""
    event_groups = CalendarPanel.event_groups
    date_action_hint = 'Add an entry for this date in Calendar'

    def __init__(self, window):
        self.window = window

    @property
    def session(self):
        return self.window.schedule_data

    def open_day(self, day):
        self.window.open_calendar_week(day)
        self.window.calendar.open_day(day)

    def open_event_day(self, day):
        self.window.open_calendar_week(day)
        self.window.calendar.open_event_day(day)

    def edit_event(self, occurrence):
        self.window.open_calendar_week(occurrence.day)
        self.window.calendar.edit_event(occurrence)

    def complete_event(self, occurrence):
        self.window.calendar.complete_event(occurrence)

    def move_event(self, occurrence, target):
        self.window.calendar.move_event(occurrence, target)


class HabitWindow(QMainWindow):
    errors = ERRORS

    def __init__(self, store, calendar_store=None, preferences=None, macro_store=None, macro_service=None, statistics_store=None, scripture_store=None, wishlists_store=None, todo_store=None, grades_store=None, quotes_store=None, book_reviews_store=None, movie_reviews_store=None, pokemon_store=None, animals_store=None):
        super().__init__()
        self.store = store
        self.closing = False
        self.owns_calendar = calendar_store is None
        self.owns_preferences = preferences is None
        self.calendar_store = calendar_store or CalendarStore(store.path.with_name('calendar.sqlite3'))
        self.preferences = preferences or Preferences(store.path.with_name('settings.sqlite3'))
        self.owns_macro = macro_store is None
        self.macro_store = macro_store or MacroStore(store.path.with_name('macro_tracker.sqlite3'))
        self.macro_service = macro_service or MacroService(self.macro_store,store)
        self.owns_statistics = statistics_store is None
        self.statistics_store = statistics_store or StatisticsStore(store.path.with_name('statistics.sqlite3'))
        self.statistics_service = StatisticsService(self.statistics_store,store)
        self.owns_scripture=scripture_store is None
        self.scripture_store=scripture_store or ScriptureStore(store.path.with_name('scripture_study.sqlite3'))
        self.scripture_service=ScriptureService(self.scripture_store,store)
        self.owns_wishlists=wishlists_store is None
        self.wishlists_store=wishlists_store or WishlistsStore(store.path.with_name('wishlists.sqlite3'))
        self.owns_todos=todo_store is None
        self.todo_store=todo_store or TodoStore(store.path.with_name('todos.sqlite3'))
        self.owns_grades=grades_store is None;self.grades_store=grades_store or GradesStore(store.path.with_name('grades.sqlite3'))
        self.owns_quotes=quotes_store is None;self.quotes_store=quotes_store or QuotesStore(store.path.with_name('quotes.sqlite3'))
        self.owns_book_reviews=book_reviews_store is None;self.book_reviews_store=book_reviews_store or ReviewStore('book',store.path.with_name('book_reviews.sqlite3'))
        self.owns_movie_reviews=movie_reviews_store is None;self.movie_reviews_store=movie_reviews_store or ReviewStore('movie',store.path.with_name('movie_reviews.sqlite3'))
        self.owns_pokemon=pokemon_store is None
        self.pokemon_store=pokemon_store or PokemonStore(store.path.with_name('pokemon.sqlite3'))
        self.owns_animals=animals_store is None
        self.animals_store=animals_store or AnimalsStore(store.path.with_name('animals.sqlite3'))
        self.today = date.today()
        self.today_log = store.get_day(self.today)
        self.week_index = 0
        self.schedule_data = CalendarData()
        self.schedule_key = None
        self.setWindowTitle('LifeDashboard')
        self.resize(1440, 950)
        self.setMinimumSize(1180, 760)
        body = QWidget()
        self.setCentralWidget(body)
        outer = QHBoxLayout(body)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(18)
        sidebar = QVBoxLayout()
        self.pages = QStackedWidget()
        self.dashboard_nav = button('Dashboard',lambda: self.navigate(0))
        self.dashboard_nav.setCheckable(True)
        sidebar.addWidget(self.dashboard_nav)
        self.tab_list = TabList(self,self.preferences.tab_order())
        sidebar.addWidget(self.tab_list,1)
        sidebar.addWidget(button('Manage tabs',lambda:ManageTabs(self).exec()))
        sidebar.addStretch()
        sidebar.addWidget(button('Backup/restore',self.open_recovery))
        side = QWidget()
        side.setLayout(sidebar)
        side.setFixedWidth(190)
        outer.addWidget(side)
        outer.addWidget(self.pages, 1)
        self.build_dashboard()
        self.calendar = CalendarPanel(self.calendar_store)
        self.calendar.setWindowFlags(Qt.WindowType.Widget)
        self.calendar.setMinimumSize(0, 0)
        self.pages.addWidget(self.calendar)
        self.habits = MonthlyHabitsPanel(self)
        self.pages.addWidget(self.habits)
        self.macro_tracker=MacroTrackerPanel(self,self.macro_service)
        self.pages.addWidget(self.macro_tracker)
        self.statistics=StatisticsPanel(self)
        self.pages.addWidget(self.statistics)
        self.scripture=ScriptureStudyPanel(self)
        self.pages.addWidget(self.scripture)
        self.wishlists=WishlistsPanel(self)
        self.pages.addWidget(self.wishlists)
        self.todos=TodosPanel(self);self.pages.addWidget(self.todos)
        self.grades=GradesPanel(self);self.pages.addWidget(self.grades)
        self.quotes=QuotesPanel(self);self.pages.addWidget(self.quotes)
        self.book_reviews=ReviewsPanel(self,'book');self.pages.addWidget(self.book_reviews)
        self.movie_reviews=ReviewsPanel(self,'movie');self.pages.addWidget(self.movie_reviews)
        self.pokemon=PokemonPanel(self);self.pages.addWidget(self.pokemon)
        self.animals=AnimalsPanel(self);self.pages.addWidget(self.animals)
        self.calendar.data_changed.connect(self.calendar_updated)
        self.calendar.timer.timeout.connect(self.check_day)
        self.clock_timer=QTimer(self)
        self.clock_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.timeout.connect(self.check_day)
        self.clock_timer.start(1000)
        self.update_clock()
        self.refresh_all()
        self.navigate(0)

    def build_dashboard(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)
        title = label('Dashboard')
        title.setObjectName('heading')
        header = QHBoxLayout()
        header.addWidget(title)
        self.clock = label('')
        self.clock.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(self.clock,1)
        self.widgets_button=QToolButton()
        self.widgets_button.setText('Widgets')
        self.widgets_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.widgets_menu=QMenu(self)
        self.widgets_button.setMenu(self.widgets_menu)
        header.addWidget(self.widgets_button)
        layout.addLayout(header)
        self.quote_card=QuoteCard(self);layout.addWidget(self.quote_card)
        self.study = StudyWidget(self, date.today)
        self.study.date_label.hide()
        self.dashboard_widgets=QWidget()
        self.widget_layout=QVBoxLayout(self.dashboard_widgets)
        self.widget_layout.setContentsMargins(0,0,0,0)
        self.schedule_widget=QWidget()
        self.schedule_widget.setMinimumHeight(360)
        schedule_layout=QVBoxLayout(self.schedule_widget)
        schedule_layout.setContentsMargins(0,0,0,0)
        controls = QHBoxLayout()
        self.previous_week = button('‹', lambda: self.change_week(-1))
        self.previous_week.setToolTip('Show this week')
        self.next_week = button('›', lambda: self.change_week(1))
        self.next_week.setToolTip('Show next week')
        self.week_heading = label('')
        controls.addWidget(self.previous_week)
        controls.addWidget(self.week_heading, 1)
        controls.addWidget(self.next_week)
        controls.addWidget(button('Open Calendar', self.open_displayed_week))
        schedule_layout.addLayout(controls)
        self.schedule_host = DashboardScheduleHost(self)
        self.week_board = CalendarBoard(self.schedule_host, compact=True)
        schedule_layout.addWidget(self.week_board,1)
        self.todo_preview=TodoPreview(self)
        self.widget_map={'study':self.study,'schedule':self.schedule_widget,'todos':self.todo_preview}
        layout.addWidget(self.dashboard_widgets,1)
        self.apply_widget_layout()
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.dashboard_scroll = QScrollArea()
        self.dashboard_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.dashboard_scroll.setWidgetResizable(True)
        self.dashboard_scroll.setWidget(page)
        self.pages.addWidget(self.dashboard_scroll)

    def current_tab_name(self):
        return TAB_IDS[self.pages.currentIndex()]

    def apply_widget_layout(self):
        if self.closing:return
        while self.widget_layout.count():
            self.widget_layout.takeAt(0)
        settings=self.preferences.dashboard_layout()
        for entry in settings:
            widget=self.widget_map[entry['id']]
            self.widget_layout.addWidget(widget,1 if entry['id']=='schedule' else 0)
            widget.setVisible(entry['visible'])
        if not any(e['id']=='schedule' and e['visible'] for e in settings):
            self.widget_layout.addStretch(1)
        self.widgets_menu.clear()
        for entry in settings:
            action=self.widgets_menu.addAction(WIDGET_NAMES[entry['id']])
            action.setCheckable(True);action.setChecked(entry['visible'])
            action.triggered.connect(lambda checked,key=entry['id']:self.toggle_widget(key,checked))
        self.widgets_menu.addSeparator()
        self.widgets_menu.addAction('Arrange widgets…',lambda:ArrangeWidgets(self).exec())

    def toggle_widget(self,key,visible):
        settings=self.preferences.dashboard_layout()
        for entry in settings:
            if entry['id']==key:entry['visible']=visible
        self.save_widget_layout(settings)

    def save_widget_layout(self,settings):
        try:
            self.preferences.save_dashboard_layout(settings)
        except ERRORS as exc:
            self.show_error(exc)
            return False
        # Rebuild the menu after its triggered action finishes executing.
        QTimer.singleShot(0,self.apply_widget_layout)
        return True

    def open_recovery(self):
        if not self.wishlists.flush():
            self.navigate_by_name('Wishlists');return
        from .recovery_ui import RecoveryDialog
        RecoveryDialog(self).exec()

    def update_clock(self):
        self.clock.setText(QDateTime.currentDateTime().toString('dddd, MMMM d, yyyy  •  h:mm:ss AP'))

    def navigate_by_name(self,name):
        self.navigate(TAB_IDS.index(name))

    def navigate(self, index):
        if hasattr(self,'wishlists') and self.pages.currentWidget() is self.wishlists and index!=6 and not self.wishlists.flush():
            return
        self.pages.setCurrentIndex(index)
        self.dashboard_nav.setChecked(index==0)
        try:
            self.tab_list.select_tab(TAB_IDS[index])
            if index == 0:
                self.refresh_dashboard()
            elif index == 1:
                self.calendar.reload_calendar()
            elif index == 2:
                self.habits.refresh()
            elif index == 3:
                self.macro_tracker.refresh()
            elif index == 4:
                self.statistics.refresh()
            elif index == 5:
                self.scripture.refresh()
            elif index == 6:
                self.wishlists.refresh()
            elif index == 7:
                self.todos.refresh()
            elif index == 8:
                self.grades.refresh()
            elif index == 9:
                self.quotes.refresh()
            elif index == 10:
                self.book_reviews.refresh()
            elif index == 11:
                self.movie_reviews.refresh()
            elif index == 12:
                self.pokemon.refresh()
            elif index == 13:
                self.animals.refresh()
        except ERRORS as exc:
            self.show_error(exc)

    def change_week(self, step):
        self.week_index = min(1, max(0, self.week_index + step))
        self.calendar_updated()

    def open_displayed_week(self):
        self.open_calendar_week(period(date.today(), 'Week')[0] + timedelta(days=7*self.week_index))

    def open_calendar_week(self, day):
        self.calendar.anchor = self.calendar.selected_day = day
        self.calendar.view_mode.setCurrentText('Week')
        self.navigate(1)

    def show_error(self, error, saved=False):
        self.statusBar().showMessage('Saved, but unable to refresh' if saved else 'Unable to save or load data • see details')
        detail = ('Your change was saved, but the screen could not refresh. Reopen or reload before logging again.'
                  if saved else 'Your database has not been reset. No failed write is shown as saved.')
        QMessageBox.critical(self, 'LifeDashboard data error', f'{error}\n\n{detail}')

    def calendar_updated(self):
        try:
            self.refresh_dashboard()
            if hasattr(self,'todos'):self.todos.refresh()
        except ERRORS as exc:
            self.show_error(exc)

    def todo_changed(self):
        try:
            self.todo_preview.refresh();self.calendar.reload_calendar()
        except ERRORS as exc:self.show_error(exc)

    def perform_habit(self, action, message='Saved locally', *, defer_refresh=False):
        try:
            action()
        except ERRORS as exc:
            self.show_error(exc)
            return False
        if self.closing:
            return True
        if defer_refresh:
            QTimer.singleShot(0,self.refresh_after_save)
        else:
            try:
                self.refresh_all()
            except ERRORS as exc:
                self.show_error(exc, saved=True)
                return True
        self.statusBar().showMessage(message, 6000)
        return True

    def refresh_after_save(self):
        if self.closing:
            return
        try:
            self.refresh_all()
        except ERRORS as exc:
            self.show_error(exc,saved=True)

    def refresh_dashboard(self):
        self.quote_card.refresh()
        self.todo_preview.refresh()
        today = date.today()
        calendar = CalendarData(self.calendar_store.list_entries())
        self.today_log = self.store.get_day(today)
        self.study.refresh()
        self.previous_week.setEnabled(self.week_index == 1)
        self.next_week.setEnabled(self.week_index == 0)
        key = (today, self.week_index)
        if key != self.schedule_key or calendar.events != self.schedule_data.events:
            self.schedule_data = calendar
            self.schedule_key = key
            start = period(today, 'Week')[0] + timedelta(days=7*self.week_index)
            first, last = self.week_board.render(start)
            self.week_heading.setText(f"{'This week' if self.week_index == 0 else 'Next week'} • {first:%b %d} – {last:%b %d, %Y}")

    def refresh_all(self):
        self.habits.refresh()
        self.macro_tracker.refresh()
        self.statistics.refresh()
        self.scripture.refresh()
        self.wishlists.refresh()
        self.todos.refresh()
        self.grades.refresh();self.quotes.refresh()
        self.book_reviews.refresh();self.movie_reviews.refresh()
        self.pokemon.refresh()
        self.animals.refresh()
        self.refresh_dashboard()

    def check_day(self):
        today = date.today()
        if today != self.today:
            if period(today, 'Week')[0] != period(self.today, 'Week')[0]:
                self.week_index = 0
            self.today = today
            self.habits.follow_month(today)
            self.macro_tracker.follow_day(today)
            try:
                self.refresh_all()
            except ERRORS as exc:
                self.show_error(exc)

    def closeEvent(self, event):
        if not self.closing and not self.wishlists.flush():
            event.ignore();self.navigate_by_name('Wishlists')
            QMessageBox.warning(self,'Unsaved wishlist changes','Your budget amount could not be saved. It is still available in Wishlists; retry saving or copy it before closing.')
            return
        self.closing = True
        if self.scripture.dialog is not None:
            self.scripture.dialog.reject()
        self.scripture_service.cancel()
        self.calendar.timer.stop()
        self.clock_timer.stop()
        for dialog in list(self.habits.study_dialogs):
            dialog.reject()
        self.calendar.close()
        if self.owns_calendar:
            self.calendar_store.close()
        if self.owns_preferences:
            self.preferences.close()
        if self.owns_macro:
            self.macro_store.close()
        if self.owns_statistics:
            self.statistics_store.close()
        if self.owns_scripture:
            self.scripture_store.close()
        if self.owns_wishlists:
            self.wishlists_store.close()
        if self.owns_todos:
            self.todo_store.close()
        if self.owns_grades:self.grades_store.close()
        if self.owns_quotes:self.quotes_store.close()
        if self.owns_book_reviews:self.book_reviews_store.close()
        if self.owns_movie_reviews:self.movie_reviews_store.close()
        if self.owns_pokemon:self.pokemon_store.close()
        if self.owns_animals:self.animals_store.close()
        super().closeEvent(event)


def main():
    parser = argparse.ArgumentParser(description='LifeDashboard desktop prototype')
    parser.add_argument('--print-db-path', action='store_true', help='Print tab database paths without opening them')
    args = parser.parse_args()
    if args.print_db_path:
        print(f'Calendar: {database_path()}')
        print(f"Habits: {database_path().with_name('habits.sqlite3')}")
        print(f"Settings: {database_path().with_name('settings.sqlite3')}")
        print(f"Macro Tracker: {database_path().with_name('macro_tracker.sqlite3')}")
        print(f"Statistics: {database_path().with_name('statistics.sqlite3')}")
        print(f"Scripture Study: {database_path().with_name('scripture_study.sqlite3')}")
        print(f"Wishlists: {database_path().with_name('wishlists.sqlite3')}")
        print(f"To-Do: {database_path().with_name('todos.sqlite3')}")
        print(f"Grades: {database_path().with_name('grades.sqlite3')}")
        print(f"Quotes: {database_path().with_name('quotes.sqlite3')}")
        print(f"Book Reviews: {database_path().with_name('book_reviews.sqlite3')}")
        print(f"Movie Reviews: {database_path().with_name('movie_reviews.sqlite3')}")
        print(f"Pokemon: {database_path().with_name('pokemon.sqlite3')}")
        print(f"Animals: {database_path().with_name('animals.sqlite3')}")
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName('LifeDashboard')
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    font = QFont('monospace', 11)
    font.setStyleHint(QFont.StyleHint.Monospace)
    app.setFont(font)
    store = calendar_store = preferences = macro_store = statistics_store = scripture_store = wishlists_store = todo_store = grades_store = quotes_store = book_reviews_store = movie_reviews_store = pokemon_store = animals_store = None
    opening = f'Calendar: {database_path()}'
    try:
        calendar_store = CalendarStore()
        opening = f"Habits: {database_path().with_name('habits.sqlite3')}"
        store = HabitStore()
        opening = f"Settings: {database_path().with_name('settings.sqlite3')}"
        preferences = Preferences()
        opening = f"Macro Tracker: {database_path().with_name('macro_tracker.sqlite3')}"
        macro_store=MacroStore()
        opening += f"\nHabits: {store.path}"
        macro_service=MacroService(macro_store,store)
        opening = f"Statistics: {database_path().with_name('statistics.sqlite3')}"
        statistics_store=StatisticsStore()
        opening = f"Scripture Study: {database_path().with_name('scripture_study.sqlite3')}"
        scripture_store=ScriptureStore()
        opening = f"Wishlists: {database_path().with_name('wishlists.sqlite3')}"
        wishlists_store=WishlistsStore()
        opening = f"To-Do: {database_path().with_name('todos.sqlite3')}"
        todo_store=TodoStore()
        opening = f"Grades: {database_path().with_name('grades.sqlite3')}";grades_store=GradesStore()
        opening = f"Quotes: {database_path().with_name('quotes.sqlite3')}";quotes_store=QuotesStore()
        opening = f"Book Reviews: {database_path().with_name('book_reviews.sqlite3')}";book_reviews_store=ReviewStore('book')
        opening = f"Movie Reviews: {database_path().with_name('movie_reviews.sqlite3')}";movie_reviews_store=ReviewStore('movie')
        opening = f"Pokemon: {database_path().with_name('pokemon.sqlite3')}";pokemon_store=PokemonStore()
        opening = f"Animals: {database_path().with_name('animals.sqlite3')}";animals_store=AnimalsStore()
        opening = f'Data directory: {database_path().parent}'
        window = HabitWindow(store,calendar_store,preferences,macro_store,macro_service,statistics_store,scripture_store,wishlists_store,todo_store,grades_store,quotes_store,book_reviews_store,movie_reviews_store,pokemon_store,animals_store)
    except ERRORS as exc:
        for opened in (store,calendar_store,preferences,macro_store,statistics_store,scripture_store,wishlists_store,todo_store,grades_store,quotes_store,book_reviews_store,movie_reviews_store,pokemon_store,animals_store):
            if opened is not None:
                opened.close()
        QMessageBox.critical(None, 'Could not open LifeDashboard', f'{exc}\n\n{opening}\nThe existing databases have not been reset.')
        return 1
    try:
        window.show()
        return app.exec()
    finally:
        for opened in (window.store,window.calendar_store,window.preferences,window.macro_store,window.statistics_store,window.scripture_store,window.wishlists_store,window.todo_store,window.grades_store,window.quotes_store,window.book_reviews_store,window.movie_reviews_store,window.pokemon_store,window.animals_store):
            opened.close()


if __name__ == '__main__':
    sys.exit(main())
