"""A simple ordered list and a compact Dashboard preview."""
from datetime import date

from PySide6.QtCore import Qt,Signal
from PySide6.QtWidgets import (QAbstractItemView,QDialog,QDialogButtonBox,QHBoxLayout,
    QGroupBox,QInputDialog,QLineEdit,QListWidget,QListWidgetItem,QMessageBox,QSizePolicy,QVBoxLayout,QWidget)

from .calendar_app import button,date_edit,label


class PriorityList(QListWidget):
    reordered=Signal()
    def dropEvent(self,event):
        super().dropEvent(event);self.reordered.emit()


class ScheduleDialog(QDialog):
    def __init__(self,parent,task):
        super().__init__(parent);self.setWindowTitle('Schedule in Calendar');self.setMinimumWidth(360)
        layout=QVBoxLayout(self);title=label(task.title);title.setWordWrap(True);layout.addWidget(title)
        layout.addWidget(label('Choose the planned work day. The task stays linked in To-Do.'))
        self.day=date_edit(date.today());layout.addWidget(self.day)
        self.error=label('');self.error.setWordWrap(True);layout.addWidget(self.error)
        actions=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        actions.button(QDialogButtonBox.StandardButton.Save).setText('Schedule')
        actions.accepted.connect(self.accept);actions.rejected.connect(self.reject);layout.addWidget(actions)
        self.host=parent.host;self.task=task

    def accept(self):
        try:self.host.todo_store.transfer(self.task,self.day.date().toPython(),self.host.calendar_store)
        except self.host.errors as error:self.error.setText(str(error));return
        super().accept()


class SubtasksDialog(QDialog):
    def __init__(self, panel, task):
        super().__init__(panel)
        self.store = panel.store
        self.host = panel.host
        self.task = task
        self.setWindowTitle(f'Subtasks — {task.title}')
        self.resize(460, 360)
        layout = QVBoxLayout(self)
        add_row = QHBoxLayout()
        self.title = QLineEdit()
        self.title.setPlaceholderText('New subtask')
        self.title.returnPressed.connect(self.add)
        add_row.addWidget(self.title)
        add_row.addWidget(button('Add', self.add))
        layout.addLayout(add_row)
        self.list = QListWidget()
        self.list.itemChanged.connect(self.toggle)
        layout.addWidget(self.list)
        controls = QHBoxLayout()
        controls.addWidget(button('Rename', self.rename))
        controls.addWidget(button('Delete…', self.remove))
        controls.addStretch()
        controls.addWidget(button('Close', self.accept))
        layout.addLayout(controls)
        self.reload()

    def reload(self):
        self.list.blockSignals(True)
        try:
            self.list.clear()
            self.rows = self.store.subtasks(self.task.id)
            for row in self.rows:
                item = QListWidgetItem(row['title'])
                item.setCheckState(Qt.CheckState.Checked if row['completed'] else Qt.CheckState.Unchecked)
                self.list.addItem(item)
        finally:
            self.list.blockSignals(False)

    def save(self, action):
        try:
            action()
        except self.host.errors as error:
            self.host.show_error(error)
            self.reload()
            return False
        self.reload()
        return True

    def add(self):
        if self.save(lambda: self.store.add_subtask(self.task.id, self.title.text())):
            self.title.clear()
            self.title.setFocus()

    def toggle(self, item):
        row = self.rows[self.list.row(item)]
        checked = item.checkState() == Qt.CheckState.Checked
        self.save(lambda: self.store.change_subtask(row, completed=checked))

    def rename(self):
        index = self.list.currentRow()
        if index < 0:return
        row = self.rows[index]
        title, ok = QInputDialog.getText(self, 'Rename subtask', 'Name', text=row['title'])
        if ok:self.save(lambda: self.store.change_subtask(row, title=title))

    def remove(self):
        index = self.list.currentRow()
        if index < 0:return
        row = self.rows[index]
        if QMessageBox.question(self, 'Delete subtask', f'Delete “{row["title"]}”?',
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.save(lambda: self.store.change_subtask(row, delete=True))


class TodosPanel(QWidget):
    def __init__(self,host):
        super().__init__();self.host=host;self.tasks=[]
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(14)
        heading=QHBoxLayout();title=label('To-Do');title.setObjectName('heading');heading.addWidget(title,1)
        heading.addWidget(button('Database path',lambda:QMessageBox.information(self,'To-Do database',str(self.store.path))))
        layout.addLayout(heading)
        add=QHBoxLayout();self.title=QLineEdit();self.title.setPlaceholderText('Add a task…');self.title.setAccessibleName('New task')
        add.addWidget(self.title,1);self.add_button=button('Add task',self.add);add.addWidget(self.add_button);layout.addLayout(add)
        self.title.returnPressed.connect(self.add)
        description=QHBoxLayout();description.addWidget(label('Highest priority first • drag tasks or use the arrows.'),1)
        description.addWidget(button('Reload',self.refresh));layout.addLayout(description)
        self.list=PriorityList();self.list.setAccessibleName('Tasks in priority order');self.list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.list.setStyleSheet('QListWidget::indicator {width: 18px; height: 18px; border: 1px solid #b7c6bc; background: #131a16;} '
            'QListWidget::indicator:checked {background: #8cf0ad; border-color: #8cf0ad;}')
        self.list.reordered.connect(self.persist_order);self.list.itemChanged.connect(self.complete)
        self.list.itemDoubleClicked.connect(lambda *_:self.edit());layout.addWidget(self.list,1)
        self.empty=label('');layout.addWidget(self.empty)
        controls=QHBoxLayout();self.up=button('↑ Higher',lambda:self.move(-1));self.down=button('↓ Lower',lambda:self.move(1))
        self.edit_button=button('Edit',self.edit);self.delete_button=button('Delete…',self.delete)
        self.schedule_button=button('Schedule in Calendar…',self.schedule)
        for control in (self.up,self.down,self.edit_button,self.delete_button):controls.addWidget(control)
        self.subtask_button = button('Subtasks…', self.open_subtasks)
        controls.addWidget(self.subtask_button)
        controls.addStretch();controls.addWidget(self.schedule_button);layout.addLayout(controls)
        self.list.currentRowChanged.connect(self.update_controls);self.refresh()

    @property
    def store(self):return self.host.todo_store

    def selected(self):
        item=self.list.currentItem()
        return next((task for task in self.tasks if task.id==item.data(Qt.ItemDataRole.UserRole)),None) if item else None

    def refresh(self,*args):
        selected=self.selected();self.tasks=self.store.list_tasks()
        self.list.blockSignals(True)
        try:
            self.list.clear()
            for task in self.tasks:
                item=QListWidgetItem(task.title);item.setData(Qt.ItemDataRole.UserRole,task.id)
                item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if task.completed else Qt.CheckState.Unchecked)
                self.list.addItem(item)
                if task.calendar_event_id:item.setToolTip('Linked to Calendar. Completion from either location deletes both. Schedule again to change its date.')
                if selected and selected.id==task.id:self.list.setCurrentItem(item)
        finally:self.list.blockSignals(False)
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.empty.setText('No tasks yet. Add a task above.' if not self.tasks else '')
        self.update_controls()

    def changed(self):
        self.refresh();self.host.todo_changed()

    def perform(self,action):
        try:action()
        except self.host.errors as error:self.host.show_error(error);return False
        self.changed();return True

    def add(self):
        if self.perform(lambda:self.store.add(self.title.text())):self.title.clear();self.title.setFocus()

    def edit(self):
        task=self.selected()
        if not task:return
        title,accepted=QInputDialog.getText(self,'Edit task','Task',text=task.title)
        if accepted:self.perform(lambda:self.store.update(task,title=title))

    def delete(self):
        task=self.selected()
        if task and QMessageBox.question(self,'Delete task',f'Delete {task.title}'+(' and its linked Calendar entry?' if task.calendar_event_id else '?'),QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:self.perform(lambda:self.store.delete(task))

    def complete(self,item):
        task=next(task for task in self.tasks if task.id==item.data(Qt.ItemDataRole.UserRole))
        if not self.perform(lambda:self.store.update(task,completed=item.checkState()==Qt.CheckState.Checked)):
            self.list.blockSignals(True);item.setCheckState(Qt.CheckState.Checked if task.completed else Qt.CheckState.Unchecked);self.list.blockSignals(False)

    def persist_order(self):
        selected=self.selected()
        ids=[self.list.item(row).data(Qt.ItemDataRole.UserRole) for row in range(self.list.count())]
        if not self.perform(lambda:self.store.reorder(self.tasks,ids)):self.refresh()
        if selected:
            for row in range(self.list.count()):
                if self.list.item(row).data(Qt.ItemDataRole.UserRole)==selected.id:self.list.setCurrentRow(row)

    def move(self,step):
        row=self.list.currentRow();target=row+step
        if not 0<=target<self.list.count():return
        item=self.list.takeItem(row);self.list.insertItem(target,item);self.list.setCurrentRow(target);self.persist_order()

    def open_subtasks(self):
        task = self.selected()
        if task:SubtasksDialog(self, task).exec()

    def schedule(self):
        task=self.selected()
        if task and not task.completed:
            if ScheduleDialog(self,task).exec()==QDialog.DialogCode.Accepted:
                self.host.calendar.reload_calendar();self.changed()

    def update_controls(self,*args):
        task=self.selected();row=self.list.currentRow();reorder=True
        self.up.setEnabled(bool(task) and reorder and row>0);self.down.setEnabled(bool(task) and reorder and row<self.list.count()-1)
        self.edit_button.setEnabled(task is not None);self.delete_button.setEnabled(task is not None)
        self.subtask_button.setEnabled(task is not None)
        self.schedule_button.setEnabled(task is not None and not task.completed)


class TodoPreview(QGroupBox):
    def __init__(self,host):
        super().__init__('To-Do');self.host=host
        layout=QHBoxLayout(self);layout.setContentsMargins(12,12,12,12);layout.setSpacing(18)
        controls=QVBoxLayout();controls.addWidget(button('Open To-Do',lambda:host.navigate_by_name('To-Do')))
        controls.addStretch();layout.addLayout(controls)
        self.text=label('');self.text.setTextFormat(Qt.TextFormat.PlainText)
        self.text.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred);layout.addWidget(self.text,1)
        self.tasks=[]

    def refresh(self):
        self.tasks=self.host.todo_store.list_tasks()[:5];self.render()

    def render(self):
        lines=[f'{index}. {task.title}' for index,task in enumerate(self.tasks,1)]
        self.text.setToolTip('\n'.join(lines))
        self.text.setText('\n'.join(self.text.fontMetrics().elidedText(line,Qt.TextElideMode.ElideRight,max(100,self.text.width())) for line in lines)
            or 'No active tasks. Add one in To-Do.')

    def resizeEvent(self,event):super().resizeEvent(event);self.render()
