"""Manual weekly grade entry, semester classes, and attainable-grade feedback."""
from datetime import timedelta
from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QFormLayout,QHBoxLayout,QHeaderView,QLineEdit,QMessageBox,QTableWidget,QTableWidgetItem,QVBoxLayout,QWidget

from .calendar_app import button,label
from .grades_store import parse_percent,percent,week_start


def input_text(value):return '' if value is None else f'{Decimal(value)/100:.2f}'


class ClassDialog(QDialog):
    def __init__(self,panel,course=None):
        super().__init__(panel);self.panel=panel;self.course=course;self.semester=panel.store.semester_id()
        self.setWindowTitle('Edit class' if course else 'Add class');self.setMinimumWidth(420)
        layout=QFormLayout(self);self.name=QLineEdit(course.name if course else '')
        self.a=QLineEdit(input_text(course.a_threshold) if course else '');self.a.setPlaceholderText('Required, e.g. 93')
        self.a_minus=QLineEdit(input_text(course.a_minus_threshold) if course else '');self.a_minus.setPlaceholderText('Required, e.g. 90')
        layout.addRow('Class',self.name);layout.addRow('A threshold (%)',self.a);layout.addRow('A− threshold (%)',self.a_minus)
        self.error=label('');self.error.setWordWrap(True);layout.addRow(self.error)
        actions=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(self.accept);actions.rejected.connect(self.reject);layout.addRow(actions)

    def accept(self):
        try:self.panel.store.save_class(self.name.text(),parse_percent(self.a.text(),True),parse_percent(self.a_minus.text(),True),self.course,self.semester)
        except self.panel.host.errors as error:self.error.setText(str(error));return
        super().accept()


class GradeDialog(QDialog):
    def __init__(self,panel,course):
        super().__init__(panel);self.panel=panel;self.course=course;self.day=panel.store.today()
        saved=panel.store.week(course.id,self.day);self.revision=saved['revision']
        self.setWindowTitle('Enter weekly grades');self.setMinimumWidth(420);layout=QFormLayout(self)
        layout.addRow(label(course.name));layout.addRow(label(f'Week of {week_start(self.day):%b %d, %Y}'))
        self.current=QLineEdit(input_text(saved['current_grade']));self.maximum=QLineEdit(input_text(saved['maximum_grade']))
        self.current.setPlaceholderText('Blank means not entered');self.maximum.setPlaceholderText('Blank means not entered')
        self.current.setToolTip('Extra credit above 100% is allowed. Use at most two decimal places.')
        self.maximum.setToolTip(self.current.toolTip())
        self.current_letter=label('');self.potential=label('')
        layout.addRow('Current grade (%)',self.current);layout.addRow('Current letter',self.current_letter)
        layout.addRow('Maximum possible (%)',self.maximum);layout.addRow('Maximum letter',self.potential)
        self.current.textChanged.connect(self.preview);self.maximum.textChanged.connect(self.preview);self.preview()
        self.error=label('');self.error.setWordWrap(True);layout.addRow(self.error)
        actions=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(self.accept);actions.rejected.connect(self.reject);layout.addRow(actions)

    def preview(self):
        for editor,preview in ((self.current,self.current_letter),(self.maximum,self.potential)):
            try:preview.setText(self.panel.store.potential(self.course,parse_percent(editor.text())))
            except ValueError as error:preview.setText(str(error))

    def accept(self):
        try:self.panel.store.save_week(self.course,self.day,parse_percent(self.current.text()),parse_percent(self.maximum.text()),self.revision)
        except self.panel.host.errors as error:self.error.setText(str(error));return
        super().accept()


class GradesPanel(QWidget):
    def __init__(self,host):
        super().__init__();self.host=host;self.courses=[]
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(14)
        header=QHBoxLayout();heading=label('Grades');heading.setObjectName('heading');header.addWidget(heading,1)
        header.addWidget(button('Database path',lambda:QMessageBox.information(self,'Grades database',str(self.store.path))))
        layout.addLayout(header)
        controls=QHBoxLayout();self.add_button=button('Add class',self.add_class);self.edit_button=button('Edit class',self.edit_class)
        self.enter_button=button('Enter grades',self.enter_grades);self.semester_button=button('New Semester',self.new_semester)
        for control in (self.add_button,self.edit_button,self.enter_button):controls.addWidget(control)
        controls.addStretch();controls.addWidget(self.semester_button);layout.addLayout(controls)
        self.week_label=label('');layout.addWidget(self.week_label)
        self.table=QTableWidget(0,4);self.table.setHorizontalHeaderLabels(['Class','Current grade','Change since last week','Maximum possible grade'])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers);self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows);self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table,1)
        self.empty=label('');layout.addWidget(self.empty)
        layout.addWidget(label('Double-click a grade to enter this week’s values. Sunday starts blank; prior weeks stay saved.\n'
            'Change uses last week only, in percentage points. “—” means no comparison. Classes remain until New Semester.',True))
        self.table.itemSelectionChanged.connect(self.selection_changed);self.table.cellDoubleClicked.connect(lambda row,column:self.edit_class() if column==0 else self.enter_grades())
        self.refresh()

    @property
    def store(self):return self.host.grades_store
    def selected(self):
        return self.courses[self.table.currentRow()] if 0<=self.table.currentRow()<len(self.courses) else None

    def refresh(self):
        selected=self.selected();self.courses=self.store.list_classes();today=self.store.today();start=week_start(today)
        self.week_label.setText(f'{start:%b %d} – {start+timedelta(days=6):%b %d, %Y} • Weeks reset on Sunday')
        self.table.setRowCount(len(self.courses))
        for row,course in enumerate(self.courses):
            saved=self.store.week(course.id,today);change=self.store.change(course,today)
            delta='—' if change is None else f'{Decimal(change)/100:+.2f} pp' if change else '0.00 pp'
            current=percent(saved['current_grade']);maximum=percent(saved['maximum_grade'])
            if saved['current_grade'] is not None:current+=' • '+self.store.potential(course,saved['current_grade'])
            if saved['maximum_grade'] is not None:maximum+=' • '+self.store.potential(course,saved['maximum_grade'])
            for column,text in enumerate((course.name,current,delta,maximum)):
                item=QTableWidgetItem(text);item.setToolTip(f'{course.name}\nA: {percent(course.a_threshold)} • A−: {percent(course.a_minus_threshold)}\n{text}')
                if column==2:item.setForeground(QColor('#8cf0ad' if change and change>0 else '#ff7878' if change and change<0 else '#ffffff'))
                self.table.setItem(row,column,item)
            if selected and selected.id==course.id:self.table.selectRow(row)
        self.empty.setText('No classes this semester. Add a class and its A / A− thresholds.' if not self.courses else '')
        self.selection_changed()

    def selection_changed(self):
        enabled=self.selected() is not None;self.edit_button.setEnabled(enabled);self.enter_button.setEnabled(enabled)

    def add_class(self):
        if ClassDialog(self).exec()==QDialog.DialogCode.Accepted:self.refresh()
    def edit_class(self):
        course=self.selected()
        if course and ClassDialog(self,course).exec()==QDialog.DialogCode.Accepted:self.refresh()
    def enter_grades(self):
        course=self.selected()
        if course and GradeDialog(self,course).exec()==QDialog.DialogCode.Accepted:self.refresh()
    def new_semester(self):
        semester=self.store.semester_id()
        if QMessageBox.question(self,'New Semester','Start a new semester with an empty class list? Previous classes and weekly values remain in storage and full backups.',
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        try:self.store.new_semester(semester)
        except self.host.errors as error:self.host.show_error(error);return
        self.refresh()
