"""Independent Calendar prototype: python -m life_dashboard.calendar_app."""
import argparse
from copy import deepcopy
from datetime import date, timedelta
import sqlite3
import sys

from PySide6.QtCore import QDate, Qt, QTime, QTimer
from PySide6.QtGui import QColor, QFont, QPalette, QBrush
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox,
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QScrollArea, QStyledItemDelegate, QTimeEdit, QVBoxLayout, QWidget,
)

from .calendar_store import CATEGORIES, CalendarData, CalendarEntry, CalendarStore, StoreError, database_path
from .calendar_ui import CalendarBoard, add_event_rows
from .calendar_policy import DAY_GROUPS, default_urgency
from .state import OccurrenceOverride

STYLE = """
QWidget { background: #090b0a; color: #f5f5f5; font-family: monospace; font-size: 14px; }
QLabel#heading { color: #8cf0ad; font-size: 24px; font-weight: bold; }
QLabel#muted { color: #a7b6ac; }
QLabel#eventGroupHeading { color: #bdcebf; font-size: 12px; border-top: 1px solid #3c5142; padding-top: 7px; }
QComboBox QAbstractItemView { background: #101811; selection-background-color: #26432e; outline: none; }
QFrame#dayCell { border: 1px solid #35483b; border-radius: 4px; }
QFrame#todayCell { border: 1px solid #8cf0ad; border-radius: 4px; }
QPushButton { background: #17251c; border: 1px solid #486f53; border-radius: 4px; padding: 8px 10px; }
QPushButton:hover { background: #294c34; }
QPushButton:disabled { color: #8b9d90; border-color: #333c35; }
QPushButton[quiet="true"] { border: none; padding: 5px; text-align: left; }
QPushButton:focus, QLineEdit:focus, QComboBox:focus { border: 2px solid #8cf0ad; }
QLineEdit, QComboBox, QDateEdit, QTimeEdit { background: #131c16; border: 1px solid #486f53; border-radius: 4px; padding: 7px; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 19px; height: 19px; border: 1px solid #b7c6bc; border-radius: 3px; background: #131a16; }
QCheckBox::indicator:checked { background: #8cf0ad; border-color: #8cf0ad; image: none; }
QScrollArea { border: none; }
QToolTip { background: #20392a; color: white; border: 1px solid #8cf0ad; padding: 5px; }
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
    widget.setDisplayFormat("MMM d, yyyy")
    widget.setCalendarPopup(True)
    widget.calendarWidget().setFirstDayOfWeek(Qt.DayOfWeek.Sunday)
    return widget


class EventTypeDelegate(QStyledItemDelegate):
    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        brush = index.data(Qt.ItemDataRole.ForegroundRole)
        if brush is not None:
            color = brush.color() if isinstance(brush, QBrush) else brush
            option.palette.setColor(QPalette.ColorRole.Text, color)
            option.palette.setColor(QPalette.ColorRole.HighlightedText, color)
            option.palette.setColor(QPalette.ColorRole.Highlight, QColor("#26432e"))


class EntryEditor(QDialog):
    def __init__(self, host, day, occurrence=None):
        super().__init__(host)
        self.host, self.occurrence = host, occurrence
        self.setWindowTitle("Edit entry" if occurrence else "New entry")
        self.setMinimumWidth(500)
        default_kind = "Homework" if host.event_filter.currentText() == "School" else "One-time"
        entry = occurrence.event if occurrence else CalendarEntry("", day, day, default_kind)
        self.entry = entry
        form = QFormLayout(self)
        self.form = form
        self.title = QLineEdit(entry.title)
        self.title.setPlaceholderText("Event title")
        self.kind = QComboBox()
        for key, (group, name, _, _) in CATEGORIES.items():
            self.kind.addItem(f"{group} / {name}", key)
            self.kind.setItemData(self.kind.count() - 1, QBrush(QColor(CATEGORIES[key][2])), Qt.ItemDataRole.ForegroundRole)
        self.kind.setItemDelegate(EventTypeDelegate(self.kind))
        self.kind.setCurrentIndex(self.kind.findData(entry.kind))
        self.urgency = QComboBox()
        self.urgency.setAccessibleName("Event day group")
        for key, _, description in DAY_GROUPS:
            if key != "life":
                self.urgency.addItem(description, key)
        # Keep a formerly saved School bottom-group value until explicitly reassigned.
        self.urgency.setPlaceholderText("Previously saved bottom group")
        self.urgency.setCurrentIndex(self.urgency.findData(entry.urgency))
        self.life_group_hint = label("Life events are placed in the bottom group automatically.", True)
        self.previous_kind = entry.kind
        self.kind.setEnabled(not (occurrence and entry.recurring))
        self.start = date_edit(occurrence.day if occurrence and entry.recurring else entry.start)
        self.end = date_edit(entry.end)
        self.start_label = label("Date")
        self.end_label = label("Through")
        self.timed = QCheckBox("Include a time")
        value = occurrence.time if occurrence else entry.time
        self.timed.setChecked(bool(value))
        self.time = QTimeEdit(QTime.fromString(value, "HH:mm") if value else QTime(9, 0))
        self.time.setDisplayFormat("h:mm AP")
        self.time.setEnabled(bool(value))
        self.timed.toggled.connect(self.time.setEnabled)
        form.addRow("Title", self.title)
        form.addRow("Event type", self.kind)
        form.addRow("Day group", self.urgency)
        form.addRow(self.life_group_hint)
        form.addRow(self.start_label, self.start)
        form.addRow(self.end_label, self.end)
        form.addRow(self.timed, self.time)
        self.scope = QComboBox()
        self.scope.addItems(["Only this occurrence", "Entire series"])
        self.hint = label("", True)
        form.addRow(self.hint)
        if occurrence and entry.recurring:
            form.addRow("Time change applies to", self.scope)
        self.error = label("")
        self.error.hide()
        form.addRow(self.error)
        if occurrence:
            if entry.recurring:
                form.addRow(button("Delete this occurrence", lambda: self.delete(False)))
                form.addRow(button("Delete entire series…", lambda: self.delete(True)))
            else:
                form.addRow(button("Delete entry…", lambda: self.delete(False)))
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(self.save)
        controls.rejected.connect(self.reject)
        form.addRow(controls)
        self.kind.currentIndexChanged.connect(self.update_fields)
        self.start.dateChanged.connect(self.update_fields)
        self.update_fields()

    def update_fields(self):
        kind = self.kind.currentData()
        color = CATEGORIES[kind][2]
        self.kind.setStyleSheet(f"QComboBox {{ color: {color}; }}")
        if kind != self.previous_kind:
            if CATEGORIES[kind][0] != "Life" and (self.urgency.currentIndex() < 0 or self.urgency.currentData() == default_urgency(self.previous_kind)):
                self.urgency.setCurrentIndex(self.urgency.findData(default_urgency(kind)))
            self.previous_kind = kind
        life = CATEGORIES[kind][0] == "Life"
        self.form.setRowVisible(self.urgency, not life)
        self.form.setRowVisible(self.life_group_hint, life)
        ranged = kind == "Multi-day"
        self.form.setRowVisible(self.end, ranged)
        if not ranged:
            self.end.setDate(self.start.date())
        self.start_label.setText("Date" if kind == "ExamProject" else "Due date" if kind == "Homework"
                                 else "Planned work day" if kind == "To-do" else "Occurrence date" if self.occurrence and self.entry.recurring else "Start date" if ranged else "Date")
        self.end_label.setText("Through")
        if self.occurrence and self.entry.recurring:
            text = "Title changes apply to the series. Moving this date affects only this occurrence. Category and color remain fixed."
        elif kind == "ExamProject":
            text = "Single-date red entry. Create separate entries for an exam’s opening and closing dates."
        elif kind == "Multi-day":
            text = "Shown in gray on every date in the inclusive range."
        elif CATEGORIES[kind][3]:
            text = "Repeats from this start date. Monthly entries skip months without this day number."
        elif kind == "To-do":
            text = "Brown calendar entry. This date is its planned work day, not a due date."
        else:
            text = ""
        self.hint.setText(text)
        self.form.setRowVisible(self.hint, bool(text))

    def candidate(self):
        entry = deepcopy(self.entry)
        entry.title = self.title.text().strip()
        entry.urgency = "life" if CATEGORIES[self.kind.currentData()][0] == "Life" else (self.urgency.currentData() or entry.urgency)
        time = self.time.time().toString("HH:mm") if self.timed.isChecked() else ""
        if self.occurrence and entry.recurring:
            original = self.occurrence.original
            day = self.start.date().toPython()
            if day != self.occurrence.day:
                override = entry.overrides.setdefault(original, OccurrenceOverride(self.occurrence.day))
                override.day = day
            if time != self.occurrence.time:
                if self.scope.currentIndex() == 1:
                    entry.time = time
                    for override in entry.overrides.values():
                        override.time = None
                else:
                    override = entry.overrides.setdefault(original, OccurrenceOverride(self.occurrence.day))
                    override.time = time
        else:
            entry.kind = self.kind.currentData()
            entry.start = self.start.date().toPython()
            entry.end = self.end.date().toPython() if entry.kind == "Multi-day" else entry.start
            entry.time = time
        return entry

    def save(self):
        candidate = self.candidate()
        try:
            self.host.store.validate(candidate)
        except ValueError as exc:
            self.error.setText(str(exc))
            self.error.show()
            return
        if self.host.save_entry(candidate):
            self.accept()

    def delete(self, whole_series):
        if self.host.delete_occurrence(self.occurrence, whole_series):
            self.reject()


class DayEntries(QDialog):
    def __init__(self, host, day):
        super().__init__(host)
        self.host, self.day = host, day
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(day.strftime("Entries • %A, %B %d"))
        self.resize(540, 480)
        layout = QVBoxLayout(self)
        layout.addWidget(label(day.strftime("%A, %B %d, %Y")))
        body = QWidget()
        self.rows = QVBoxLayout(body)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)
        layout.addWidget(button("+ New entry for this date", lambda: host.open_day(day)))
        layout.addWidget(button("Close", self.close))
        self.render()

    def render(self):
        while self.rows.count():
            item = self.rows.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        occurrences = self.host.session.occurrences_on(self.day, self.host.event_filter.currentText())
        add_event_rows(self.host, self.rows, occurrences)
        if not occurrences:
            self.rows.addWidget(label("No entries for this date and filter. Add your first entry below.", True))
        self.rows.addStretch()


class CalendarWindow(QMainWindow):
    date_action_hint = "Create a new entry with this date preselected"
    event_groups = DAY_GROUPS

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.session = CalendarData(store.list_entries())
        self.anchor = date.today()
        self.selected_day = self.anchor
        self.today = self.anchor
        self.day_dialogs = []
        self.setWindowTitle("LifeDashboard • Calendar prototype")
        self.resize(1360, 850)
        self.setMinimumSize(1050, 680)
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(14)
        heading = label("Calendar")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        toolbar = QHBoxLayout()
        toolbar.addWidget(button("‹ Previous", lambda: self.move_calendar(-1)))
        toolbar.addWidget(button("Today", self.calendar_today))
        toolbar.addWidget(button("Next ›", lambda: self.move_calendar(1)))
        toolbar.addWidget(button("Reload", self.reload_calendar))
        self.view_mode = QComboBox()
        self.view_mode.addItems(["Week", "Month"])
        self.view_mode.setAccessibleName("Calendar view")
        toolbar.addWidget(self.view_mode)
        self.event_filter = QComboBox()
        self.event_filter.addItems(["All", "School", "Life"])
        self.event_filter.setAccessibleName("Event group filter")
        toolbar.addWidget(self.event_filter)
        toolbar.addStretch()
        toolbar.addWidget(button("View date…", self.view_date))
        toolbar.addWidget(button("+ New entry", lambda: self.open_day(self.selected_day)))
        layout.addLayout(toolbar)
        self.calendar_heading = label("")
        layout.addWidget(self.calendar_heading)
        self.calendar_board = CalendarBoard(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.calendar_board)
        layout.addWidget(scroll, 1)
        layout.addWidget(label("Click a date to add; click an event to edit; drag to move.", True))
        footer = QHBoxLayout()
        self.save_status = label("Saved locally", True)
        self.save_status.setToolTip(str(store.path))
        footer.addWidget(self.save_status, 1)
        footer.addWidget(button("Database location", lambda: QMessageBox.information(self, "Local calendar database", str(self.store.path))))
        layout.addLayout(footer)
        self.view_mode.currentTextChanged.connect(self.render_calendar)
        self.event_filter.currentTextChanged.connect(self.render_calendar)
        self.render_calendar()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check_day)
        self.timer.start(60_000)

    def render_calendar(self):
        month = self.view_mode.currentText() == "Month"
        start, end = self.calendar_board.render(self.anchor, month, self.event_filter.currentText())
        self.calendar_heading.setText(f"{self.anchor:%B %Y}" if month else f"{start:%b %d} – {end:%b %d, %Y}")
        for dialog in self.day_dialogs:
            dialog.render()

    def reload_calendar(self):
        try:
            entries = self.store.list_entries()
        except (sqlite3.Error, StoreError, OSError, ValueError, KeyError) as exc:
            self.show_error(exc)
            return False
        self.session = CalendarData(entries)
        self.render_calendar()
        self.save_status.setText("Loaded saved calendar")
        return True

    def show_error(self, error):
        self.save_status.setText("Calendar error • see details; stored data was not reset")
        QMessageBox.critical(self, "Calendar data error", str(error) + "\n\nThe database has not been reset or replaced with an empty calendar.")

    def write(self, action):
        try:
            action()
        except (sqlite3.Error, StoreError, OSError, ValueError) as exc:
            self.show_error(exc)
            return False
        if self.reload_calendar():
            self.save_status.setText("Saved locally")
        return True

    def save_entry(self, entry):
        return self.write(lambda: self.store.save(entry))

    def open_day(self, day):
        self.selected_day = day
        EntryEditor(self, day).exec()

    def open_event_day(self, day):
        self.selected_day = day
        for dialog in self.day_dialogs:
            if dialog.day == day:
                dialog.raise_()
                dialog.activateWindow()
                return
        dialog = DayEntries(self, day)
        self.day_dialogs.append(dialog)
        dialog.finished.connect(lambda: self.day_dialogs.remove(dialog))
        dialog.show()

    def view_date(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("View entries for date")
        form = QFormLayout(dialog)
        picker = date_edit(self.selected_day)
        form.addRow("Date", picker)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(dialog.accept)
        controls.rejected.connect(dialog.reject)
        form.addRow(controls)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.open_event_day(picker.date().toPython())

    def edit_event(self, occurrence):
        EntryEditor(self, occurrence.day, occurrence).exec()

    def delete_occurrence(self, occurrence, whole_series=False, confirm=True):
        if confirm:
            prompt = "Delete this entire recurring series, including moved occurrences?" if whole_series else "Delete this occurrence?" if occurrence.event.recurring else "Delete this entry?"
            if QMessageBox.question(self, "Delete calendar entry", prompt) != QMessageBox.StandardButton.Yes:
                return False
        if occurrence.event.recurring and not whole_series:
            entry = deepcopy(occurrence.event)
            entry.excluded.add(occurrence.original)
            entry.overrides.pop(occurrence.original, None)
            return self.save_entry(entry)
        return self.write(lambda: self.store.delete(occurrence.event))

    def complete_event(self, occurrence):
        # Defer rebuilding rows until Qt finishes handling the checkbox signal.
        if occurrence.event.recurring:
            QTimer.singleShot(0, lambda: self.delete_occurrence(occurrence, confirm=False))
        else:QTimer.singleShot(0,lambda:self.write(lambda:self.store.complete(occurrence.event)))

    def move_event(self, occurrence, target):
        if target == occurrence.day:
            return
        entry = deepcopy(occurrence.event)
        if entry.recurring:
            override = entry.overrides.setdefault(occurrence.original, OccurrenceOverride(occurrence.day))
            override.day = target
        else:
            shift = target - occurrence.day
            entry.start += shift
            entry.end += shift
        QTimer.singleShot(0, lambda: self.save_entry(entry))

    def move_calendar(self, delta):
        if self.view_mode.currentText() == "Week":
            self.anchor += timedelta(days=7 * delta)
        else:
            index = self.anchor.year * 12 + self.anchor.month - 1 + delta
            year, month = divmod(index, 12)
            self.anchor = date(year, month + 1, 1)
        self.selected_day = self.anchor
        self.render_calendar()

    def calendar_today(self):
        self.anchor = self.selected_day = date.today()
        self.render_calendar()

    def check_day(self):
        if date.today() != self.today:
            self.today = date.today()
            self.render_calendar()

    def closeEvent(self, event):
        for dialog in list(self.day_dialogs):
            dialog.close()
        super().closeEvent(event)


def main():
    parser = argparse.ArgumentParser(description="LifeDashboard Calendar-only SQLite prototype")
    parser.add_argument("--print-db-path", action="store_true", help="Show the stable database path without opening or creating it")
    args = parser.parse_args()
    if args.print_db_path:
        print(database_path())
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName("LifeDashboard Calendar")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    font = QFont("monospace", 11)
    font.setStyleHint(QFont.StyleHint.Monospace)
    app.setFont(font)
    store = None
    try:
        store = CalendarStore()
        window = CalendarWindow(store)
    except (sqlite3.Error, StoreError, OSError, ValueError, KeyError) as exc:
        if store is not None:
            store.close()
        QMessageBox.critical(None, "Could not open calendar", f"{exc}\n\nDatabase: {database_path()}\nThe app will not replace this file with an empty database.")
        return 1
    try:
        window.show()
        return app.exec()
    finally:
        store.close()


if __name__ == "__main__":
    sys.exit(main())
