"""Persistent custom-habit definitions and selected-date logging controls."""
import sqlite3
from .calendar_store import StoreError
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QGroupBox, QHBoxLayout, QLineEdit, QMessageBox, QVBoxLayout, QWidget,
)
from .calendar_app import button, label
from .habit_store import BUILTIN_HABITS, MAX_HABITS


class HabitEditor(QDialog):
    def __init__(self, manager, habit=None):
        super().__init__(manager)
        self.manager, self.habit = manager, habit
        self.setWindowTitle('Edit habit' if habit else 'Add Habit')
        self.setMinimumWidth(460)
        form = QFormLayout(self)
        self.form = form
        self.name = QLineEdit(habit.name if habit else '')
        self.name.setAccessibleName('Habit name')
        self.kind = QComboBox()
        self.kind.addItem('Done / not done', 'check')
        self.kind.addItem('Daily quantity', 'quantity')
        self.kind.setCurrentIndex(self.kind.findData(habit.kind) if habit else 0)
        self.kind.setEnabled(habit is None)
        self.goal = QDoubleSpinBox()
        self.goal.setRange(.01, 1_000_000_000)
        self.goal.setValue(habit.goal if habit else 1)
        self.unit = QLineEdit(habit.unit if habit else '')
        self.unit.setPlaceholderText('e.g. pages, minutes, repetitions')
        form.addRow('Name', self.name)
        form.addRow('Tracking', self.kind)
        form.addRow('Daily goal', self.goal)
        form.addRow('Unit', self.unit)
        if habit:
            form.addRow(label('Tracking type stays fixed to preserve existing logs. Goal/unit edits apply to the displayed goal; historical values remain unchanged.', True))
        self.kind.currentIndexChanged.connect(self.update_fields)
        self.update_fields()
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(self.save)
        controls.rejected.connect(self.reject)
        form.addRow(controls)

    def update_fields(self):
        quantity = self.kind.currentData() == 'quantity'
        self.form.setRowVisible(self.goal, quantity)
        self.form.setRowVisible(self.unit, quantity)

    def save(self):
        kind = self.kind.currentData()
        goal = self.goal.value() if kind == 'quantity' else 1
        unit = self.unit.text() if kind == 'quantity' else ''
        if self.habit:
            action = lambda: self.manager.host.store.update_habit(self.habit, self.name.text(), goal, unit)
        else:
            action = lambda: self.manager.host.store.add_habit(self.name.text(), kind, goal, unit)
        if self.manager.host.perform_habit(action):
            self.accept()


class HabitManagement(QWidget):
    def __init__(self, host, selected_day):
        super().__init__()
        self.host, self.selected_day = host, selected_day
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        toolbar = QHBoxLayout()
        self.count = label('')
        toolbar.addWidget(self.count, 1)
        self.add_button = button('+ Add Habit', lambda: HabitEditor(self).exec())
        toolbar.addWidget(self.add_button)
        layout.addLayout(toolbar)
        self.limit_message = label('', True)
        layout.addWidget(self.limit_message)
        self.show_archived = QCheckBox('Show archived habits (logs retained)')
        self.show_archived.toggled.connect(self.refresh_safely)
        layout.addWidget(self.show_archived)
        self.rows = QVBoxLayout()
        layout.addLayout(self.rows)

    def refresh_safely(self):
        try:
            self.refresh()
        except (sqlite3.Error, StoreError, ValueError, KeyError, OSError) as exc:
            self.host.show_error(exc)

    def archive(self, habit):
        if QMessageBox.question(self, 'Archive habit', f'Archive “{habit.name}”? Its logs are retained and you can restore it later.') == QMessageBox.StandardButton.Yes:
            self.host.perform_habit(lambda: self.host.store.archive_habit(habit))

    def save_check(self, habit, day, checked, checkbox, previous):
        if not self.host.perform_habit(lambda: self.host.store.set_habit_value(habit, day, float(checked))):
            checkbox.blockSignals(True)
            checkbox.setChecked(bool(previous))
            checkbox.blockSignals(False)

    def refresh(self):
        active = self.host.store.list_habits()
        habits = self.host.store.list_habits(include_archived=self.show_archived.isChecked())
        self.count.setText(f'{len(active)} of {MAX_HABITS} habits in use')
        self.add_button.setEnabled(len(active) < MAX_HABITS)
        self.limit_message.setText('All 20 slots are in use. Archive a custom habit to add another.' if len(active) >= MAX_HABITS
                                   else 'Study Time and Scripture Study use two slots. Add a daily check-in or quantity habit below.')
        while self.rows.count():
            item = self.rows.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        custom = [h for h in habits if h.id not in BUILTIN_HABITS]
        day = self.selected_day()
        for habit in custom:
            value = self.host.store.habit_value(habit, day)
            box = QGroupBox(habit.name + (' • archived' if habit.archived else ''))
            box.setProperty('habit_id', habit.id)
            content = QVBoxLayout(box)
            title_row = QHBoxLayout()
            title_row.addWidget(label(f'Values for {day:%b %d, %Y}'), 1)
            if habit.archived:
                restore = button('Restore', lambda checked=False, h=habit: self.host.perform_habit(lambda: self.host.store.archive_habit(h, False)))
                restore.setEnabled(len(active) < MAX_HABITS)
                restore.setToolTip('Free a habit slot before restoring.' if len(active) >= MAX_HABITS else 'Restore this habit and its saved logs')
                title_row.addWidget(restore)
            else:
                title_row.addWidget(button('Edit', lambda checked=False, h=habit: HabitEditor(self, h).exec()))
                title_row.addWidget(button('Archive', lambda checked=False, h=habit: self.archive(h)))
            content.addLayout(title_row)
            if habit.kind == 'check':
                check = QCheckBox('Completed on this date')
                check.setAccessibleName(f'{habit.name}: completed on {day.isoformat()}')
                check.setChecked(bool(value))
                check.setEnabled(not habit.archived)
                check.toggled.connect(lambda checked, h=habit, d=day, c=check, old=value: self.save_check(h, d, checked, c, old))
                content.addWidget(check)
            else:
                row = QHBoxLayout()
                row.addWidget(label(f'Daily goal: {habit.goal:g} {habit.unit}'), 1)
                amount = QDoubleSpinBox()
                amount.setRange(0, 1_000_000_000)
                amount.setValue(value)
                amount.setSuffix(f' {habit.unit}' if habit.unit else '')
                amount.setAccessibleName(f'{habit.name}: total for {day.isoformat()}')
                amount.setEnabled(not habit.archived)
                row.addWidget(amount)
                save = button('Save total', lambda checked=False, h=habit, d=day, a=amount: self.host.perform_habit(lambda: self.host.store.set_habit_value(h, d, a.value())))
                save.setEnabled(not habit.archived)
                row.addWidget(save)
                content.addLayout(row)
            self.rows.addWidget(box)
        if not custom:
            self.rows.addWidget(label('No custom habits yet. The two built-in habits are logged above.', True))
