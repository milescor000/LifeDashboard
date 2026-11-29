"""Persistent Dashboard / Calendar / Habits prototype."""
import argparse
from datetime import date, timedelta
import sqlite3
import sys

from PySide6.QtCore import QDate, QEvent, QTime, Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QMainWindow, QMessageBox,
    QProgressBar, QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QVBoxLayout, QWidget,
)

from .calendar_app import CalendarWindow, STYLE as CALENDAR_STYLE, button, date_edit, label
from .calendar_store import CalendarData, StoreError, database_path
from .habit_store import DailyHabitLog, HabitStore
from .habit_management import HabitManagement
from .calendar_ui import CalendarBoard
from .state import period

STYLE = CALENDAR_STYLE + """
QFrame#dashboardCard { border: 1px solid #3a5141; border-radius: 7px; background: #0f1712; }
QFrame#dashboardCard:hover { border-color: #8cf0ad; }
QFrame#dashboardCard:focus { border: 2px solid #8cf0ad; }
QFrame#dashboardCard QLabel, QFrame#dashboardCard QCheckBox { background: transparent; }
QLabel#cardTitle { color: #a8bdae; font-size: 14px; }
QLabel#cardValue { color: #f5f5f5; font-size: 26px; font-weight: bold; }
QGroupBox { border: 1px solid #3a5141; border-radius: 6px; margin-top: 12px; padding: 16px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; color: #8cf0ad; }
QPushButton:checked { background: #8cf0ad; color: #071109; font-weight: bold; }
QProgressBar { background: #1b2e21; border: 1px solid #45694e; border-radius: 3px; min-height: 25px; text-align: center; }
QProgressBar::chunk { background: #2a8447; }
QListWidget, QTableWidget { background: #0e1611; border: 1px solid #35483b; }
QListWidget::item { padding: 9px; border-bottom: 1px solid #26392c; }
QHeaderView::section { background: #1b2e21; border: 1px solid #35483b; padding: 7px; }
"""
ERRORS = (sqlite3.Error, StoreError, OSError, ValueError, KeyError)


def minutes(value):
    return f'{value // 60}h {value % 60:02}m'


def scroll_page(body):
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(body)
    return scroll


class DashboardCard(QFrame):
    activated = Signal()

    def __init__(self, title, target):
        super().__init__()
        self.setObjectName('dashboardCard')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(title)
        self.activated.connect(target)
        self.content = QVBoxLayout(self)
        self.content.setContentsMargins(20, 20, 20, 20)
        self.content.setSpacing(12)
        self.content.setAlignment(Qt.AlignmentFlag.AlignTop)
        heading = self.add_label(title)
        heading.setObjectName('cardTitle')

    def add_label(self, text, large=False):
        widget = label(text)
        widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        if large:
            widget.setObjectName('cardValue')
        self.content.addWidget(widget)
        return widget

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.activated.emit()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activated.emit()
        else:
            super().keyPressEvent(event)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            self.activated.emit()
            return True
        return super().eventFilter(watched, event)


class CalendarPanel(CalendarWindow):
    """Embed the existing calendar window as a section, retaining its behavior."""
    data_changed = Signal()

    def reload_calendar(self):
        loaded = super().reload_calendar()
        if loaded:
            self.data_changed.emit()
        return loaded


class DashboardScheduleHost:
    """Reuse Calendar's renderer and actions for both Dashboard weeks."""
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


class HabitsPanel(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.current_log = DailyHabitLog()
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        heading = label('Habits')
        heading.setObjectName('heading')
        layout.addWidget(heading)
        layout.addWidget(label('Review or log a selected date. Each date has its own balance; nothing carries forward.', True))
        dates = QHBoxLayout()
        dates.addWidget(label('Log date'))
        self.selected_date = date_edit(date.today())
        self.selected_date.setMaximumDate(QDate.currentDate())
        dates.addWidget(self.selected_date)
        dates.addWidget(button('Today', lambda: self.set_date(date.today())))
        dates.addStretch()
        layout.addLayout(dates)
        self.date_context = label('')
        layout.addWidget(self.date_context)
        study = QGroupBox('Study Time • 8-hour daily goal')
        study_layout = QVBoxLayout(study)
        self.study_details = label('')
        study_layout.addWidget(self.study_details)
        self.progress = QProgressBar()
        self.progress.setRange(0, 480)
        study_layout.addWidget(self.progress)
        controls = QHBoxLayout()
        self.focus_button = button('+50 min focus', self.log_focus)
        self.break_button = button('+10 min break', self.log_break)
        controls.addWidget(self.focus_button)
        controls.addWidget(self.break_button)
        controls.addStretch()
        study_layout.addLayout(controls)
        corrections = QHBoxLayout()
        self.remove_focus_button = button('Undo 50 min focus', self.remove_focus)
        self.remove_break_button = button('Undo 10 min break', self.remove_break)
        self.remove_focus_button.setToolTip('Remove one logged focus period and its earned 10-minute break credit')
        self.remove_break_button.setToolTip('Remove one logged 10-minute break')
        corrections.addWidget(self.remove_focus_button)
        corrections.addWidget(self.remove_break_button)
        corrections.addStretch()
        study_layout.addLayout(corrections)
        study_layout.addWidget(label('Undo removes one existing period from this date. Removing used break credit can make the balance negative.', True))
        study_layout.addWidget(label('A focus log earns 10 break minutes. Only logged focus and logged breaks count toward the goal; unused credit does not. No session timer.', True))
        layout.addWidget(study)
        scripture = QGroupBox('Scripture Study • 10-minute daily goal')
        scripture_layout = QVBoxLayout(scripture)
        self.scripture = QCheckBox('Completed the 10-minute goal on this date')
        self.scripture.toggled.connect(self.set_scripture)
        scripture_layout.addWidget(self.scripture)
        layout.addWidget(scripture)
        self.management = HabitManagement(host, self.day)
        layout.addWidget(self.management)
        layout.addWidget(label('Saved dates • click a row to review or update it', True))
        self.history = QTableWidget(0, 6)
        self.history.setHorizontalHeaderLabels(['Date', 'Focus', 'Logged breaks', 'Credited', 'Balance', 'Scripture'])
        self.history.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.history.verticalHeader().hide()
        self.history.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.history.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.history.setMinimumHeight(180)
        self.history.cellClicked.connect(self.select_history)
        layout.addWidget(self.history)
        self.history_empty = label('No saved habit dates yet. Log a focus period, break, or scripture check-in to begin.', True)
        layout.addWidget(self.history_empty)
        layout.addStretch()
        self.selected_date.dateChanged.connect(self.refresh_safely)

    def day(self):
        return self.selected_date.date().toPython()

    def set_date(self, day):
        target = QDate(day.year, day.month, day.day)
        if target == self.selected_date.date():
            self.refresh_safely()
        else:
            self.selected_date.setDate(target)

    def select_history(self, row, column):
        self.set_date(date.fromisoformat(self.history.item(row, 0).data(Qt.ItemDataRole.UserRole)))

    def refresh_safely(self):
        try:
            self.refresh()
        except ERRORS as exc:
            self.host.show_error(exc)

    def log_focus(self):
        self.host.perform_habit(lambda: self.host.store.log_focus(self.day()))

    def log_break(self):
        self.host.perform_habit(lambda: self.host.store.log_break(self.day()))

    def remove_focus(self):
        self.host.perform_habit(lambda: self.host.store.remove_focus(self.day()),
                                'Removed one 50-minute focus period and its 10-minute break credit.')

    def remove_break(self):
        self.host.perform_habit(lambda: self.host.store.remove_break(self.day()),
                                'Removed one logged 10-minute break.')

    def set_scripture(self, done):
        self.host.perform_habit(lambda: self.host.store.set_scripture_done(self.day(), done))

    def refresh(self):
        log = self.host.store.get_day(self.day())
        saved = self.host.store.list_days()
        self.current_log = log
        self.date_context.setText(f"{'Today' if log.day == date.today() else 'Historical date'} • {log.day:%A, %B %d, %Y}")
        self.study_details.setText(f'Focused time: {minutes(log.focused)}\n'
                                   f'Logged break time: {minutes(log.breaks)}\n'
                                   f'Credited toward 8 hours: {minutes(log.credited)}\n'
                                   f'Break credit earned: {log.break_credit} min    Break balance: {log.balance:+d} min')
        self.remove_focus_button.setEnabled(log.focused >= 50)
        self.remove_break_button.setEnabled(log.breaks >= 10)
        self.progress.setValue(min(480, log.credited))
        self.progress.setFormat(f'{log.credited / 480:.0%} of daily goal')
        self.scripture.blockSignals(True)
        self.scripture.setChecked(log.scripture)
        self.scripture.blockSignals(False)
        self.history.setRowCount(len(saved))
        for row, entry in enumerate(saved):
            values = [entry.day.isoformat(), minutes(entry.focused), minutes(entry.breaks),
                      minutes(entry.credited), f'{entry.balance:+d} min', 'Done' if entry.scripture else 'Not done']
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, entry.day.isoformat())
                self.history.setItem(row, column, item)
        self.history_empty.setVisible(not saved)
        self.management.refresh()


class HabitWindow(QMainWindow):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.today = date.today()
        self.today_log = store.get_day(self.today)
        self.schedule_data = CalendarData()
        self.schedule_today = None
        self.setWindowTitle('LifeDashboard • Habit tracking prototype')
        self.resize(1440, 980)
        self.setMinimumSize(1180, 760)
        body = QWidget()
        self.setCentralWidget(body)
        outer = QHBoxLayout(body)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(18)
        sidebar = QVBoxLayout()
        sidebar.setContentsMargins(0, 0, 0, 0)
        title = label('LIFE\nDASHBOARD')
        title.setObjectName('heading')
        sidebar.addWidget(title)
        sidebar.addSpacing(20)
        self.pages = QStackedWidget()
        self.nav = []
        for index, name in enumerate(('Dashboard', 'Calendar', 'Habits')):
            nav = button(name, lambda checked=False, i=index: self.navigate(i))
            nav.setCheckable(True)
            sidebar.addWidget(nav)
            self.nav.append(nav)
        sidebar.addStretch()
        local = label('LOCAL DATA\nSaved on this device', True)
        local.setToolTip(str(store.path))
        sidebar.addWidget(local)
        sidebar.addWidget(button('Data location', lambda: QMessageBox.information(self, 'Local database', str(store.path))))
        sidebar_widget = QWidget()
        sidebar_widget.setLayout(sidebar)
        sidebar_widget.setFixedWidth(175)
        outer.addWidget(sidebar_widget)
        outer.addWidget(self.pages, 1)
        self.build_dashboard()
        self.calendar = CalendarPanel(store)
        self.calendar.setWindowFlags(Qt.WindowType.Widget)
        self.calendar.setMinimumSize(0, 0)
        self.pages.addWidget(self.calendar)
        self.habits = HabitsPanel(self)
        self.pages.addWidget(scroll_page(self.habits))
        self.calendar.data_changed.connect(self.calendar_updated)
        # Reuse the calendar's date refresh; there is no focus/break session timer.
        self.calendar.timer.timeout.connect(self.check_day)
        self.refresh_all()
        self.navigate(0)

    def build_dashboard(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(18)
        heading = label('Dashboard')
        heading.setObjectName('heading')
        layout.addWidget(heading)
        self.dashboard_date = label('')
        layout.addWidget(self.dashboard_date)
        grid = QGridLayout()
        grid.setSpacing(18)
        study = DashboardCard("Today's study progress", self.open_today_habits)
        self.study_card = study
        self.credited_value = study.add_label('', large=True)
        self.study_progress = QProgressBar()
        self.study_progress.setRange(0, 480)
        self.study_progress.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        study.content.addWidget(self.study_progress)
        self.study_breakdown = study.add_label('')
        study_controls = QHBoxLayout()
        self.dashboard_focus = button('+50 min focus', lambda: self.perform_habit(lambda: self.store.log_focus(date.today())))
        self.dashboard_remove_focus = button('Undo 50 min', lambda: self.perform_habit(lambda: self.store.remove_focus(date.today()), 'Removed one 50-minute focus period and its 10-minute break credit.'))
        self.dashboard_remove_focus.setToolTip('Remove one focus period and its earned 10-minute break credit')
        study_controls.addWidget(self.dashboard_focus)
        study_controls.addWidget(self.dashboard_remove_focus)
        study.content.addLayout(study_controls)
        study.add_label('Open Habits →')
        grid.addWidget(study, 0, 0)
        balance = DashboardCard("Today's break balance", self.open_today_habits)
        self.balance_card = balance
        self.balance_value = balance.add_label('', large=True)
        self.balance_details = balance.add_label('')
        balance.add_label('Separate for each date • negative balances allowed')
        break_controls = QHBoxLayout()
        self.dashboard_break = button('+10 min break', lambda: self.perform_habit(lambda: self.store.log_break(date.today())))
        self.dashboard_remove_break = button('Undo 10 min', lambda: self.perform_habit(lambda: self.store.remove_break(date.today()), 'Removed one logged 10-minute break.'))
        self.dashboard_remove_break.setToolTip('Remove one logged 10-minute break')
        break_controls.addWidget(self.dashboard_break)
        break_controls.addWidget(self.dashboard_remove_break)
        balance.content.addLayout(break_controls)
        balance.add_label('Open Habits →')
        grid.addWidget(balance, 0, 1)
        scripture = DashboardCard('Scripture Study', self.open_today_habits)
        self.scripture_card = scripture
        scripture.add_label('10-minute daily goal', large=True)
        self.dashboard_scripture = QCheckBox('Completed today')
        self.dashboard_scripture.toggled.connect(lambda done: self.perform_habit(lambda: self.store.set_scripture_done(date.today(), done)))
        scripture.content.addWidget(self.dashboard_scripture)
        scripture.add_label('Check in here, or open Habits →')
        grid.addWidget(scripture, 1, 0, 1, 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
        jumps = QHBoxLayout()
        jumps.addWidget(button('This week ↓', lambda: self.dashboard_scroll.ensureWidgetVisible(self.this_week_section, 0, 12)))
        jumps.addWidget(button('Next week ↓', lambda: self.dashboard_scroll.ensureWidgetVisible(self.next_week_section, 0, 12)))
        jumps.addStretch()
        layout.addLayout(jumps)
        self.schedule_host = DashboardScheduleHost(self)
        for name, offset in (('this_week', 0), ('next_week', 7)):
            section = QGroupBox('This week' if offset == 0 else 'Next week')
            box = QVBoxLayout(section)
            heading = QHBoxLayout()
            date_range = label('')
            heading.addWidget(date_range, 1)
            open_button = button('Open Calendar', lambda checked=False, days=offset: self.open_calendar_week(period(date.today(), 'Week')[0] + timedelta(days=days)))
            heading.addWidget(open_button)
            box.addLayout(heading)
            board = CalendarBoard(self.schedule_host)
            board.setMinimumHeight(350)
            box.addWidget(board)
            setattr(self, name + '_heading', date_range)
            setattr(self, name + '_board', board)
            setattr(self, name + '_open', open_button)
            setattr(self, name + '_section', section)
            layout.addWidget(section)
        layout.addStretch()
        self.dashboard_scroll = scroll_page(page)
        self.pages.addWidget(self.dashboard_scroll)

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        for i, nav in enumerate(self.nav):
            nav.setChecked(i == index)
        try:
            if index == 0:
                self.refresh_dashboard()
            elif index == 1:
                self.calendar.reload_calendar()
            elif index == 2:
                self.habits.refresh()
        except ERRORS as exc:
            self.show_error(exc)

    def open_today_habits(self):
        try:
            self.habits.set_date(date.today())
        except ERRORS as exc:
            self.show_error(exc)
        self.navigate(2)

    def open_calendar(self):
        self.open_calendar_week(date.today())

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

    def perform_habit(self, action, message='Saved locally'):
        try:
            action()
        except ERRORS as exc:
            self.show_error(exc)
            # Restore checkboxes from the last successful read, without writing anything.
            for check, value in ((self.dashboard_scripture, self.today_log.scripture),
                                 (self.habits.scripture, self.habits.current_log.scripture)):
                check.blockSignals(True)
                check.setChecked(value)
                check.blockSignals(False)
            return False
        try:
            self.refresh_all()
        except ERRORS as exc:
            self.show_error(exc, saved=True)
            return True  # Write committed; leave an explicit load error instead of retrying it.
        self.statusBar().showMessage(message, 6000)
        return True

    def refresh_dashboard(self):
        today = date.today()
        log = self.store.get_day(today)
        calendar = CalendarData(self.store.list_entries())
        self.today_log = log
        self.dashboard_date.setText(today.strftime('%A, %B %d, %Y'))
        self.credited_value.setText(f'{minutes(log.credited)} / 8h goal')
        self.dashboard_remove_focus.setEnabled(log.focused >= 50)
        self.dashboard_remove_break.setEnabled(log.breaks >= 10)
        self.study_progress.setValue(min(log.credited, 480))
        self.study_progress.setFormat(f'{log.credited / 480:.0%} of daily goal')
        self.study_breakdown.setText(f'Focus: {minutes(log.focused)}\nLogged breaks: {minutes(log.breaks)}\nCredited time: {minutes(log.credited)}')
        self.balance_value.setText(f'{log.balance:+d} min')
        self.balance_details.setText(f'Earned: {log.break_credit} min\nLogged breaks used: {log.breaks} min\nUnused credit does not count toward the 8-hour goal.')
        self.dashboard_scripture.blockSignals(True)
        self.dashboard_scripture.setChecked(log.scripture)
        self.dashboard_scripture.blockSignals(False)
        if self.schedule_today != today or calendar.events != self.schedule_data.events:
            self.schedule_data = calendar
            self.schedule_today = today
            start, _ = period(today, 'Week')
            for name, offset in (('this_week', 0), ('next_week', 7)):
                first, last = getattr(self, name + '_board').render(start + timedelta(days=offset))
                getattr(self, name + '_heading').setText(f'{first:%b %d} – {last:%b %d, %Y}')

    def refresh_all(self):
        self.habits.refresh()
        self.refresh_dashboard()

    def check_day(self):
        today = date.today()
        if today != self.today:
            previous = self.today
            self.today = today
            self.habits.selected_date.setMaximumDate(QDate(today.year, today.month, today.day))
            if self.habits.day() == previous:
                self.habits.set_date(today)
            try:
                self.refresh_all()
            except ERRORS as exc:
                self.show_error(exc)

    def closeEvent(self, event):
        self.calendar.close()
        super().closeEvent(event)


def main():
    parser = argparse.ArgumentParser(description='LifeDashboard Dashboard / Calendar / Habits prototype')
    parser.add_argument('--print-db-path', action='store_true', help='Print the shared database path without opening it')
    args = parser.parse_args()
    if args.print_db_path:
        print(database_path())
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName('LifeDashboard')
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    font = QFont('monospace', 11)
    font.setStyleHint(QFont.StyleHint.Monospace)
    app.setFont(font)
    store = None
    try:
        store = HabitStore()
        window = HabitWindow(store)
    except ERRORS as exc:
        if store is not None:
            store.close()
        QMessageBox.critical(None, 'Could not open LifeDashboard', f'{exc}\n\nDatabase: {database_path()}\nThe existing database has not been reset.')
        return 1
    try:
        window.show()
        return app.exec()
    finally:
        store.close()


if __name__ == '__main__':
    sys.exit(main())
