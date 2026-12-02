"""Read-only habit completion and numeric averages for the current calendar year."""
from datetime import date

from PySide6.QtCore import QDate,QEvent, Qt
from PySide6.QtGui import QBrush, QColor, QGradient, QLinearGradient
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QHeaderView, QMessageBox, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget

from .calendar_app import button, date_edit, label
from .number_format import measurement
from .statistics_service import period_start
from .statistics_plots import StatisticsPlots


class StatisticsPanel(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host=host;self.observed_day=date.today()
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0)
        heading=QHBoxLayout();title=label('Statistics');title.setObjectName('heading')
        heading.addWidget(title,1)
        heading.addWidget(button('Database path',lambda:QMessageBox.information(self,'Statistics database',str(self.host.statistics_store.path))))
        layout.addLayout(heading)
        self.views=QTabWidget();layout.addWidget(self.views,1)
        summary=QWidget();summary_layout=QVBoxLayout(summary);summary_layout.setContentsMargins(0,12,0,0)
        self.views.addTab(summary,'Summary')
        controls=QHBoxLayout();controls.addWidget(label('Period'))
        self.period=QComboBox()
        for text,key in (('Weekly','week'),('Monthly','month'),('Yearly','year')):
            self.period.addItem(text,key)
        controls.addWidget(self.period)
        controls.addWidget(label('Date in period'))
        self.reference=date_edit(date.today());controls.addWidget(self.reference)
        controls.addWidget(button('Today',lambda:self.reference.setDate(QDate.currentDate())))
        controls.addStretch();summary_layout.addLayout(controls)
        self.range_label=label('');summary_layout.addWidget(self.range_label)
        self.table=QTableWidget(0,4)
        self.table.setHorizontalHeaderLabels(['Habit','Completed / tracked days','Completion','Weekly average'])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setMinimumSectionSize(18)
        self.table.setWordWrap(False);self.table.viewport().installEventFilter(self)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3,QHeaderView.ResizeMode.Stretch)
        summary_layout.addWidget(self.table,1)
        help_text=label('Current year • Green: highest • Red: lowest • Split: both • Hover for details.',True)
        help_text.setToolTip('Weeks run Sunday–Saturday. Only dates from habit creation through today count.\n'
            'Averages exclude zero/missing values; units are averaged separately.\n'
            'Statistics resets January 1; original habit history is kept.')
        summary_layout.addWidget(help_text)
        self.plots=StatisticsPlots(host);self.views.addTab(self.plots,'Plots')
        self.views.currentChanged.connect(self.refresh_safely)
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
        self.table.horizontalHeaderItem(3).setText(self.period.currentText()+' average')
        self.reference.setEnabled(period in ('week','month'))
        selected=self.reference.date().toPython() if period in ('week','month') else today
        start=period_start(selected,period)
        summaries=self.host.statistics_store.summaries(period,start)
        habits=self.host.store.list_habits()
        self.table.setRowCount(len(habits))
        ends=[row['period_end'] for row in summaries.values()]
        end=date.fromisoformat(ends[0]) if ends else today
        self.range_label.setText(f'{start:%b %d, %Y} – {end:%b %d, %Y}  •  Updated through {today:%b %d, %Y}')
        percentages=[row['completion_percent'] for row in summaries.values() if row['completion_percent'] is not None]
        highest=max(percentages) if percentages else None
        lowest=min(percentages) if percentages else None
        for index,habit in enumerate(habits):
            row=summaries.get(habit.id)
            if row is None:continue
            percent=row['completion_percent']
            averages=' • '.join(f"{measurement(value['average'])} {value['unit']}".strip() for value in row['numeric_averages']) or '—'
            texts=(habit.name,f"{row['completed']} / {row['tracked']}",f'{measurement(percent)}%' if percent is not None else '—',averages)
            for column,text in enumerate(texts):
                item=QTableWidgetItem(text)
                item.setForeground(QColor('#ffffff' if habit.term=='long' else '#80bdff'))
                item.setToolTip(f'{habit.name}\n{text}\nTracked daily from {habit.created_on:%b %d, %Y}. Future dates and dates before creation are excluded.\nAverages use nonzero numeric values from this period; zero/missing entries still count in completion percentages. Recorded goals/types/units retain their historical meaning.')
                if column==2 and percent is not None:
                    top=percent==highest;bottom=percent==lowest
                    item.setData(Qt.ItemDataRole.UserRole,{'highest':top,'lowest':bottom})
                    if top or bottom:
                        if top and bottom:
                            gradient=QLinearGradient(0,0,1,0)
                            gradient.setCoordinateMode(QGradient.CoordinateMode.ObjectBoundingMode)
                            for position,color in ((0,'#173f29'),(.499,'#173f29'),(.5,'#59252b'),(1,'#59252b')):
                                gradient.setColorAt(position,QColor(color))
                            item.setBackground(QBrush(gradient))
                        else:item.setBackground(QColor('#173f29' if top else '#59252b'))
                        item.setForeground(QColor('#ffffff'))
                        font=item.font();font.setBold(True);item.setFont(font)
                        distinction='Highest and lowest (all tracked habits tied)' if top and bottom else 'Highest completion percentage' if top else 'Lowest completion percentage'
                        item.setToolTip(item.toolTip()+'\n'+distinction)
                        item.setData(Qt.ItemDataRole.AccessibleTextRole,f'{item.text()} • {distinction}')
                self.table.setItem(index,column,item)
        self.fit_rows()
        self.plots.refresh(habits,today,active=self.views.currentWidget() is self.plots)

    def fit_rows(self):
        count=self.table.rowCount()
        if not count:return
        available=self.table.viewport().height()
        height=max(18,available//count if count==20 else min(self.table.fontMetrics().height()+8,available//count))
        for row in range(count):
            target=height+(1 if count==20 and row<available%count else 0)
            if self.table.rowHeight(row)!=target:self.table.setRowHeight(row,target)

    def eventFilter(self,watched,event):
        if watched is self.table.viewport() and event.type()==QEvent.Type.Resize:self.fit_rows()
        return super().eventFilter(watched,event)
