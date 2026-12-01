"""Current-year completion plots using Qt Charts and existing derived summaries."""
from datetime import date

from PySide6.QtCharts import QCategoryAxis,QChart,QChartView,QLineSeries,QValueAxis
from PySide6.QtCore import QDate,QDateTime,QMargins,QTime,QTimeZone,Qt
from PySide6.QtGui import QBrush,QColor,QCursor,QPainter,QPen
from PySide6.QtWidgets import QComboBox,QHBoxLayout,QToolTip,QVBoxLayout,QWidget

from .calendar_app import label
from .number_format import measurement


def timestamp(day):
    # Anchor dates at local midnight so month ticks follow the computer's dates.
    return QDateTime(QDate(day.year,day.month,day.day),QTime(0,0),QTimeZone.systemTimeZone()).toMSecsSinceEpoch()


class StatisticsPlots(QWidget):
    def __init__(self,host):
        super().__init__();self.host=host;self.key=None;self.points=[];self.today=date.today();self.creation_dates={}
        layout=QVBoxLayout(self);layout.setContentsMargins(0,14,0,0);layout.setSpacing(12)
        controls=QHBoxLayout();controls.addWidget(label('Habit'))
        self.habit=QComboBox();self.habit.setAccessibleName('Habit to plot');self.habit.addItem('All habits combined',None)
        self.habit.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.habit.setMinimumContentsLength(20)
        controls.addWidget(self.habit,1);controls.addWidget(label('Plot'))
        self.frequency=QComboBox();self.frequency.addItem('Weekly completion','week');self.frequency.addItem('Monthly completion','month')
        controls.addWidget(self.frequency);layout.addLayout(controls)
        self.title=label('');self.title.setWordWrap(True);self.title.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.title)
        self.chart=QChartView();self.chart.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.chart.setAccessibleName('Habit completion percentage over the current calendar year')
        layout.addWidget(self.chart,1)
        self.message=label('');self.message.setWordWrap(True);layout.addWidget(self.message)
        layout.addWidget(label('Hover over a point for its dates, completed/tracked days, and percentage.\n'
            'Combined = total completed habit-days ÷ total tracked habit-days. Current periods stop at today; future dates are not failures.\n'
            'Plots reset each January 1. Original habit history is preserved.',True))
        self.habit.currentIndexChanged.connect(self.render_safely);self.frequency.currentIndexChanged.connect(self.render_safely)

    def refresh(self,habits,today,active=False):
        self.today=today;self.creation_dates={habit.id:habit.created_on for habit in habits};selected=self.habit.currentData()
        self.habit.blockSignals(True)
        try:
            self.habit.clear();self.habit.addItem('All habits combined',None)
            for habit in habits:self.habit.addItem(habit.name,habit.id)
            self.habit.setCurrentIndex(max(0,self.habit.findData(selected)))
        finally:self.habit.blockSignals(False)
        if active:self.render()

    def render_safely(self,*args):
        try:self.render()
        except self.host.errors as error:self.host.show_error(error)

    def render(self):
        period=self.frequency.currentData();habit_id=self.habit.currentData()
        rows=self.host.statistics_store.completion_trend(period,habit_id)
        # Keep no-data and future periods blank instead of manufacturing zeroes.
        created=self.creation_dates.get(habit_id) if habit_id else min(self.creation_dates.values(),default=date(self.today.year,1,1))
        self.points=[{**row,'start':max(row['start'],created)} for row in rows
                     if created is not None and row['tracked'] and row['start'].year==self.today.year]
        key=(self.today,period,habit_id,self.habit.currentText(),tuple((r['start'],r['end'],r['completed'],r['tracked']) for r in self.points))
        if key==self.key:return
        self.key=key
        self.title.setText(f'{self.habit.currentText()} • {self.frequency.currentText()} • {self.today.year}')
        chart=QChart();chart.setAnimationOptions(QChart.AnimationOption.NoAnimation)
        chart.setBackgroundBrush(QBrush(QColor('#090b0a')));chart.setBackgroundRoundness(0)
        chart.setPlotAreaBackgroundVisible(True);chart.setPlotAreaBackgroundBrush(QBrush(QColor('#0e1611')))
        chart.setMargins(QMargins(8,8,8,8));chart.legend().hide()
        series=QLineSeries();series.setName('Completion');series.setPen(QPen(QColor('#8cf0ad'),2));series.setPointsVisible(True)
        details={}
        for row in self.points:
            x=timestamp(row['start']);series.append(x,row['percent'])
            details[x]=(f"{row['start']:%b %d} – {row['end']:%b %d, %Y}\n"
                f"{row['completed']} / {row['tracked']} habit-days • {measurement(row['percent'])}%")
        series.hovered.connect(lambda point,entered:QToolTip.showText(QCursor.pos(),details.get(point.x(),''),self.chart) if entered else QToolTip.hideText())
        chart.addSeries(series)
        x_axis=QCategoryAxis();x_axis.setLabelsPosition(QCategoryAxis.AxisLabelsPosition.AxisLabelsPositionOnValue)
        x_axis.setStartValue(timestamp(date(self.today.year,1,1))-1)
        for month in range(1,13):
            day=date(self.today.year,month,1);x_axis.append(day.strftime('%b'),timestamp(day))
        x_axis.setRange(timestamp(date(self.today.year,1,1)),timestamp(date(self.today.year,12,31)))
        x_axis.setTitleText('Period start date')
        y_axis=QValueAxis();y_axis.setRange(0,100);y_axis.setTickCount(5);y_axis.setLabelFormat('%.2f%%');y_axis.setTitleText('Completion')
        for axis,alignment in ((x_axis,Qt.AlignmentFlag.AlignBottom),(y_axis,Qt.AlignmentFlag.AlignLeft)):
            axis.setLabelsColor(QColor('#ffffff'));axis.setTitleBrush(QBrush(QColor('#ffffff')))
            axis.setLinePenColor(QColor('#62816b'));axis.setGridLineColor(QColor('#263c30'))
            chart.addAxis(axis,alignment);series.attachAxis(axis)
        previous=self.chart.chart();self.chart.setChart(chart)
        if previous is not chart:previous.deleteLater()
        self.message.setText(f'{len(self.points)} tracked period(s). Last period ends {self.points[-1]["end"]:%b %d, %Y}.' if self.points
            else 'No tracked days for this selection yet. Dates before a habit was created are not plotted.')
