"""Dashboard, Calendar, and monthly habit tracking on shared local SQLite."""
import argparse
from datetime import date, timedelta
import sqlite3
import sys

from PySide6.QtCore import QDateTime, QTimer, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QHBoxLayout, QMainWindow, QMessageBox, QStackedWidget, QVBoxLayout, QWidget

from .calendar_app import CalendarWindow, STYLE as CALENDAR_STYLE, button, label
from .calendar_store import CalendarData, CalendarStore, StoreError, database_path
from .calendar_ui import CalendarBoard
from .habit_management import MonthlyHabitsPanel
from .habit_store import HabitStore
from .state import period
from .study_widget import StudyWidget
from .preferences import Preferences, TAB_IDS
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

    def __init__(self, store, calendar_store=None, preferences=None):
        super().__init__()
        self.store = store
        self.closing = False
        self.owns_calendar = calendar_store is None
        self.owns_preferences = preferences is None
        self.calendar_store = calendar_store or CalendarStore(store.path.with_name('calendar.sqlite3'))
        self.preferences = preferences or Preferences(store.path.with_name('settings.sqlite3'))
        self.today = date.today()
        self.today_log = store.get_day(self.today)
        self.week_index = 0
        self.schedule_data = CalendarData()
        self.schedule_key = None
        self.setWindowTitle('LifeDashboard • Habit tracking prototype')
        self.resize(1440, 950)
        self.setMinimumSize(1180, 760)
        body = QWidget()
        self.setCentralWidget(body)
        outer = QHBoxLayout(body)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(18)
        sidebar = QVBoxLayout()
        title = label('LIFE\nDASHBOARD')
        title.setObjectName('heading')
        sidebar.addWidget(title)
        sidebar.addSpacing(20)
        self.pages = QStackedWidget()
        self.dashboard_nav = button('Dashboard',lambda: self.navigate(0))
        self.dashboard_nav.setCheckable(True)
        sidebar.addWidget(self.dashboard_nav)
        self.tab_list = TabList(self,self.preferences.tab_order())
        sidebar.addWidget(self.tab_list)
        sidebar.addWidget(label('Drag tabs to reorder',True))
        sidebar.addStretch()
        local = label('LOCAL DATA\nSaved on this device', True)
        local.setToolTip(f'Calendar: {self.calendar_store.path}\nHabits: {store.path}')
        sidebar.addWidget(local)
        sidebar.addWidget(button('Data locations',lambda: QMessageBox.information(self,'Local databases',f'Calendar: {self.calendar_store.path}\nHabits: {store.path}\nSettings: {self.preferences.path}')))
        side = QWidget()
        side.setLayout(sidebar)
        side.setFixedWidth(170)
        outer.addWidget(side)
        outer.addWidget(self.pages, 1)
        self.build_dashboard()
        self.calendar = CalendarPanel(self.calendar_store)
        self.calendar.setWindowFlags(Qt.WindowType.Widget)
        self.calendar.setMinimumSize(0, 0)
        self.pages.addWidget(self.calendar)
        self.habits = MonthlyHabitsPanel(self)
        self.pages.addWidget(self.habits)
        self.calendar.data_changed.connect(self.calendar_updated)
        self.calendar.timer.timeout.connect(self.check_day)
        self.calendar.timer.timeout.connect(self.update_clock)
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
        layout.addLayout(header)
        self.study = StudyWidget(self, date.today)
        layout.addWidget(self.study)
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
        layout.addLayout(controls)
        self.schedule_host = DashboardScheduleHost(self)
        self.week_board = CalendarBoard(self.schedule_host, compact=True)
        layout.addWidget(self.week_board, 1)
        layout.addWidget(label('Click an event to edit it. Crowded dates show an Open day link; the full calendar is always available.', True))
        self.pages.addWidget(page)

    def update_clock(self):
        self.clock.setText(QDateTime.currentDateTime().toString('dddd, MMMM d, yyyy  •  h:mm:ss AP'))

    def navigate_by_name(self,name):
        self.navigate(TAB_IDS.index(name))

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        self.dashboard_nav.setChecked(index==0)
        self.tab_list.clearSelection()
        for row in range(self.tab_list.count()):
            if self.tab_list.item(row).text()==TAB_IDS[index]:
                self.tab_list.setCurrentRow(row)
        if index==0:
            self.tab_list.setCurrentRow(-1)
        try:
            if index == 0:
                self.refresh_dashboard()
            elif index == 1:
                self.calendar.reload_calendar()
            else:
                self.habits.refresh()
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
        except ERRORS as exc:
            self.show_error(exc)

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
        self.refresh_dashboard()

    def check_day(self):
        today = date.today()
        if today != self.today:
            if period(today, 'Week')[0] != period(self.today, 'Week')[0]:
                self.week_index = 0
            self.today = today
            self.habits.follow_month(today)
            try:
                self.refresh_all()
            except ERRORS as exc:
                self.show_error(exc)

    def closeEvent(self, event):
        self.closing = True
        self.calendar.timer.stop()
        for dialog in list(self.habits.study_dialogs):
            dialog.reject()
        self.calendar.close()
        if self.owns_calendar:
            self.calendar_store.close()
        if self.owns_preferences:
            self.preferences.close()
        super().closeEvent(event)


def main():
    parser = argparse.ArgumentParser(description='LifeDashboard Dashboard / Calendar / Habits prototype')
    parser.add_argument('--print-db-path', action='store_true', help='Print tab database paths without opening them')
    args = parser.parse_args()
    if args.print_db_path:
        print(f'Calendar: {database_path()}')
        print(f"Habits: {database_path().with_name('habits.sqlite3')}")
        print(f"Settings: {database_path().with_name('settings.sqlite3')}")
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName('LifeDashboard')
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    font = QFont('monospace', 11)
    font.setStyleHint(QFont.StyleHint.Monospace)
    app.setFont(font)
    store = calendar_store = preferences = None
    try:
        calendar_store = CalendarStore()
        store = HabitStore()
        preferences = Preferences()
        window = HabitWindow(store,calendar_store,preferences)
    except ERRORS as exc:
        for opened in (store,calendar_store,preferences):
            if opened is not None:
                opened.close()
        QMessageBox.critical(None, 'Could not open LifeDashboard', f'{exc}\n\nDatabase: {database_path()}\nThe existing database has not been reset.')
        return 1
    try:
        window.show()
        return app.exec()
    finally:
        for opened in (store,calendar_store,preferences):
            opened.close()


if __name__ == '__main__':
    sys.exit(main())
