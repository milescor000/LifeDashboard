"""Read-only habit completion and numeric averages for the current calendar year."""
from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QHeaderView, QMessageBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from .calendar_app import button, date_edit, label
from .number_format import measurement
from .statistics_service import period_start


class StatisticsPanel(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host=host;self.observed_day=date.today()
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0)
        heading=QHBoxLayout();title=label('Statistics');title.setObjectName('heading')
        heading.addWidget(title,1)
        heading.addWidget(button('Database path',lambda:QMessageBox.information(self,'Statistics database',str(self.host.statistics_store.path))))
        layout.addLayout(heading)
        controls=QHBoxLayout();controls.addWidget(label('Period'))
        self.period=QComboBox()
        for text,key in (('Weekly','week'),('Monthly','month'),('Yearly','year'),('Up to date','up_to_date')):
            self.period.addItem(text,key)
        controls.addWidget(self.period)
        controls.addWidget(label('Date in period'))
        self.reference=date_edit(date.today());controls.addWidget(self.reference)
        controls.addWidget(button('Today',lambda:self.reference.setDate(QDate.currentDate())))
        controls.addStretch();layout.addLayout(controls)
        self.range_label=label('');layout.addWidget(self.range_label)
        self.table=QTableWidget(0,4)
        self.table.setHorizontalHeaderLabels(['Habit','Completed / tracked days','Completion','Daily average'])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3,QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table,1)
        layout.addWidget(label('Weeks run Sunday–Saturday. Only dates from habit creation through today count.\n'
            'Missing numeric days count as zero in averages; numeric units are averaged separately.\n'
            'Yearly and Up to date both cover this calendar year through today. Statistics resets on January 1; original habit history is kept.',True))
        self.period.currentIndexChanged.connect(self.refresh_safely)
        self.reference.dateChanged.connect(self.refresh_safely)

    def refresh_safely(self,*args):
        try:self.refresh()
        except self.host.errors as error:self.host.show_error(error)

    def refresh(self):
        today=date.today()
        self.host.statistics_service.refresh(today)
        self.reference.blockSignals(True)
        self.reference.setMinimumDate(QDate(today.year,1,1));self.reference.setMaximumDate(QDate(today.year,today.month,today.day))
        if self.observed_day!=today:
            self.reference.setDate(QDate(today.year,today.month,today.day))
            self.observed_day=today
        self.reference.blockSignals(False)
        period=self.period.currentData()
        self.reference.setEnabled(period in ('week','month'))
        selected=self.reference.date().toPython() if period in ('week','month') else today
        start=period_start(selected,period)
        summaries=self.host.statistics_store.summaries(period,start)
        habits=self.host.store.list_habits()
        self.table.setRowCount(len(habits))
        ends=[row['period_end'] for row in summaries.values()]
        end=date.fromisoformat(ends[0]) if ends else today
        self.range_label.setText(f'{start:%b %d, %Y} – {end:%b %d, %Y}  •  Updated through {today:%b %d, %Y}')
        for index,habit in enumerate(habits):
            row=summaries.get(habit.id)
            if row is None:continue
            percent=row['completion_percent']
            averages='\n'.join(f"{measurement(value['average'])} {value['unit']}".strip() for value in row['numeric_averages']) or '—'
            texts=(habit.name,f"{row['completed']} / {row['tracked']}",f'{measurement(percent)}%' if percent is not None else '—',averages)
            for column,text in enumerate(texts):
                item=QTableWidgetItem(text)
                item.setForeground(QColor('#ffffff' if habit.term=='long' else '#80bdff'))
                item.setToolTip(f'{habit.name}\nTracked daily from {habit.created_on:%b %d, %Y}. Future dates and dates before creation are excluded.\nAverages include missing numeric days as zero; recorded goals/types/units retain their historical meaning.')
                self.table.setItem(index,column,item)
        self.table.resizeRowsToContents()
