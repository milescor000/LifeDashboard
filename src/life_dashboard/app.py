"""Readable, session-only PySide6 desktop prototype."""
import sys
from datetime import date, datetime, timedelta

from PySide6.QtCore import QDate, Qt, QTime, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox,
    QDoubleSpinBox, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QLabel,
    QInputDialog, QLineEdit, QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea, QTextEdit,
    QStackedWidget, QTimeEdit, QVBoxLayout, QWidget,
)

from .calendar_ui import CalendarBoard, EventRow
from .habit_grid import HabitGrid
from .state import DailyLog, EVENT_TYPES, Event, Session, days_between, period

STYLE = """
QWidget { background: #090b0a; color: #f5f5f5; font-family: monospace; font-size: 14px; }
QLabel#brand { color: #7eefa5; font-size: 20px; font-weight: bold; }
QLabel#clock { font-size: 24px; }
QLabel#muted { color: #a7b6ac; }
QLabel#heading { font-size: 23px; font-weight: bold; }
QGroupBox { border: 1px solid #2c3830; border-radius: 5px; margin-top: 12px; padding: 14px; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; color: #7eefa5; }
QFrame#dayCell, QFrame#taskRow { border: 1px solid #29372e; border-radius: 4px; }
QFrame#todayCell { border: 1px solid #7eefa5; border-radius: 4px; }
QPushButton { background: #17251c; border: 1px solid #395541; border-radius: 4px; padding: 8px 10px; }
QPushButton:hover { background: #263f2e; }
QPushButton:checked { background: #7eefa5; color: #071109; font-weight: bold; }
QPushButton:disabled { color: #738279; border-color: #28312b; }
QPushButton[quiet="true"] { border: none; padding: 5px; text-align: left; }
QPushButton:focus, QLineEdit:focus, QComboBox:focus { border: 2px solid #7eefa5; }
QLineEdit, QTextEdit, QComboBox, QDateEdit, QTimeEdit, QDoubleSpinBox { background: #131a16; border: 1px solid #395541; border-radius: 4px; padding: 7px; }
QProgressBar { background: #17251c; border: none; border-radius: 3px; min-height: 22px; text-align: center; }
QProgressBar::chunk { background: #287d43; border-radius: 3px; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 19px; height: 19px; border: 1px solid #a7b6ac; border-radius: 3px; background: #131a16; }
QCheckBox::indicator:hover { border-color: #7eefa5; }
QCheckBox::indicator:checked { background: #7eefa5; border-color: #7eefa5; image: none; }
QScrollArea { border: none; }
QToolTip { background: #20392a; color: white; border: 1px solid #7eefa5; padding: 5px; }
"""


def label(text, muted=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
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
    widget.calendarWidget().setFirstDayOfWeek(Qt.DayOfWeek.Sunday)
    widget.setDisplayFormat("MMM d, yyyy")
    return widget


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear_layout(item.layout())


def dialog_controls(dialog, form):
    controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
    controls.accepted.connect(dialog.accept)
    controls.rejected.connect(dialog.reject)
    form.addRow(controls)


class EventDialog(QDialog):
    def __init__(self, day, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Event")
        self.setMinimumWidth(460)
        form = QFormLayout(self)
        self.form = form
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
        self.date_hint = label("", True)
        form.addRow(self.date_hint)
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
        kind = self.kind.currentData()
        multi = kind in ("Test", "Multi-day")
        self.end.setEnabled(multi)
        self.form.setRowVisible(self.end, multi)
        if not multi or self.end.date() < self.start.date():
            self.end.setDate(self.start.date())
        if kind == "Test":
            hint = "Shown on opening and closing dates only."
        elif kind == "Multi-day":
            hint = "Shown in gray on every date in this range."
        elif EVENT_TYPES[kind][3]:
            hint = "Repeats from the start date. Monthly events skip months without that day."
        else:
            hint = ""
        self.date_hint.setText(hint)
        self.form.setRowVisible(self.date_hint, bool(hint))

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
        self.setAccessibleName("Daily credited study hours (focus plus logged breaks), with an eight-hour goal line")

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
        painter.drawText(rect.left(), self.height() - 10, "Daily credited hours • focus + logged breaks")


class DayDialog(QDialog):
    def __init__(self, host, day):
        super().__init__(host)
        self.host, self.day = host, day
        self.setWindowTitle(day.strftime("%A, %B %d"))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(520, 480)
        layout = QVBoxLayout(self)
        layout.addWidget(label(day.strftime("%A, %B %d, %Y")))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        self.rows = QVBoxLayout(body)
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)
        layout.addWidget(button("+ Add Event", lambda: host.add_event(day)))
        layout.addWidget(button("Close", self.close))
        self.render()

    def render(self):
        clear_layout(self.rows)
        occurrences = self.host.session.occurrences_on(self.day)
        for occurrence in occurrences:
            self.rows.addWidget(EventRow(self.host, occurrence))
        if not occurrences:
            self.rows.addWidget(label("No active events for this date.", True))
        self.rows.addStretch()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.session = Session()
        self.today = date.today()
        self.anchor = self.today
        self.day_dialogs = []
        self.refresh_pending = False
        self.setWindowTitle("LifeDashboard • prototype")
        self.resize(1400, 900)
        self.setMinimumSize(1100, 720)
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(24)
        side_widget = QWidget()
        side_widget.setFixedWidth(165)
        side = QVBoxLayout(side_widget)
        side.setContentsMargins(0, 0, 0, 0)
        brand = label("LIFE\nDASHBOARD")
        brand.setObjectName("brand")
        side.addWidget(brand)
        side.addSpacing(24)
        self.pages = QStackedWidget()
        self.nav = []
        for i, name in enumerate(("Dashboard", "Calendar", "Habits", "To-dos", "Statistics", "Quotes", "Projects")):
            nav = button(name, lambda checked=False, n=i: self.navigate(n))
            nav.setCheckable(True)
            side.addWidget(nav)
            self.nav.append(nav)
        side.addStretch()
        side.addWidget(label("PROTOTYPE\nResets on exit", True))
        outer.addWidget(side_widget)
        content = QVBoxLayout()
        header = QHBoxLayout()
        self.date_label = label("")
        header.addWidget(self.date_label, 1)
        self.clock = QLabel()
        self.clock.setObjectName("clock")
        header.addWidget(self.clock)
        content.addLayout(header)
        content.addWidget(self.pages, 1)
        outer.addLayout(content, 1)
        self.build_dashboard()
        self.build_calendar()
        self.build_habits()
        self.build_todos()
        self.build_statistics()
        self.build_quotes()
        self.build_projects()
        self.navigate(0)
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.tick()

    def page(self, title, description):
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 18, 0, 8)
        layout.setSpacing(14)
        heading = label(title)
        heading.setObjectName("heading")
        layout.addWidget(heading)
        if description:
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
        layout = self.page("Dashboard", "")
        quote_box = QGroupBox("Quote of the day")
        quote_layout = QVBoxLayout(quote_box)
        self.daily_quote = label("")
        quote_layout.addWidget(self.daily_quote)
        quote_link = button("Open Quotes", lambda: self.navigate(5))
        quote_link.setProperty("quiet", True)
        quote_layout.addWidget(quote_link, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(quote_box)
        study = QGroupBox("Study Time • today")
        box = QVBoxLayout(study)
        self.study_total = label("")
        self.study_breakdown = label("", True)
        self.study_progress = QProgressBar()
        self.study_progress.setRange(0, 480)
        box.addWidget(self.study_total)
        box.addWidget(self.study_breakdown)
        box.addWidget(self.study_progress)
        row = QHBoxLayout()
        row.addWidget(button("+50 min focus", self.log_focus))
        row.addWidget(button("+10 min break", self.log_break))
        self.break_balance = label("")
        row.addWidget(self.break_balance, 1)
        box.addLayout(row)
        layout.addWidget(study)
        controls = QHBoxLayout()
        self.dashboard_heading = label("")
        controls.addWidget(self.dashboard_heading, 1)
        self.dashboard_week = QComboBox()
        self.dashboard_week.addItems(["Current week", "Next week"])
        self.dashboard_week.currentIndexChanged.connect(self.render_dashboard)
        controls.addWidget(self.dashboard_week)
        layout.addLayout(controls)
        self.dashboard_board = CalendarBoard(self)
        layout.addWidget(self.dashboard_board, 1)
        layout.addWidget(label("Click a date to add events. Click an event to edit; drag it to another day to move.", True))
        projects = QGroupBox("Active projects • next steps")
        self.dashboard_steps = QVBoxLayout(projects)
        layout.addWidget(projects)

    def log_focus(self):
        self.session.focus(date.today())
        self.request_refresh()

    def log_break(self):
        self.session.take_break(date.today())
        self.request_refresh()

    def render_dashboard(self):
        anchor = date.today() + timedelta(days=7 * self.dashboard_week.currentIndex())
        start, end = self.dashboard_board.render(anchor)
        self.dashboard_heading.setText(f"{start:%b %d} – {end:%b %d, %Y}")

    def build_calendar(self):
        layout = self.page("Calendar", "Sunday–Saturday • click an event to edit, or drag it to another date.")
        controls = QHBoxLayout()
        controls.addWidget(button("‹ Previous", lambda: self.move_calendar(-1)))
        controls.addWidget(button("Today", self.calendar_today))
        controls.addWidget(button("Next ›", lambda: self.move_calendar(1)))
        controls.addStretch()
        self.view_mode = QComboBox()
        self.view_mode.addItems(["Week", "Month"])
        controls.addWidget(self.view_mode)
        self.event_filter = QComboBox()
        self.event_filter.addItems(["All", "School", "Life"])
        controls.addWidget(self.event_filter)
        layout.addLayout(controls)
        self.calendar_heading = label("")
        layout.addWidget(self.calendar_heading)
        self.calendar_board = CalendarBoard(self)
        layout.addWidget(self.calendar_board, 1)
        self.view_mode.currentTextChanged.connect(self.render_calendar)
        self.event_filter.currentTextChanged.connect(self.render_calendar)

    def calendar_today(self):
        self.anchor = date.today()
        self.render_calendar()

    def move_calendar(self, delta):
        if self.view_mode.currentText() == "Week":
            self.anchor += timedelta(days=7 * delta)
        else:
            index = self.anchor.year * 12 + self.anchor.month - 1 + delta
            year, month = divmod(index, 12)
            if not 1 <= year <= 9999:
                return
            self.anchor = date(year, month + 1, 1)
        self.render_calendar()

    def render_calendar(self):
        month = self.view_mode.currentText() == "Month"
        start, end = self.calendar_board.render(self.anchor, month, self.event_filter.currentText())
        self.calendar_heading.setText(f"{self.anchor:%B %Y}" if month else f"{start:%b %d} – {end:%b %d, %Y}")

    def open_day(self, day):
        for dialog in self.day_dialogs:
            if dialog.day == day:
                dialog.raise_()
                dialog.activateWindow()
                return
        dialog = DayDialog(self, day)
        self.day_dialogs.append(dialog)
        dialog.finished.connect(lambda: self.day_dialogs.remove(dialog))
        dialog.show()

    def add_event(self, day):
        dialog = EventDialog(day, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.session.events.append(dialog.to_event())
            self.request_refresh()

    def complete_event(self, occurrence):
        self.session.complete_occurrence(occurrence)
        self.request_refresh()

    def move_event(self, occurrence, target):
        self.session.move_occurrence(occurrence, target)
        self.request_refresh()

    def edit_event(self, occurrence):
        event = occurrence.event
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit event")
        dialog.setMinimumWidth(440)
        form = QFormLayout(dialog)
        title = QLineEdit(event.title)
        form.addRow("Title", title)
        form.addRow("Type", label(event.kind))
        form.addRow("Date", label(occurrence.day.strftime("%b %d, %Y")))
        timed = QCheckBox("Include time")
        timed.setChecked(bool(occurrence.time))
        time = QTimeEdit(QTime.fromString(occurrence.time, "HH:mm") if occurrence.time else QTime(9, 0))
        time.setDisplayFormat("h:mm AP")
        time.setEnabled(timed.isChecked())
        timed.toggled.connect(time.setEnabled)
        form.addRow(timed, time)
        scope = QComboBox()
        scope.addItems(["Only this occurrence", "Entire series"])
        if event.recurring:
            form.addRow(label("Title changes apply to the entire series. Type and color stay fixed.", True))
            form.addRow("Time change applies to", scope)
        form.addRow(button("Move to another date…", lambda: self.move_from_dialog(dialog, occurrence)))
        if event.recurring:
            form.addRow(button("Delete this occurrence", lambda: self.delete_from_dialog(dialog, occurrence, False)))
            form.addRow(button("Delete entire series…", lambda: self.delete_from_dialog(dialog, occurrence, True)))
        else:
            form.addRow(button("Delete event", lambda: self.delete_from_dialog(dialog, occurrence, False)))
        error = label("")
        form.addRow(error)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        def save():
            if not title.text().strip():
                error.setText("Enter a title.")
                return
            value = time.time().toString("HH:mm") if timed.isChecked() else ""
            self.session.edit_occurrence(occurrence, title.text(), value, scope.currentIndex() == 1)
            dialog.accept()
            self.request_refresh()
        controls.accepted.connect(save)
        controls.rejected.connect(dialog.reject)
        form.addRow(controls)
        dialog.exec()

    def delete_from_dialog(self, dialog, occurrence, whole_series):
        if whole_series:
            answer = QMessageBox.question(dialog, "Delete series", "Delete every occurrence of this series, including moved occurrences?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.session.delete_occurrence(occurrence, whole_series)
        dialog.reject()
        self.request_refresh()

    def move_from_dialog(self, editor, occurrence):
        target = self.choose_date(occurrence.day, "Move event")
        if target is not None:
            self.move_event(occurrence, target)
            editor.reject()

    def choose_date(self, initial, title):
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        form = QFormLayout(dialog)
        picker = date_edit(initial)
        form.addRow("Date", picker)
        dialog_controls(dialog, form)
        return picker.date().toPython() if dialog.exec() == QDialog.DialogCode.Accepted else None

    def build_todos(self):
        layout = self.page("To-dos", "Schedule a planned work day. Use ↑ and ↓ to set priority; check a task to finish it.")
        row = QHBoxLayout()
        self.todo_entry = QLineEdit()
        self.todo_entry.setPlaceholderText("New task")
        self.todo_entry.setAccessibleName("New task title")
        self.todo_entry.returnPressed.connect(self.add_todo)
        row.addWidget(self.todo_entry)
        row.addWidget(button("+ Add task", self.add_todo))
        layout.addLayout(row)
        self.todo_rows = QVBoxLayout()
        self.todo_rows.setSpacing(8)
        layout.addLayout(self.todo_rows)
        layout.addStretch()

    def add_todo(self):
        self.session.add_todo(self.todo_entry.text())
        self.todo_entry.clear()
        self.request_refresh()

    def schedule_todo(self, todo):
        target = self.choose_date(todo.scheduled or date.today(), "Schedule task")
        if target is not None:
            self.session.schedule(todo, target)
            self.request_refresh()

    def unschedule_todo(self, todo):
        self.session.schedule(todo, None)
        self.request_refresh()

    def complete_todo(self, todo):
        self.session.complete(todo)
        self.request_refresh()

    def reorder_todo(self, todo, delta):
        current = self.session.todos.index(todo)
        target = current + delta
        if 0 <= target < len(self.session.todos):
            self.session.todos[current], self.session.todos[target] = self.session.todos[target], todo
            self.request_refresh()

    def render_todos(self):
        clear_layout(self.todo_rows)
        if not self.session.todos:
            self.todo_rows.addWidget(label("No active tasks. Add your first task above.", True))
        for i, todo in enumerate(self.session.todos):
            frame = QFrame()
            frame.setObjectName("taskRow")
            row = QHBoxLayout(frame)
            check = QCheckBox()
            check.setAccessibleName(f"Complete {todo.title}")
            check.clicked.connect(lambda checked=False, t=todo: self.complete_todo(t))
            row.addWidget(check)
            row.addWidget(label(f"{i + 1}. {todo.title}"), 1)
            row.addWidget(button(todo.scheduled.strftime("%b %d, %Y") if todo.scheduled else "Schedule…",
                                 lambda checked=False, t=todo: self.schedule_todo(t)))
            if todo.scheduled:
                remove = button("×", lambda checked=False, t=todo: self.unschedule_todo(t))
                remove.setToolTip("Remove planned date")
                row.addWidget(remove)
            up = button("↑", lambda checked=False, t=todo: self.reorder_todo(t, -1))
            down = button("↓", lambda checked=False, t=todo: self.reorder_todo(t, 1))
            up.setToolTip("Higher priority")
            down.setToolTip("Lower priority")
            up.setEnabled(i > 0)
            down.setEnabled(i < len(self.session.todos) - 1)
            row.addWidget(up)
            row.addWidget(down)
            self.todo_rows.addWidget(frame)

    def build_habits(self):
        layout = self.page("Habits", "Log today's habits here. Study Time logging stays on the Dashboard.")
        toolbar = QHBoxLayout()
        self.habit_count = label("")
        toolbar.addWidget(self.habit_count, 1)
        self.add_habit_button = button("+ Add Habit", self.add_habit)
        toolbar.addWidget(self.add_habit_button)
        layout.addLayout(toolbar)
        self.habit_rows = QVBoxLayout()
        self.habit_rows.setSpacing(12)
        layout.addLayout(self.habit_rows)
        layout.addStretch()

    def add_habit(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Habit")
        form = QFormLayout(dialog)
        name = QLineEdit()
        form.addRow("Name", name)
        kind = QComboBox()
        kind.addItems(["Done / not done", "Daily quantity"])
        form.addRow("Tracking", kind)
        goal = QDoubleSpinBox()
        goal.setRange(.01, 1000000)
        goal.setValue(1)
        unit = QLineEdit()
        unit.setPlaceholderText("e.g. minutes, pages")
        form.addRow("Daily goal", goal)
        form.addRow("Unit", unit)
        goal.setEnabled(False)
        unit.setEnabled(False)
        kind.currentIndexChanged.connect(lambda index: (goal.setEnabled(index == 1), unit.setEnabled(index == 1)))
        error = label("")
        form.addRow(error)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        def save():
            try:
                self.session.add_habit(name.text(), "quantity" if kind.currentIndex() else "check",
                                       goal.value() if kind.currentIndex() else 1, unit.text())
            except ValueError as exc:
                error.setText(str(exc))
                return
            dialog.accept()
            self.request_refresh()
        controls.accepted.connect(save)
        controls.rejected.connect(dialog.reject)
        form.addRow(controls)
        dialog.exec()

    def set_habit(self, habit, value):
        self.session.set_habit(habit, date.today(), value)
        self.render_statistics()

    def render_habits(self):
        clear_layout(self.habit_rows)
        self.habit_count.setText(f"{len(self.session.habits)} of 20 habits")
        self.add_habit_button.setEnabled(len(self.session.habits) < 20)
        for habit in self.session.habits:
            box = QGroupBox(habit.name)
            row = QHBoxLayout(box)
            value = self.session.habit_value(habit, date.today())
            if habit.kind == "study":
                row.addWidget(label(f"{value / 60:.2f} h credited today (focus + logged breaks)"), 1)
                row.addWidget(button("Open study logger", lambda: self.navigate(0)))
            elif habit.kind == "check":
                check = QCheckBox("10-minute goal completed" if habit.id == "scripture" else "Completed today")
                check.setChecked(bool(value))
                check.toggled.connect(lambda checked, h=habit: self.set_habit(h, float(checked)))
                row.addWidget(check)
            else:
                row.addWidget(label(f"Today's total / goal {habit.goal:g} {habit.unit}"), 1)
                amount = QDoubleSpinBox()
                amount.setRange(0, 100000000)
                amount.setValue(value)
                amount.setSuffix(f" {habit.unit}" if habit.unit else "")
                amount.setAccessibleName(f"Today's {habit.name} total")
                amount.valueChanged.connect(lambda number, h=habit: self.set_habit(h, number))
                row.addWidget(amount)
            self.habit_rows.addWidget(box)

    def build_statistics(self):
        layout = self.page("Statistics", "Study Time and habit completion for this session.")
        row = QHBoxLayout()
        self.stats_range = QComboBox()
        self.stats_range.addItems(["Week", "Month", "Year"])
        self.stats_range.currentTextChanged.connect(self.render_statistics)
        row.addWidget(self.stats_range)
        row.addStretch()
        layout.addLayout(row)
        self.stats_summary = label("")
        layout.addWidget(self.stats_summary)
        self.chart = StudyChart()
        layout.addWidget(self.chart, 1)
        self.habit_grid = HabitGrid()
        layout.addWidget(self.habit_grid)
        self.grid_legend = label("✓ Completed   × Missed scheduled day   — Not scheduled   ○ Pending today / future", True)
        layout.addWidget(self.grid_legend)
        self.habit_summary = label("")
        layout.addWidget(self.habit_summary)
        layout.addWidget(label("Credited hours = focus + logged breaks. Averages include all days in the period. Completion percentages use scheduled days through today; future days remain pending.", True))

    def render_statistics(self):
        start, end = period(date.today(), self.stats_range.currentText())
        days = days_between(start, end)
        logs = [self.session.logs.get(day, DailyLog()) for day in days]
        hours = [log.credited / 60 for log in logs]
        self.stats_summary.setText(f"{start:%b %d} – {end:%b %d, %Y}\n"
                                   f"Credited: {sum(hours):.2f} h     Daily average: {sum(hours) / len(days):.2f} h\n"
                                   f"Focus: {sum(log.focused for log in logs) / 60:.2f} h     Logged breaks: {sum(log.breaks for log in logs) / 60:.2f} h")
        self.chart.values = hours
        self.chart.update()
        show_grid = self.stats_range.currentText() in ("Week", "Month")
        self.habit_grid.setVisible(show_grid)
        self.grid_legend.setVisible(show_grid)
        if show_grid:
            self.habit_grid.render(self.session, start, end)
        summaries = []
        for habit in self.session.habits:
            scheduled = [d for d in days if d <= date.today() and self.session.habit_scheduled(habit, d)]
            values = [self.session.habit_value(habit, day) for day in scheduled]
            count = len(values)
            met = sum(v >= habit.goal for v in values)
            average = f" · average {sum(values) / count:.2f} {habit.unit}" if count and habit.kind == "quantity" else ""
            summaries.append(f"{habit.name}: {met}/{count} days completed ({met / count:.0%}){average}" if count else f"{habit.name}: no scheduled days")
        self.habit_summary.setText("\n".join(summaries))

    def build_quotes(self):
        layout = self.page("Quotes", "Keep favorite quotes here. Today's choice stays the same unless you delete it. Quotes reset on exit for now.")
        form = QGroupBox("Add a quote")
        fields = QVBoxLayout(form)
        self.quote_text = QTextEdit()
        self.quote_text.setAcceptRichText(False)
        self.quote_text.setPlaceholderText("Quote text")
        self.quote_text.setAccessibleName("Quote text")
        self.quote_text.setMaximumHeight(100)
        self.quote_author = QLineEdit()
        self.quote_author.setPlaceholderText("Author / source (optional)")
        self.quote_author.setAccessibleName("Quote author or source")
        fields.addWidget(self.quote_text)
        fields.addWidget(self.quote_author)
        self.quote_error = label("")
        self.quote_error.hide()
        fields.addWidget(self.quote_error)
        fields.addWidget(button("+ Add quote", self.add_quote))
        layout.addWidget(form)
        self.quote_rows = QVBoxLayout()
        layout.addLayout(self.quote_rows)
        layout.addStretch()

    def add_quote(self):
        try:
            self.session.add_quote(self.quote_text.toPlainText(), self.quote_author.text())
        except ValueError as exc:
            self.quote_error.setText(str(exc))
            self.quote_error.show()
            return
        self.quote_text.clear()
        self.quote_author.clear()
        self.quote_error.clear()
        self.quote_error.hide()
        self.request_refresh()

    def delete_quote(self, quote):
        self.session.delete_quote(quote)
        self.request_refresh()

    def render_quotes(self):
        clear_layout(self.quote_rows)
        if not self.session.quotes:
            self.quote_rows.addWidget(label("No quotes yet. Add one above to give your Dashboard a quote of the day.", True))
        for quote in self.session.quotes:
            box = QGroupBox(quote.author or "Quote")
            row = QHBoxLayout(box)
            row.addWidget(label(quote.text), 1)
            row.addWidget(button("Delete", lambda checked=False, q=quote: self.delete_quote(q)))
            self.quote_rows.addWidget(box)

    def build_projects(self):
        layout = self.page("Projects", "Only active projects' unfinished next steps appear on Dashboard. Projects reset on exit for now.")
        row = QHBoxLayout()
        self.project_entry = QLineEdit()
        self.project_entry.setPlaceholderText("New project name")
        self.project_entry.setAccessibleName("New project name")
        self.project_entry.returnPressed.connect(self.add_project)
        row.addWidget(self.project_entry)
        row.addWidget(button("+ Add project", self.add_project))
        layout.addLayout(row)
        self.project_error = label("")
        self.project_error.hide()
        layout.addWidget(self.project_error)
        self.project_rows = QVBoxLayout()
        self.project_rows.setSpacing(14)
        layout.addLayout(self.project_rows)
        layout.addStretch()

    def add_project(self):
        try:
            self.session.add_project(self.project_entry.text())
        except ValueError as exc:
            self.project_error.setText(str(exc))
            self.project_error.show()
            return
        self.project_entry.clear()
        self.project_error.clear()
        self.project_error.hide()
        self.request_refresh()

    def delete_project(self, project):
        answer = QMessageBox.question(self, "Delete project", f'Delete “{project.title}” and all of its next steps?')
        if answer == QMessageBox.StandardButton.Yes:
            self.session.delete_project(project)
            self.request_refresh()

    def set_project_active(self, project, active):
        project.active = active
        self.request_refresh()

    def add_project_step(self, project, entry):
        if not entry.text().strip():
            entry.setFocus()
            return
        self.session.add_project_step(project, entry.text())
        entry.clear()
        self.request_refresh()

    def set_step_done(self, step, done):
        step.done = done
        self.request_refresh()

    def edit_project_step(self, step):
        title, accepted = QInputDialog.getText(self, "Edit next step", "Next step", text=step.title)
        if accepted and title.strip():
            step.title = title.strip()
            self.request_refresh()

    def delete_project_step(self, project, step):
        project.steps.remove(step)
        self.request_refresh()

    def render_projects(self):
        clear_layout(self.project_rows)
        if not self.session.projects:
            self.project_rows.addWidget(label("No projects yet. Add a project above, then give it a next step. Active projects will appear on your Dashboard.", True))
        for project in self.session.projects:
            box = QGroupBox(project.title)
            rows = QVBoxLayout(box)
            toolbar = QHBoxLayout()
            active = QCheckBox("Active • show next steps on Dashboard")
            active.setChecked(project.active)
            active.toggled.connect(lambda checked, p=project: self.set_project_active(p, checked))
            toolbar.addWidget(active, 1)
            toolbar.addWidget(button("Delete project…", lambda checked=False, p=project: self.delete_project(p)))
            rows.addLayout(toolbar)
            for step in project.steps:
                line = QHBoxLayout()
                check = QCheckBox()
                check.setChecked(step.done)
                check.setAccessibleName(f"Complete {step.title}")
                check.toggled.connect(lambda checked, s=step: self.set_step_done(s, checked))
                line.addWidget(check)
                line.addWidget(label(step.title, muted=step.done), 1)
                line.addWidget(button("Edit", lambda checked=False, s=step: self.edit_project_step(s)))
                line.addWidget(button("Delete", lambda checked=False, p=project, s=step: self.delete_project_step(p, s)))
                rows.addLayout(line)
            if not project.steps:
                rows.addWidget(label("No next steps yet. What is the next small action?", True))
            add = QHBoxLayout()
            entry = QLineEdit()
            entry.setPlaceholderText("New next step")
            entry.setAccessibleName(f"New next step for {project.title}")
            entry.returnPressed.connect(lambda p=project, e=entry: self.add_project_step(p, e))
            add.addWidget(entry)
            add.addWidget(button("+ Add step", lambda checked=False, p=project, e=entry: self.add_project_step(p, e)))
            rows.addLayout(add)
            self.project_rows.addWidget(box)

    def render_dashboard_extras(self):
        quote = self.session.quote_of_day(date.today())
        self.daily_quote.setText(f'“{quote.text}”' + (f"\n— {quote.author}" if quote.author else "") if quote
                                else "No quotes yet. Add a favorite in Quotes to see your daily quote here.")
        clear_layout(self.dashboard_steps)
        steps = self.session.active_project_steps()
        for project, step in steps:
            check = QCheckBox()
            check.setAccessibleName(f"Complete {project.title}: {step.title}")
            check.toggled.connect(lambda checked, s=step: self.set_step_done(s, checked))
            row = QHBoxLayout()
            row.addWidget(check)
            row.addWidget(label(f"{project.title} / {step.title}"), 1)
            self.dashboard_steps.addLayout(row)
        if not steps:
            self.dashboard_steps.addWidget(label("No next steps from active projects. Add a project and a next step, or activate an existing project.", True))
        self.dashboard_steps.addWidget(button("Open Projects", lambda: self.navigate(6)), 0, Qt.AlignmentFlag.AlignLeft)

    def tick(self):
        now = datetime.now()
        self.clock.setText(now.strftime("%I:%M:%S %p").lstrip("0"))
        self.date_label.setText(now.strftime("%A, %B %d, %Y"))
        if now.date() != self.today:
            self.today = now.date()
            self.request_refresh()

    def request_refresh(self):
        if not self.refresh_pending:
            self.refresh_pending = True
            QTimer.singleShot(0, self.refresh)

    def refresh(self):
        self.refresh_pending = False
        log = self.session.log(date.today())
        self.study_total.setText(f"{log.credited // 60}h {log.credited % 60:02}m credited / 8h goal")
        self.study_breakdown.setText(f"Focus: {log.focused} min   •   Logged breaks: {log.breaks} min   •   Break credit earned: {log.break_credit} min")
        self.study_progress.setValue(min(log.credited, 480))
        self.study_progress.setFormat(f"{log.credited / 480:.0%} of daily goal")
        self.break_balance.setText(f"Break balance: {log.balance:+d} min")
        self.break_balance.setToolTip(f"{log.breaks} minutes taken. Each focus log earns 10 minutes; unused credit does not count toward the goal. Balance resets daily and may be negative.")
        self.render_dashboard()
        self.render_calendar()
        self.render_todos()
        self.render_habits()
        self.render_statistics()
        self.render_quotes()
        self.render_projects()
        self.render_dashboard_extras()
        for dialog in self.day_dialogs:
            dialog.render()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("LifeDashboard")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    font = QFont("monospace", 11)
    font.setStyleHint(QFont.StyleHint.Monospace)
    app.setFont(font)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
