"""Monthly habit grid with fixed headers and persistent inline entries."""
import calendar
from datetime import date, timedelta
import sqlite3

from PySide6.QtCore import Qt, QTimer, QRect, QDate
from PySide6.QtGui import QColor, QFont, QFontMetrics
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox,
    QFormLayout, QHBoxLayout, QHeaderView, QLineEdit, QMessageBox,
    QMenu, QStyle, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)
from .calendar_app import button, label, date_edit
from .calendar_store import StoreError
from .habit_store import MAX_HABITS, goal_met
from .study_widget import StudyWidget
from .number_format import MeasurementEditor, measurement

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
        self.goal = MeasurementEditor()
        self.goal.setMinimum(0)
        self.goal.load(8 if study else habit.goal if habit else 1)
        self.unit = QLineEdit('hours' if study else habit.unit if habit else '')
        self.unit.setPlaceholderText('e.g. hours, pages, repetitions')
        self.goal.setEnabled(not study)
        self.unit.setEnabled(not study)
        self.form.addRow('Name', self.name)
        self.form.addRow('Habit type', self.kind)
        self.term = QComboBox()
        self.term.addItem('Long-term • white','long')
        self.term.addItem('Short-term • blue','short')
        self.term.setCurrentIndex(self.term.findData(habit.term) if habit else 0)
        self.form.addRow('Group',self.term)
        self.form.addRow('Numeric goal', self.goal)
        self.goal_mode = QComboBox()
        self.goal_mode.addItem('At least', 'min')
        self.goal_mode.addItem('At most', 'max')
        self.goal_mode.addItem('Within range', 'range')
        self.goal_max = MeasurementEditor()
        self.goal_max.setMinimum(0)
        if habit:
            self.goal_mode.setCurrentIndex(self.goal_mode.findData(habit.goal_mode))
            if habit.goal_max is not None:self.goal_max.load(habit.goal_max)
        self.form.addRow('Completion rule', self.goal_mode)
        self.form.addRow('Range maximum', self.goal_max)
        self.form.addRow('Unit', self.unit)
        self.effective=date_edit(date.today())
        self.effective.setToolTip('The target, type, and unit apply from this date forward.')
        if habit:
            self.effective.setMinimumDate(QDate(habit.created_on.year,habit.created_on.month,habit.created_on.day))
        self.form.addRow('Effective from',self.effective)
        self.form.setRowVisible(self.effective,habit is not None and not study)
        if habit and not study:
            self.effective.dateChanged.connect(self.load_target)
        self.kind.currentIndexChanged.connect(self.update_fields)
        self.goal_mode.currentIndexChanged.connect(self.update_fields)
        self.update_fields()
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(self.save)
        controls.rejected.connect(self.reject)
        self.form.addRow(controls)

    def load_target(self,value):
        if self.habit is None:return
        target=self.manager.host.store.target_for_day(self.habit,value.toPython())
        self.kind.setCurrentIndex(self.kind.findData(target['kind']))
        self.goal.load(target['goal']);self.unit.setText(target['unit'])
        self.goal_mode.setCurrentIndex(self.goal_mode.findData(target.get('goal_mode','min')))
        if target.get('goal_max') is not None:self.goal_max.load(target['goal_max'])

    def update_fields(self):
        numeric = self.kind.currentData() == 'quantity'
        self.form.setRowVisible(self.goal, numeric)
        self.form.setRowVisible(self.unit, numeric)
        self.form.setRowVisible(self.goal_mode, numeric)
        self.form.setRowVisible(self.goal_max, numeric and self.goal_mode.currentData()=='range')

    def save(self):
        study = self.habit is not None and self.habit.id == 'study'
        kind = 'study' if study else self.kind.currentData()
        goal = 480 if study else self.goal.precise_value() if kind == 'quantity' else 1
        unit = ('minutes' if study else self.unit.text() if kind == 'quantity' else
                '10-minute goal' if self.habit and self.habit.id=='scripture' else
                self.habit.unit if self.habit and self.habit.kind=='check' else '')
        if self.habit:
            mode=self.goal_mode.currentData() if kind=='quantity' else 'check'
            maximum=self.goal_max.precise_value() if kind=='quantity' and mode=='range' else None
            action = lambda: self.manager.host.store.update_habit(self.habit, self.name.text(), goal, unit, kind=kind,term=self.term.currentData(),effective_date=self.effective.date().toPython(),goal_mode=mode,goal_max=maximum)
        else:
            mode=self.goal_mode.currentData() if kind=='quantity' else 'check'
            maximum=self.goal_max.precise_value() if kind=='quantity' and mode=='range' else None
            action = lambda: self.manager.host.store.add_habit(self.name.text(), kind, goal, unit,term=self.term.currentData(),goal_mode=mode,goal_max=maximum)
        if self.manager.host.perform_habit(action):
            self.accept()


class NumericDelegate(QStyledItemDelegate):
    def __init__(self, panel):
        super().__init__(panel.grid)
        self.panel = panel

    def paint(self,painter,option,index):
        # Qt's standard item margins/elision lose decimals in narrow day cells.
        # Paint complete values/status ourselves, with no type text or ellipsis.
        painter.save()
        background=index.data(Qt.ItemDataRole.BackgroundRole)
        foreground=index.data(Qt.ItemDataRole.ForegroundRole)
        painter.fillRect(option.rect,background if background else QColor('#0e1611'))
        painter.setPen(foreground.color() if foreground else QColor('#f5f5f5'))
        lines=(index.data(Qt.ItemDataRole.DisplayRole) or '').split('\n')
        heights=([int(option.rect.height()*.62),option.rect.height()-int(option.rect.height()*.62)]
                 if len(lines)==2 else [option.rect.height()])
        y=option.rect.y()
        for number,text in enumerate(lines):
            height=heights[number]
            top=y
            y+=height
            if not text:
                continue
            font=QFont(option.font)
            font.setPixelSize(min(12,max(8,int(height)-3)))
            available=max(1,option.rect.width()-2)
            while font.pixelSize()>8 and QFontMetrics(font).horizontalAdvance(text)>available:
                font.setPixelSize(font.pixelSize()-1)
            painter.setFont(font)
            width=QFontMetrics(font).horizontalAdvance(text)
            rect=QRect(option.rect.x()+1,top,int(available),height)
            if width>available:
                painter.save()
                painter.translate(rect.x(),rect.y())
                painter.scale(available/width,1)
                painter.drawText(QRect(0,0,width,rect.height()),Qt.AlignmentFlag.AlignCenter,text)
                painter.restore()
            else:
                painter.drawText(rect,Qt.AlignmentFlag.AlignCenter,text)
        data=index.data(Qt.ItemDataRole.UserRole) or {}
        if data.get('status') == 'missed':
            painter.setPen(QColor('#ff5c67'))
            painter.drawRect(option.rect.adjusted(1,1,-2,-2))
        if option.state & (QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_HasFocus):
            painter.setPen(QColor('#8cf0ad'))
            painter.drawRect(option.rect.adjusted(0,0,-1,-1))
        painter.restore()

    def createEditor(self, parent, option, index):
        editor = MeasurementEditor(parent)
        editor.setMinimumWidth(110)
        editor.setSuffix(' ' + index.data(Qt.ItemDataRole.UserRole)['unit'])
        return editor

    def updateEditorGeometry(self,editor,option,index):
        rect = QRect(option.rect)
        rect.setWidth(max(110,rect.width()))
        rect.moveLeft(max(0,min(rect.x(),self.panel.grid.viewport().width()-rect.width())))
        editor.setGeometry(rect)

    def setEditorData(self, editor, index):
        editor.load(index.data(Qt.ItemDataRole.UserRole)['value'])
        editor.selectAll()

    def setModelData(self, editor, model, index):
        data = dict(index.data(Qt.ItemDataRole.UserRole))
        value = editor.precise_value()
        # Persist now; rebuild only after Qt finishes closing this editor.
        self.panel.save_numeric(data['habit'], data['day'], value)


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



class MonthGrid(QTableWidget):
    def __init__(self,panel):
        super().__init__()
        self.panel = panel

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.panel.fit_grid()


class HabitNames(QHeaderView):
    def __init__(self,panel):
        super().__init__(Qt.Orientation.Vertical,panel.grid)
        self.panel = panel
        self.setSectionsMovable(True)
        self.setSectionsClickable(True)
        self.setMinimumSectionSize(1)
        self.pending_move = None
        self.sectionMoved.connect(self.remember_move)

    def remember_move(self,logical,old,new):
        self.pending_move = (logical,old,new)

    def finish_move(self):
        if self.pending_move is not None:
            move,self.pending_move = self.pending_move,None
            self.panel.group_reordered(*move)

    def mouseReleaseEvent(self,event):
        super().mouseReleaseEvent(event)
        self.finish_move()

    def paintSection(self,painter,rect,index):
        if not 0 <= index < len(self.panel.habits):
            return
        habit = self.panel.habits[index]
        color = QColor('#ffffff' if habit.term=='long' else '#80bdff')
        painter.save()
        painter.fillRect(rect,QColor('#19251e' if habit.term=='long' else '#172638'))
        painter.setPen(color)
        painter.setFont(self.font())
        text = self.fontMetrics().elidedText(habit.name,Qt.TextElideMode.ElideRight,rect.width()-12)
        painter.drawText(rect.adjusted(6,0,-4,0),Qt.AlignmentFlag.AlignVCenter,text)
        if index==0 or self.panel.habits[index-1].term!=habit.term:
            painter.drawLine(rect.topLeft(),rect.topRight())
        selected=self.panel.selected()
        if selected and selected.id==habit.id:
            painter.setPen(QColor('#8cf0ad'))
            painter.drawRect(rect.adjusted(0,0,-1,-1))
        painter.restore()

class MonthlyHabitsPanel(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.anchor = date.today().replace(day=1)
        self.observed_month = (self.anchor.year, self.anchor.month)
        self.habits, self.days = [], []
        self.selected_header_id = None
        self.records = {}
        self.study_dialogs = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(4)
        title = label('Habits')
        title.setObjectName('heading')
        heading=QHBoxLayout()
        heading.addWidget(title,1)
        heading.addWidget(button('Database location',lambda:QMessageBox.information(self,'Habits database',str(self.host.store.path))))
        layout.addLayout(heading)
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
        for widget in (self.add_button, self.edit_button, self.delete_button):
            toolbar.addWidget(widget)
        toolbar.addWidget(button('Reset habit history…', self.reset_history))
        layout.addLayout(toolbar)
        self.limit_message = label('', True)
        layout.addWidget(self.limit_message)
        legend = QHBoxLayout()
        long_label = label('Long-term')
        long_label.setStyleSheet('color: white;')
        short_label = label('Short-term')
        short_label.setStyleSheet('color: #80bdff;')
        legend.addWidget(long_label)
        legend.addWidget(short_label)
        legend.addWidget(label('Click to check in; double-click amounts. Drag habit names within each group.',True),1)
        layout.addLayout(legend)
        self.grid = MonthGrid(self)
        self.grid.setVerticalHeader(HabitNames(self))
        self.grid.setStyleSheet('QTableWidget { gridline-color: #29372d; } QTableWidget::item { padding: 0px; } QHeaderView::section { padding: 1px; font-size: 10px; }')
        self.grid.setAccessibleName('Habits by day of month')
        self.grid.setItemDelegate(NumericDelegate(self))
        self.grid.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.grid.horizontalHeader().setMinimumSectionSize(1)
        self.grid.horizontalHeader().setFixedHeight(30)
        self.grid.verticalHeader().setFixedWidth(140)
        self.grid.verticalHeader().setMinimumSectionSize(1)
        self.grid.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.grid.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.grid.cellClicked.connect(self.cell_clicked)
        self.grid.itemSelectionChanged.connect(self.cell_selection_changed)
        self.grid.verticalHeader().sectionClicked.connect(self.select_habit_row)
        layout.addWidget(self.grid, 1)
        self.summary = label('', True)
        layout.addWidget(self.summary)
        layout.addWidget(label('✓ Met   × Failed / missed   ○ Pending   · Future   Blank: before creation', True))

    def select_habit_row(self,row):
        if not 0 <= row < len(self.habits):
            return
        # Management selection is independent of whether any day is editable.
        self.grid.blockSignals(True)
        self.grid.clearSelection()
        self.grid.setCurrentCell(-1,-1)
        self.grid.blockSignals(False)
        self.selected_header_id = self.habits[row].id
        self.update_actions()

    def cell_selection_changed(self):
        self.selected_header_id = None
        self.update_actions()

    def selected(self):
        if self.selected_header_id is not None:
            return next((habit for habit in self.habits if habit.id==self.selected_header_id),None)
        row = self.grid.currentRow()
        return self.habits[row] if 0 <= row < len(self.habits) else None

    def update_actions(self):
        habit = self.selected()
        self.grid.verticalHeader().viewport().update()
        self.edit_button.setEnabled(habit is not None)
        self.delete_button.setEnabled(habit is not None and habit.id != 'study')
        self.delete_button.setToolTip('Study Time is required for Dashboard accounting.' if habit and habit.id == 'study' else 'Permanently delete this habit and all its logs after confirmation')

    def edit_selected(self):
        if self.selected():
            HabitEditor(self, self.selected()).exec()

    def reset_history(self):
        answer = QMessageBox.question(
            self, 'Reset habit history',
            'Clear all habit records before today, including past focus and break periods? '
            'Tracking will restart today. Your habits, targets, and entries for today will be kept.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.host.perform_habit(self.host.store.reset_history, 'Habit history reset.')

    def delete_selected(self):
        habit = self.selected()
        if habit is None or habit.id == 'study':
            return
        if QMessageBox.question(self, 'Permanently delete habit', f'Delete “{habit.name}” and ALL its saved history? This cannot be undone in the app.', QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.host.perform_habit(lambda: self.host.store.delete_habit(habit), 'Deleted the habit and its history.')

    def fit_grid(self):
        if not hasattr(self,'grid') or not self.grid.rowCount():
            return
        rows = self.grid.rowCount()
        height = max(1,min(40,self.grid.viewport().height()//rows))
        header = self.grid.verticalHeader()
        header.blockSignals(True)
        for row in range(rows):
            self.grid.setRowHeight(row,height)
        header.blockSignals(False)
        font = self.grid.font()
        font.setPixelSize(10 if self.grid.columnWidth(0)<34 or height<30 else 12)
        self.grid.setFont(font)

    def group_reordered(self,logical,old,new):
        header = self.grid.verticalHeader()
        ordered = [self.habits[header.logicalIndex(i)] for i in range(len(self.habits))]
        if [h.term for h in ordered] != sorted((h.term for h in ordered),key=lambda term: 0 if term=='long' else 1):
            self.host.statusBar().showMessage('Move habits within their own long-term or short-term group.',6000)
            self.refresh_safely()
            return
        term = self.habits[logical].term
        if not self.host.perform_habit(lambda: self.host.store.reorder_habits(term,[h.id for h in ordered if h.term==term]),'Habit order saved locally.'):
            self.refresh_safely()

    def move_month(self, offset):
        index = self.anchor.year * 12 + self.anchor.month - 1 + offset
        year, month = divmod(index, 12)
        if not 1 <= year <= 9999:
            return
        self.anchor = date(year, month + 1, 1)
        self.refresh_safely()

    def current_month(self):
        self.anchor = date.today().replace(day=1)
        self.refresh_safely()

    def follow_month(self, today):
        current = (today.year, today.month)
        if current != self.observed_month:
            self.observed_month = current
            self.anchor = today.replace(day=1)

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
        self.host.perform_habit(lambda: self.host.store.set_habit_value(habit, day, value),defer_refresh=True)

    def cell_clicked(self, row, column):
        habit, day = self.habits[row], self.days[column]
        if day < habit.created_on or day not in (date.today(), date.today()-timedelta(days=1)):
            return
        if habit.id == 'study':
            self.open_study(day)
        elif self.targets[habit.id,day]['kind'] == 'check':
            record = self.records.get((habit.id, day), {})
            menu=QMenu(self)
            completed=menu.addAction('Completed')
            failed=menu.addAction('Failed')
            clear=menu.addAction('Clear entry')
            item=self.grid.item(row,column)
            completed.triggered.connect(lambda:self.host.perform_habit(lambda:self.host.store.set_habit_value(habit,day,1.0)))
            failed.triggered.connect(lambda:self.host.perform_habit(lambda:self.host.store.set_habit_value(habit,day,0.0)))
            clear.setEnabled(bool(record))
            clear.triggered.connect(lambda:self.host.perform_habit(lambda:self.host.store.clear_habit_value(habit,day)))
            menu.aboutToHide.connect(menu.deleteLater)
            self.active_check_menu=menu
            menu.popup(self.grid.viewport().mapToGlobal(self.grid.visualItemRect(item).center()))

    def refresh(self):
        habits = self.host.store.list_habits()
        active = self.host.store.list_habits()
        end = self.anchor.replace(day=calendar.monthrange(self.anchor.year, self.anchor.month)[1])
        records = self.host.store.month_records(self.anchor, end)
        self.targets=self.host.store.month_targets(self.anchor,end)
        previous = self.selected()
        self.habits, self.records = habits, records
        self.days = [self.anchor + timedelta(days=i) for i in range(end.day)]
        self.month_title.setText(self.anchor.strftime('%B %Y'))
        self.count.setText(f'{len(active)} of {MAX_HABITS} habits')
        self.add_button.setEnabled(len(active) < MAX_HABITS)
        self.limit_message.setText('All 20 slots are in use. Delete a habit to free a slot.' if len(active) >= MAX_HABITS else '')
        recovered = self.host.store.connection.execute('SELECT count(*) FROM legacy_habit_metadata WHERE was_archived=1').fetchone()[0]
        if recovered:
            self.limit_message.setText(self.limit_message.text()+f' Recovered {recovered} formerly archived habits with their history.')
        self.limit_message.setVisible(bool(self.limit_message.text()))
        self.grid.blockSignals(True)
        self.grid.setRowCount(len(habits))
        self.grid.setColumnCount(len(self.days))
        self.grid.setHorizontalHeaderLabels([day.strftime('%a\n%d') for day in self.days])
        headers = []
        counts = {'met': 0, 'missed': 0, 'pending': 0}
        for row, habit in enumerate(habits):
            goal = '8.00 credited hours' if habit.id == 'study' else habit.unit or 'Done / not done' if habit.kind == 'check' else f'Goal: {measurement(habit.goal)} {habit.unit}'
            headers.append(f'{habit.name}\n{goal}\n{habit.term}-term • drag within group')
            for column, day in enumerate(self.days):
                item = QTableWidgetItem()
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                record = records.get((habit.id, day), {})
                value = record.get('value', 0)
                target=self.targets[habit.id,day]
                recorded_goal=target['goal']
                recorded_kind=target['kind']
                unit=target['unit']
                item.setData(Qt.ItemDataRole.UserRole, {'habit': habit, 'day': day, 'value': value, 'unit': unit})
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
                    editable=day in (date.today(),date.today()-timedelta(days=1))
                    applied=({'kind':record.get('recorded_kind'),'goal':record.get('recorded_goal'),
                              'goal_mode':record.get('recorded_goal_mode'),'goal_max':record.get('recorded_goal_max')}
                             if 'recorded_goal' in record else target)
                    met = goal_met(value,applied) if record else False
                    failed_check = bool(record) and applied['kind'] == 'check'
                    status = 'met' if met else 'missed' if failed_check or not editable else 'pending'
                    counts[status] += 1
                    symbol = '✓' if met else '×' if status == 'missed' else '○'
                    shown = measurement(value/60 if habit.id=='study' else value)
                    item.setText(f'{shown}\n{symbol}' if recorded_kind in ('study', 'quantity') else symbol)
                    item.setBackground(QColor('#173f29' if met else '#392326' if status == 'missed' else '#202d25'))
                    item.setForeground(QColor('#a8ffc6' if met else '#ff5c67' if status == 'missed' else '#edf1ec'))
                    data=item.data(Qt.ItemDataRole.UserRole)
                    item.setData(Qt.ItemDataRole.UserRole,dict(data,status=status))
                    goal_text=(f'{measurement(recorded_goal)}–{measurement(target.get("goal_max"))}' if target.get('goal_mode')=='range' else f'{"≤ " if target.get("goal_mode")=="max" else "≥ "}{measurement(recorded_goal)}')
                    item.setToolTip(f'{habit.name} • {day:%b %d, %Y}\nSaved value: {measurement(value)} {unit}\nTarget: {goal_text} {unit}' + ('\nClick to edit linked study logs.' if habit.id == 'study' else ''))
                    item.setData(Qt.ItemDataRole.AccessibleTextRole, item.toolTip())
                    if recorded_kind == 'quantity' and editable:
                        flags |= Qt.ItemFlag.ItemIsEditable
                    item.setFlags(flags)
                self.grid.setItem(row, column, item)
        self.grid.verticalHeader().blockSignals(True)
        for visual in range(len(habits)):
            self.grid.verticalHeader().moveSection(self.grid.verticalHeader().visualIndex(visual),visual)
        self.grid.verticalHeader().blockSignals(False)
        self.grid.setVerticalHeaderLabels([h.name for h in habits])
        for row, habit in enumerate(habits):
            self.grid.verticalHeaderItem(row).setToolTip(headers[row])
        if previous:
            row = next((i for i,h in enumerate(habits) if h.id == previous.id), -1)
            if row >= 0:
                self.grid.setCurrentCell(row, max(0, min(self.grid.currentColumn(), len(self.days)-1)))
        self.grid.blockSignals(False)
        self.fit_grid()
        QTimer.singleShot(0,self.fit_grid)
        self.reset_scroll = False
        self.summary.setText(f"Completed: {measurement(counts['met'])}   Failed / missed: {measurement(counts['missed'])}   Pending editable days: {measurement(counts['pending'])}")
        self.missed_count = counts['missed']
        self.update_actions()
        for dialog in self.study_dialogs:
            dialog.study.refresh()
