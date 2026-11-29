"""Qt Widgets interface for the in-memory LifeDashboard prototype."""
import calendar
import sys
from datetime import date, datetime, timedelta

from PySide6.QtCore import QDate, QLocale, Qt, QTime, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox,
    QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QProgressBar, QPushButton, QScrollArea, QStackedWidget, QTableWidget,
    QTableWidgetItem, QTimeEdit, QVBoxLayout, QWidget,
)

from .state import DailyLog, EVENT_TYPES, Event, Session, days_between, period

STYLE = """
QWidget { background: #080b09; color: #f0f5f1; font-family: monospace; font-size: 13px; }
QMainWindow { background: #080b09; }
QLabel#brand { color: #78f5a2; font-size: 22px; font-weight: bold; }
QLabel#clock { color: #78f5a2; font-size: 27px; font-weight: bold; }
QLabel#muted { color: #9aafa0; }
QGroupBox { border: 1px solid #304a38; margin-top: 14px; padding: 18px 12px 12px; font-weight: bold; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; color: #78f5a2; }
QPushButton { border: 1px solid #3c6349; background: #101d15; padding: 9px 12px; text-align: left; }
QPushButton:hover { background: #203e2a; border-color: #78f5a2; }
QPushButton:checked { background: #78f5a2; color: #061109; font-weight: bold; }
QPushButton:disabled { color: #718278; border-color: #26352b; }
QPushButton:focus, QLineEdit:focus, QComboBox:focus { border: 2px solid #78f5a2; }
QLineEdit, QComboBox, QDateEdit, QTimeEdit { border: 1px solid #3c6349; padding: 7px; background: #101710; }
QListWidget, QTableWidget { background: #0b120e; border: 1px solid #304a38; alternate-background-color: #101c14; }
QListWidget::item { padding: 9px; border-bottom: 1px solid #203026; }
QListWidget::item:selected, QTableWidget::item:selected { background: #25452f; color: white; }
QHeaderView::section { background: #15251b; color: #b6d7bf; border: 1px solid #304a38; padding: 8px; }
QProgressBar { border: 1px solid #3c6349; min-height: 24px; text-align: center; background: #111e16; }
QProgressBar::chunk { background: #2c9853; }
QCheckBox { padding: 8px 0; }
QCheckBox::indicator { width: 18px; height: 18px; border: 1px solid #78f5a2; background: #101710; }
QCheckBox::indicator:checked { background: #78f5a2; image: none; }
QScrollArea { border: none; }
QToolTip { background: #203e2a; color: white; border: 1px solid #78f5a2; }
"""


def label(text, muted=False):
    widget = QLabel(text)
    widget.setWordWrap(True)
    if muted:
        widget.setObjectName("muted")
    return widget


def button(text, action):
    widget = QPushButton(text)
    widget.clicked.connect(action)
    return widget


def date_edit(day):
    widget = QDateEdit(QDate(day.year, day.month, day.day))
    widget.setCalendarPopup(True)
    widget.setDisplayFormat("MMM d, yyyy")
    return widget


class EventDialog(QDialog):
    def __init__(self, day, parent=None):
        super().__init__(parent)
        self.setWindowTitle("[ NEW EVENT ]")
        self.setMinimumWidth(460)
        form = QFormLayout(self)
        self.title = QLineEdit()
        self.title.setPlaceholderText("Event title")
        self.kind = QComboBox()
        for key, (group, name, _, _) in EVENT_TYPES.items():
            if key != "To-do":
                self.kind.addItem(f"{group} / {name}", key)
        self.kind.setCurrentIndex(self.kind.findData("One-time"))
        self.start = date_edit(day)
        self.end = date_edit(day)
        self.timed = QCheckBox("Include a time")
        self.time = QTimeEdit(QTime(9, 0))
        self.time.setDisplayFormat("h:mm AP")
        self.time.setEnabled(False)
        self.timed.toggled.connect(self.time.setEnabled)
        form.addRow("Title", self.title)
        form.addRow("Type", self.kind)
        form.addRow("Date / opens", self.start)
        form.addRow("Through / closes", self.end)
        form.addRow(self.timed, self.time)
        form.addRow(label("Tests and multi-day events span both dates. Recurring events repeat from the start date; monthly dates absent from a month are skipped.", True))
        self.error = label("")
        form.addRow(self.error)
        self.kind.currentIndexChanged.connect(self.update_dates)
        self.start.dateChanged.connect(self.update_dates)
        self.update_dates()
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(self.validate)
        controls.rejected.connect(self.reject)
        form.addRow(controls)

    def update_dates(self):
        multi = self.kind.currentData() in ("Test", "Multi-day")
        self.end.setEnabled(multi)
        if not multi or self.end.date() < self.start.date():
            self.end.setDate(self.start.date())

    def validate(self):
        if not self.title.text().strip():
            self.error.setText("Enter an event title.")
            return
        if self.end.date() < self.start.date():
            self.error.setText("The closing date must be on or after the opening date.")
            return
        self.accept()

    def to_event(self):
        return Event(self.title.text().strip(), self.start.date().toPython(),
                     self.end.date().toPython(), self.kind.currentData(),
                     self.time.time().toString("HH:mm") if self.timed.isChecked() else "")


class StudyChart(QWidget):
    def __init__(self):
        super().__init__()
        self.values = []
        self.setMinimumHeight(220)
        self.setAccessibleName("Daily focused study hours, with an eight-hour goal line")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(48, 24, -16, -36)
        ceiling = max(10, max(self.values, default=0))
        painter.setPen(QColor("#9aafa0"))
        painter.drawText(6, rect.top() + 4, f"{ceiling:.0f}h")
        painter.drawText(12, rect.bottom(), "0h")
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        step = rect.width() / max(1, len(self.values))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#51c67b"))
        for i, hours in enumerate(self.values):
            height = hours / ceiling * rect.height()
            painter.drawRect(int(rect.left() + i * step), int(rect.bottom() - height),
                             max(1, int(step * .7)), int(height))
        painter.setPen(QPen(QColor("#e5cd79"), 1, Qt.PenStyle.DashLine))
        goal_y = int(rect.bottom() - 8 / ceiling * rect.height())
        painter.drawLine(rect.left(), goal_y, rect.right(), goal_y)
        painter.setPen(QColor("#e5cd79"))
        painter.drawText(rect.left() + 6, goal_y - 5, "8h daily goal")
        painter.setPen(QColor("#9aafa0"))
        painter.drawText(rect.left(), self.height() - 10, "Daily focused hours • chronological order")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.session = Session()
        self.today = date.today()
        self.anchor = self.today
        # Calendar start remains a product decision; use the user's system locale for now.
        self.first_weekday = QLocale().firstDayOfWeek().value - 1
        self.setWindowTitle("LifeDashboard // prototype")
        self.resize(1250, 850)
        self.setMinimumSize(1000, 680)
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(22)
        side = QVBoxLayout()
        side.addWidget(label("[ LIFE\n  DASHBOARD ]"))
        side.addWidget(label("PERSONAL TERMINAL / 01", True))
        self.pages = QStackedWidget()
        self.nav = []
        for i, name in enumerate(("Dashboard", "Calendar", "Habits", "To-dos", "Statistics")):
            nav = button(f"{i + 1:02} / {name}", lambda checked=False, n=i: self.navigate(n))
            nav.setCheckable(True)
            side.addWidget(nav)
            self.nav.append(nav)
        side.addStretch()
        side.addWidget(label("SESSION ONLY\nChanges reset on exit.", True))
        outer.addLayout(side, 1)
        content = QVBoxLayout()
        header = QHBoxLayout()
        brand = label("LIFE / DASHBOARD")
        brand.setObjectName("brand")
        header.addWidget(brand)
        header.addStretch()
        clock_box = QVBoxLayout()
        self.clock = QLabel()
        self.clock.setObjectName("clock")
        self.date_label = QLabel()
        clock_box.addWidget(self.clock)
        clock_box.addWidget(self.date_label)
        header.addLayout(clock_box)
        content.addLayout(header)
        content.addWidget(self.pages)
        outer.addLayout(content, 5)
        self.habit_views = []
        self.todo_views = []
        self.build_dashboard()
        self.build_calendar()
        self.build_habits()
        self.build_todos()
        self.build_statistics()
        self.navigate(0)
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.tick()

    def page(self, heading, description):
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 12, 0, 12)
        title = label(heading)
        title.setStyleSheet("font-size: 21px; font-weight: bold;")
        layout.addWidget(title)
        layout.addWidget(label(description, True))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        self.pages.addWidget(scroll)
        return layout

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        for i, nav in enumerate(self.nav):
            nav.setChecked(i == index)

    def build_dashboard(self):
        layout = self.page("[ TODAY AT A GLANCE ]", "Your next seven days, daily habits, and things to do.")
        upcoming = QGroupBox("01 / UPCOMING • NEXT 7 DAYS")
        box = QVBoxLayout(upcoming)
        self.upcoming = QListWidget()
        self.upcoming.setFixedHeight(95)
        box.addWidget(self.upcoming)
        box.addWidget(button("Open calendar →", lambda: self.navigate(1)))
        layout.addWidget(upcoming)
        layout.addWidget(self.habits_card())
        layout.addWidget(self.todos_card(undated=True))
        links = QHBoxLayout()
        links.addWidget(button("Open habits →", lambda: self.navigate(2)))
        links.addWidget(button("Open all to-dos →", lambda: self.navigate(3)))
        layout.addLayout(links)

    def habits_card(self):
        card = QGroupBox("02 / DAILY HABITS")
        layout = QVBoxLayout(card)
        total = label("")
        progress = QProgressBar()
        progress.setRange(0, 480)
        balance = label("")
        layout.addWidget(total)
        layout.addWidget(progress)
        layout.addWidget(balance)
        actions = QHBoxLayout()
        actions.addWidget(button("+50 min focus / earn 10 min break", self.log_focus))
        actions.addWidget(button("Log 10 min break", self.log_break))
        layout.addLayout(actions)
        scripture = QCheckBox("Scripture study / 10-minute goal completed")
        scripture.toggled.connect(self.log_scripture)
        layout.addWidget(scripture)
        self.habit_views.append((total, progress, balance, scripture))
        return card

    def build_habits(self):
        layout = self.page("[ HABITS ]", "Manual logs for today. Break credit resets each day; negative balances are allowed.")
        layout.addWidget(self.habits_card())
        layout.addWidget(label("Focus goal: 8 hours. Breaks do not count toward focused study.\nUse the buttons once for each completed period; there is no built-in timer.", True))
        layout.addStretch()

    def log_focus(self):
        self.session.focus(date.today())
        self.refresh()

    def log_break(self):
        self.session.take_break(date.today())
        self.refresh()

    def log_scripture(self, checked):
        self.session.log(date.today()).scripture = checked
        self.refresh()

    def todos_card(self, undated=False):
        card = QGroupBox("03 / UNDATED TO-DOS" if undated else "ACTIVE TO-DOS")
        layout = QVBoxLayout(card)
        row = QHBoxLayout()
        entry = QLineEdit()
        entry.setPlaceholderText("Add something to do…")
        entry.setAccessibleName("New to-do title")
        row.addWidget(entry)
        add = lambda: self.add_todo(entry)
        row.addWidget(button("+ Add", add))
        entry.returnPressed.connect(add)
        layout.addLayout(row)
        items = QListWidget()
        items.setMinimumHeight(130)
        if undated:
            items.setFixedHeight(85)
        layout.addWidget(items)
        actions = QHBoxLayout()
        complete = button("Mark done", lambda: self.complete_todo(items))
        schedule = button("Assign a day…", lambda: self.schedule_todo(items))
        unschedule = button("Remove date", lambda: self.unschedule_todo(items))
        for action in (complete, schedule, unschedule):
            actions.addWidget(action)
        layout.addLayout(actions)
        items.itemSelectionChanged.connect(lambda: self.todo_selection(items, complete, schedule, unschedule))
        self.todo_views.append((items, undated, complete, schedule, unschedule))
        return card

    def build_todos(self):
        layout = self.page("[ TO-DOS ]", "Assign a planned work day to put a task on the calendar in brown. Completed tasks disappear.")
        layout.addWidget(self.todos_card())
        layout.addStretch()

    def selected_todo(self, items):
        item = items.currentItem()
        ident = item.data(Qt.ItemDataRole.UserRole) if item else None
        return next((t for t in self.session.todos if t.id == ident), None)

    def todo_selection(self, items, complete, schedule, unschedule):
        todo = self.selected_todo(items)
        complete.setEnabled(todo is not None)
        schedule.setEnabled(todo is not None)
        unschedule.setEnabled(todo is not None and todo.scheduled is not None)

    def add_todo(self, entry):
        self.session.add_todo(entry.text())
        entry.clear()
        self.refresh()

    def complete_todo(self, items):
        todo = self.selected_todo(items)
        if todo:
            self.session.complete(todo)
            self.refresh()

    def unschedule_todo(self, items):
        todo = self.selected_todo(items)
        if todo:
            self.session.schedule(todo, None)
            self.refresh()

    def schedule_todo(self, items):
        todo = self.selected_todo(items)
        if not todo:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Assign planned work day")
        form = QFormLayout(dialog)
        day = date_edit(todo.scheduled or date.today())
        form.addRow(todo.title, day)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(dialog.accept)
        controls.rejected.connect(dialog.reject)
        form.addRow(controls)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.session.schedule(todo, day.date().toPython())
            self.refresh()

    def build_calendar(self):
        layout = self.page("[ CALENDAR ]", "Click any date to add an event. Calendar week start follows your system locale for this prototype (final choice TBD).")
        controls = QHBoxLayout()
        controls.addWidget(button("< Previous", lambda: self.move_calendar(-1)))
        controls.addWidget(button("Today", self.calendar_today))
        controls.addWidget(button("Next >", lambda: self.move_calendar(1)))
        self.view_mode = QComboBox()
        self.view_mode.addItems(["Week", "Month"])
        self.view_mode.currentTextChanged.connect(self.render_calendar)
        controls.addWidget(self.view_mode)
        self.event_filter = QComboBox()
        self.event_filter.addItems(["All", "School", "Life"])
        self.event_filter.currentTextChanged.connect(self.render_calendar)
        controls.addWidget(self.event_filter)
        layout.addLayout(controls)
        self.calendar_heading = label("")
        layout.addWidget(self.calendar_heading)
        self.calendar_table = QTableWidget(1, 7)
        self.calendar_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.calendar_table.setWordWrap(True)
        self.calendar_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.calendar_table.verticalHeader().hide()
        self.calendar_table.cellClicked.connect(self.calendar_clicked)
        self.calendar_table.setMinimumHeight(310)
        layout.addWidget(self.calendar_table)
        layout.addWidget(label("COLOR KEY / " + " • ".join(f"{key}: {color}" for key, color in
            (("School", "blue / red / orange / yellow"), ("Life", "white / green / pink / purple / gray"), ("To-do", "brown"))), True))
        layout.addWidget(label("Event types are labeled in each date cell. Hover over a cell for full details.", True))

    def calendar_today(self):
        self.anchor = date.today()
        self.render_calendar()

    def move_calendar(self, delta):
        if self.view_mode.currentText() == "Week":
            self.anchor += timedelta(days=7 * delta)
        else:
            month = self.anchor.year * 12 + self.anchor.month - 1 + delta
            year, month = divmod(month, 12)
            self.anchor = date(year, month + 1, 1)
        self.render_calendar()

    def calendar_clicked(self, row, column):
        item = self.calendar_table.item(row, column)
        if item:
            self.add_event(item.data(Qt.ItemDataRole.UserRole))

    def add_event(self, day):
        dialog = EventDialog(day, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.session.events.append(dialog.to_event())
            self.refresh()

    def render_calendar(self):
        week = self.view_mode.currentText() == "Week"
        first = self.anchor if week else self.anchor.replace(day=1)
        start = first - timedelta(days=(first.weekday() - self.first_weekday) % 7)
        rows = 1 if week else ((self.anchor.replace(day=calendar.monthrange(self.anchor.year, self.anchor.month)[1]) - start).days // 7 + 1)
        self.calendar_table.setRowCount(rows)
        self.calendar_table.setHorizontalHeaderLabels([calendar.day_abbr[(self.first_weekday + i) % 7] for i in range(7)])
        end = start + timedelta(days=rows * 7 - 1)
        self.calendar_heading.setText(f"{start:%b %d, %Y} — {end:%b %d, %Y}" if week else f"{self.anchor:%B %Y}")
        for i, day in enumerate(days_between(start, end)):
            events = self.session.events_on(day, self.event_filter.currentText())
            lines = [f"{'[TODAY] ' if day == date.today() else ''}{day:%d %b}"]
            lines += [f"{e.time or 'All day'} / {e.title} [{e.kind}]" for e in events]
            if not events:
                lines.append("+ Add event")
            item = QTableWidgetItem("\n\n".join(lines))
            item.setData(Qt.ItemDataRole.UserRole, day)
            item.setTextAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            item.setToolTip("\n".join(lines))
            if events:
                item.setForeground(QColor(EVENT_TYPES[events[0].kind][2]))
            elif not week and day.month != self.anchor.month:
                item.setForeground(QColor("#9aafa0"))
            if day == date.today():
                item.setBackground(QColor("#153421"))
            self.calendar_table.setItem(i // 7, i % 7, item)
        for row in range(rows):
            self.calendar_table.setRowHeight(row, 260 if week else 110)

    def build_statistics(self):
        layout = self.page("[ STATISTICS ]", "Session study totals and scripture completion. Statistics weeks run Sunday through Saturday.")
        self.stats_range = QComboBox()
        self.stats_range.addItems(["Week", "Month", "Year"])
        self.stats_range.currentTextChanged.connect(self.render_statistics)
        layout.addWidget(self.stats_range)
        self.stats_summary = label("")
        layout.addWidget(self.stats_summary)
        self.chart = StudyChart()
        layout.addWidget(self.chart)
        self.stats_daily = QListWidget()
        self.stats_daily.setMinimumHeight(130)
        layout.addWidget(self.stats_daily)
        layout.addWidget(label("Averages and completion use every calendar day in the selected period, including unlogged and future days as zero. Only this open session contributes data.", True))

    def render_statistics(self):
        start, end = period(date.today(), self.stats_range.currentText())
        days = days_between(start, end)
        logs = [self.session.logs.get(day, DailyLog()) for day in days]
        hours = [log.focused / 60 for log in logs]
        scripture = sum(log.scripture for log in logs)
        focus_goal = sum(log.focused >= 480 for log in logs)
        self.stats_summary.setText(f"{start:%b %d, %Y} — {end:%b %d, %Y}\n"
            f"Focused: {sum(hours):.2f} h  /  daily average: {sum(hours) / len(days):.2f} h\n"
            f"Study goal met: {focus_goal}/{len(days)} days ({focus_goal / len(days):.0%})  /  "
            f"Scripture: {scripture}/{len(days)} days ({scripture / len(days):.0%})")
        self.chart.values = hours
        self.chart.update()
        self.stats_daily.clear()
        for day, log in zip(days, logs):
            self.stats_daily.addItem(f"{day:%a %b %d} / {log.focused / 60:.2f} h focused / scripture {'done' if log.scripture else 'incomplete'}")

    def tick(self):
        now = datetime.now()
        self.clock.setText(now.strftime("%I:%M:%S %p").lstrip("0"))
        self.date_label.setText(now.strftime("%A / %B %d, %Y"))
        if now.date() != self.today:
            self.today = now.date()
            self.refresh()

    def refresh(self):
        today = date.today()
        log = self.session.log(today)
        for total, progress, balance, scripture in self.habit_views:
            total.setText(f"FOCUSED STUDY / {log.focused // 60}h {log.focused % 60:02}m of 8h")
            progress.setValue(min(log.focused, 480))
            progress.setFormat(f"{log.focused / 480:.0%} of daily goal")
            balance.setText(f"BREAK BALANCE / {log.balance:+d} min  •  {log.breaks} min taken")
            scripture.blockSignals(True)
            scripture.setChecked(log.scripture)
            scripture.blockSignals(False)
        self.upcoming.clear()
        for day in days_between(today, today + timedelta(days=6)):
            for event in self.session.events_on(day):
                item = QListWidgetItem(f"{day:%a %b %d} / {event.time or 'All day'} / {event.title} [{event.kind}]")
                item.setForeground(QColor(EVENT_TYPES[event.kind][2]))
                self.upcoming.addItem(item)
        if self.upcoming.count() == 0:
            self.upcoming.addItem("No events in the next seven days. Add your first event in Calendar.")
        for items, undated, complete, schedule, unschedule in self.todo_views:
            selected = self.selected_todo(items)
            items.clear()
            for todo in self.session.todos:
                if undated and todo.scheduled is not None:
                    continue
                text = todo.title + (f" / planned {todo.scheduled:%b %d}" if todo.scheduled else "")
                item = QListWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, todo.id)
                items.addItem(item)
                if selected and selected.id == todo.id:
                    items.setCurrentItem(item)
            if items.count() == 0:
                item = QListWidgetItem("No undated to-dos. Add one above." if undated else "No active to-dos. Add your first task above.")
                item.setFlags(Qt.ItemFlag.NoItemFlags)
                items.addItem(item)
            self.todo_selection(items, complete, schedule, unschedule)
        self.render_calendar()
        self.render_statistics()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("LifeDashboard")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    font = QFont("monospace", 10)
    font.setStyleHint(QFont.StyleHint.Monospace)
    app.setFont(font)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
