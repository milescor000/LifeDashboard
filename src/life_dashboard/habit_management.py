"""Monthly habit grid with fixed headers and persistent inline entries."""
import calendar
from datetime import date, timedelta
import sqlite3

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QHBoxLayout, QHeaderView, QLineEdit, QMessageBox,
    QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)
from .calendar_app import button, label
from .calendar_store import StoreError
from .habit_store import MAX_HABITS
from .study_widget import StudyWidget

ERRORS = (sqlite3.Error, StoreError, ValueError, KeyError, OSError)


class HabitEditor(QDialog):
    def __init__(self, manager, habit=None):
        super().__init__(manager)
        self.manager, self.habit = manager, habit
        self.setWindowTitle('Edit habit' if habit else 'Add Habit')
        self.setMinimumWidth(470)
        self.form = QFormLayout(self)
        self.name = QLineEdit(habit.name if habit else '')
        self.kind = QComboBox()
        self.kind.addItem('Done / not done', 'check')
        self.kind.addItem('Numeric', 'quantity')
        study = habit is not None and habit.id == 'study'
        self.kind.setCurrentIndex(1 if study else self.kind.findData(habit.kind) if habit else 0)
        self.kind.setEnabled(not study)
        self.goal = QDoubleSpinBox()
        self.goal.setDecimals(4)
        self.goal.setRange(.0001, 1_000_000_000)
        self.goal.setValue(8 if study else habit.goal if habit else 1)
        self.unit = QLineEdit('hours' if study else habit.unit if habit else '')
        self.unit.setPlaceholderText('e.g. hours, pages, repetitions')
        self.goal.setEnabled(not study)
        self.unit.setEnabled(not study)
        self.form.addRow('Name', self.name)
        self.form.addRow('Habit type', self.kind)
        self.form.addRow('Numeric goal', self.goal)
        self.form.addRow('Unit', self.unit)
        if habit:
            self.form.addRow(label('Past values and their recorded type/goal/unit are retained. An edited day uses the current definition.', True))
        if study:
            self.form.addRow(label('Study Time is linked to focus + logged breaks. Its numeric goal remains 8 credited hours.', True))
        self.kind.currentIndexChanged.connect(self.update_fields)
        self.update_fields()
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(self.save)
        controls.rejected.connect(self.reject)
        self.form.addRow(controls)

    def update_fields(self):
        numeric = self.kind.currentData() == 'quantity'
        self.form.setRowVisible(self.goal, numeric)
        self.form.setRowVisible(self.unit, numeric)

    def save(self):
        study = self.habit is not None and self.habit.id == 'study'
        kind = 'study' if study else self.kind.currentData()
        goal = 480 if study else self.goal.value() if kind == 'quantity' else 1
        unit = 'minutes' if study else self.unit.text() if kind == 'quantity' else ''
        if self.habit:
            action = lambda: self.manager.host.store.update_habit(self.habit, self.name.text(), goal, unit, kind=kind)
        else:
            action = lambda: self.manager.host.store.add_habit(self.name.text(), kind, goal, unit)
        if self.manager.host.perform_habit(action):
            self.accept()


class NumericDelegate(QStyledItemDelegate):
    def __init__(self, panel):
        super().__init__(panel.grid)
        self.panel = panel

    def createEditor(self, parent, option, index):
        editor = QDoubleSpinBox(parent)
        editor.setDecimals(4)
        editor.setRange(0, 1_000_000_000)
        editor.setSuffix(' ' + index.data(Qt.ItemDataRole.UserRole)['unit'])
        return editor

    def setEditorData(self, editor, index):
        editor.setValue(index.data(Qt.ItemDataRole.UserRole)['value'])
        editor.selectAll()

    def setModelData(self, editor, model, index):
        data = dict(index.data(Qt.ItemDataRole.UserRole))
        value = editor.value()
        # Commit after Qt closes the cell editor, before rebuilding its table.
        QTimer.singleShot(0, lambda: self.panel.save_numeric(data['habit'], data['day'], value))


class StudyDayDialog(QDialog):
    def __init__(self, host, day):
        super().__init__(host)
        self.setWindowTitle('Study Time • linked daily logs')
        self.setMinimumWidth(720)
        layout = QVBoxLayout(self)
        self.study = StudyWidget(host, lambda: day)
        self.study.refresh()
        layout.addWidget(self.study)
        layout.addWidget(button('Close', self.accept))


class MonthlyHabitsPanel(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.anchor = date.today().replace(day=1)
        self.observed_month = (self.anchor.year, self.anchor.month)
        self.habits, self.days = [], []
        self.records = {}
        self.reset_scroll = True
        self.study_dialogs = []
        layout = QVBoxLayout(self)
        title = label('Habits • monthly tracking')
        title.setObjectName('heading')
        layout.addWidget(title)
        controls = QHBoxLayout()
        controls.addWidget(button('‹ Previous month', lambda: self.move_month(-1)))
        controls.addWidget(button('Current month', self.current_month))
        controls.addWidget(button('Next month ›', lambda: self.move_month(1)))
        self.month_title = label('')
        controls.addWidget(self.month_title, 1)
        layout.addLayout(controls)
        toolbar = QHBoxLayout()
        self.count = label('')
        toolbar.addWidget(self.count, 1)
        self.add_button = button('+ Add Habit', lambda: HabitEditor(self).exec())
        self.edit_button = button('Edit selected habit', self.edit_selected)
        self.delete_button = button('Delete selected habit…', self.delete_selected)
        self.restore_button = button('Restore selected', self.restore_selected)
        for widget in (self.add_button, self.edit_button, self.delete_button, self.restore_button):
            toolbar.addWidget(widget)
        layout.addLayout(toolbar)
        self.limit_message = label('', True)
        layout.addWidget(self.limit_message)
        self.show_archived = QCheckBox('Include previously archived habits')
        self.show_archived.toggled.connect(self.refresh_safely)
        layout.addWidget(self.show_archived)
        layout.addWidget(label('Click a check-in cell to toggle it. Double-click a numeric cell to enter its total. Click Study Time to edit the linked focus/break logs.', True))
        self.grid = QTableWidget()
        self.grid.setAccessibleName('Habits by day of month')
        self.grid.setItemDelegate(NumericDelegate(self))
        self.grid.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.grid.horizontalHeader().setDefaultSectionSize(86)
        self.grid.verticalHeader().setFixedWidth(210)
        self.grid.verticalHeader().setDefaultSectionSize(58)
        self.grid.cellClicked.connect(self.cell_clicked)
        self.grid.itemSelectionChanged.connect(self.update_actions)
        self.grid.verticalHeader().sectionClicked.connect(lambda row: self.grid.setCurrentCell(row, 0))
        layout.addWidget(self.grid, 1)
        self.summary = label('', True)
        layout.addWidget(self.summary)
        layout.addWidget(label('✓ Recorded goal met   × Missed past goal   ○ Today: below goal   · Future   Blank: before tracking began. Hover for values and recorded goals.', True))

    def selected(self):
        row = self.grid.currentRow()
        return self.habits[row] if 0 <= row < len(self.habits) else None

    def update_actions(self):
        habit = self.selected()
        self.edit_button.setEnabled(habit is not None)
        self.delete_button.setEnabled(habit is not None and habit.id != 'study')
        self.delete_button.setToolTip('Study Time is required for Dashboard accounting.' if habit and habit.id == 'study' else 'Permanently delete this habit and all its logs after confirmation')
        self.restore_button.setVisible(habit is not None and habit.archived)

    def edit_selected(self):
        if self.selected():
            HabitEditor(self, self.selected()).exec()

    def delete_selected(self):
        habit = self.selected()
        if habit is None or habit.id == 'study':
            return
        if QMessageBox.question(self, 'Permanently delete habit', f'Delete “{habit.name}” and ALL its saved history? This cannot be undone in the app.', QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.host.perform_habit(lambda: self.host.store.delete_habit(habit), 'Deleted the habit and its history.')

    def restore_selected(self):
        if self.selected():
            self.host.perform_habit(lambda: self.host.store.archive_habit(self.selected(), False))

    def move_month(self, offset):
        index = self.anchor.year * 12 + self.anchor.month - 1 + offset
        year, month = divmod(index, 12)
        if not 1 <= year <= 9999:
            return
        self.anchor = date(year, month + 1, 1)
        self.reset_scroll = True
        self.refresh_safely()

    def current_month(self):
        self.anchor = date.today().replace(day=1)
        self.reset_scroll = True
        self.refresh_safely()

    def follow_month(self, today):
        current = (today.year, today.month)
        if current != self.observed_month:
            self.observed_month = current
            self.anchor = today.replace(day=1)
            self.reset_scroll = True

    def refresh_safely(self):
        try:
            self.refresh()
        except ERRORS as exc:
            self.host.show_error(exc)

    def open_study(self, day):
        dialog = StudyDayDialog(self.host, day)
        self.study_dialogs.append(dialog)
        try:
            dialog.exec()
        finally:
            self.study_dialogs.remove(dialog)
            dialog.deleteLater()

    def save_numeric(self, habit, day, value):
        self.host.perform_habit(lambda: self.host.store.set_habit_value(habit, day, value))

    def cell_clicked(self, row, column):
        habit, day = self.habits[row], self.days[column]
        if habit.archived or day < habit.created_on or day > date.today():
            return
        if habit.id == 'study':
            self.open_study(day)
        elif habit.kind == 'check':
            record = self.records.get((habit.id, day), {})
            met = record.get('value', 0) >= record.get('recorded_goal', habit.goal)
            self.host.perform_habit(lambda: self.host.store.set_habit_value(habit, day, float(not met)))

    def refresh(self):
        habits = self.host.store.list_habits(self.show_archived.isChecked())
        active = self.host.store.list_habits()
        end = self.anchor.replace(day=calendar.monthrange(self.anchor.year, self.anchor.month)[1])
        records = self.host.store.month_records(self.anchor, end)
        previous = self.selected()
        horizontal = 0 if self.reset_scroll else self.grid.horizontalScrollBar().value()
        vertical = self.grid.verticalScrollBar().value()
        self.habits, self.records = habits, records
        self.days = [self.anchor + timedelta(days=i) for i in range(end.day)]
        self.month_title.setText(self.anchor.strftime('%B %Y'))
        self.count.setText(f'{len(active)} of {MAX_HABITS} habits')
        self.add_button.setEnabled(len(active) < MAX_HABITS)
        self.limit_message.setText('All 20 slots are in use. Delete a habit to free a slot.' if len(active) >= MAX_HABITS else 'Study Time stays linked to Dashboard. Select a row to edit or delete other habits.')
        self.grid.blockSignals(True)
        self.grid.setRowCount(len(habits))
        self.grid.setColumnCount(len(self.days))
        self.grid.setHorizontalHeaderLabels([day.strftime('%a\n%d') for day in self.days])
        headers = []
        counts = {'met': 0, 'missed': 0, 'pending': 0}
        for row, habit in enumerate(habits):
            goal = '8 credited hours' if habit.id == 'study' else 'Done / not done' if habit.kind == 'check' else f'Goal: {habit.goal:g} {habit.unit}'
            headers.append(f'{habit.name}' + (' [archived]' if habit.archived else '') + f'\n{goal}')
            for column, day in enumerate(self.days):
                item = QTableWidgetItem()
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                record = records.get((habit.id, day), {})
                value = record.get('value', 0)
                recorded_goal = record.get('recorded_goal') or habit.goal
                recorded_kind = record.get('recorded_kind') or habit.kind
                unit = record.get('recorded_unit', habit.unit)
                item.setData(Qt.ItemDataRole.UserRole, {'habit': habit, 'day': day, 'value': value, 'unit': habit.unit})
                flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                if day < habit.created_on:
                    item.setToolTip(f'Not tracked before {habit.created_on:%b %d, %Y}')
                    item.setFlags(Qt.ItemFlag.NoItemFlags)
                elif day > date.today():
                    item.setText('·')
                    item.setForeground(QColor('#8a9b8f'))
                    item.setToolTip('Future date • not due yet')
                    item.setFlags(flags)
                else:
                    met = value >= recorded_goal
                    status = 'met' if met else 'missed' if day < date.today() else 'pending'
                    if not habit.archived:
                        counts[status] += 1
                    symbol = '✓' if met else '×' if status == 'missed' else '○'
                    shown = f'{value / 60:g} h' if habit.id == 'study' else f'{value:g}'
                    item.setText(f'{shown}\n{symbol}' if recorded_kind in ('study', 'quantity') else symbol)
                    item.setBackground(QColor('#173f29' if met else '#392326' if status == 'missed' else '#202d25'))
                    item.setForeground(QColor('#a8ffc6' if met else '#ffb9bd' if status == 'missed' else '#edf1ec'))
                    item.setToolTip(f'{habit.name} • {day:%b %d, %Y}\nSaved value: {value:g} {unit}\nRecorded goal: {recorded_goal:g} {unit}\nType: {recorded_kind}' + ('\nClick to edit linked study logs.' if habit.id == 'study' else ''))
                    item.setData(Qt.ItemDataRole.AccessibleTextRole, item.toolTip())
                    if habit.kind == 'quantity' and not habit.archived:
                        flags |= Qt.ItemFlag.ItemIsEditable
                    item.setFlags(flags)
                self.grid.setItem(row, column, item)
        self.grid.setVerticalHeaderLabels(headers)
        for row, habit in enumerate(habits):
            self.grid.verticalHeaderItem(row).setToolTip(headers[row])
        if previous:
            row = next((i for i,h in enumerate(habits) if h.id == previous.id), -1)
            if row >= 0:
                self.grid.setCurrentCell(row, max(0, min(self.grid.currentColumn(), len(self.days)-1)))
        self.grid.blockSignals(False)
        self.grid.horizontalScrollBar().setValue(horizontal)
        self.grid.verticalScrollBar().setValue(vertical)
        self.reset_scroll = False
        self.summary.setText(f"Completed: {counts['met']}   Missed scheduled days: {counts['missed']}   Pending today: {counts['pending']}")
        self.missed_count = counts['missed']
        self.update_actions()
        for dialog in self.study_dialogs:
            dialog.study.refresh()
