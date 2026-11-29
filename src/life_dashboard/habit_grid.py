"""Read-only habit-by-day statistics with labels as well as colors."""
from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QHeaderView, QTableWidget, QTableWidgetItem

from .state import days_between

STATUS = {
    "completed": ("✓", "Completed", "#173f29", "#9bffc0"),
    "missed": ("×", "Missed scheduled day", "#45252a", "#ffb8ba"),
    "not_scheduled": ("—", "Not scheduled", "#191d1a", "#a7b6ac"),
    "pending": ("○", "Pending (today or future)", "#303526", "#e2e9a3"),
}


class HabitGrid(QTableWidget):
    def __init__(self):
        super().__init__()
        self.setAccessibleName("Habit completion by day")
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.horizontalHeader().setDefaultSectionSize(56)
        self.verticalHeader().setFixedWidth(200)
        self.verticalHeader().setDefaultSectionSize(44)
        self.setMinimumHeight(180)
        self.setMaximumHeight(440)
        self.setStyleSheet("QHeaderView::section { background: #16211a; border: 1px solid #29372e; padding: 5px; }")

    def render(self, session, start, end, today=None):
        today = today or date.today()
        days = days_between(start, end)
        self.setRowCount(len(session.habits))
        self.setColumnCount(len(days))
        self.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch if len(days) == 7 else QHeaderView.ResizeMode.Fixed)
        self.setHorizontalHeaderLabels([day.strftime("%a\n%d") for day in days])
        self.setVerticalHeaderLabels([habit.name for habit in session.habits])
        for row, habit in enumerate(session.habits):
            self.verticalHeaderItem(row).setToolTip(habit.name)
            for column, day in enumerate(days):
                status = session.habit_status(habit, day, today)
                symbol, description, background, foreground = STATUS[status]
                item = QTableWidgetItem(symbol)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setBackground(QColor(background))
                item.setForeground(QColor(foreground))
                value = session.habit_value(habit, day)
                details = f"{habit.name} • {day:%a %b %d, %Y}: {description}"
                if status != "not_scheduled":
                    unit = "minutes credited" if habit.id == "study" else habit.unit
                    details += f"\n{value:g} / {habit.goal:g} {unit}"
                item.setToolTip(details)
                item.setData(Qt.ItemDataRole.AccessibleTextRole, details)
                item.setData(Qt.ItemDataRole.UserRole, status)
                self.setItem(row, column, item)
        self.setMinimumHeight(min(440, 88 + 44 * len(session.habits)))
