"""Shared combined study display with a fixed eight-hour segmented bar."""
from datetime import date, timedelta
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget
from .calendar_app import button, label
from .number_format import measurement


class EightHourBar(QWidget):
    SECTIONS = 8

    def __init__(self):
        super().__init__()
        self.minutes = 0
        self.setFixedHeight(28)
        self.setMinimumWidth(240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
        self.setAccessibleName('Eight fixed one-hour sections of credited study time')

    def sizeHint(self):
        return QSize(480,28)

    def setValue(self, minutes):
        self.minutes = max(0,minutes)
        self.setAccessibleDescription(f'{measurement(minutes/60)} credited hours; {measurement(minutes/480*100)} percent of goal')
        self.update()

    def value(self):
        return min(480,self.minutes)

    def segment_fills(self):
        return [min(1,max(0,self.minutes/60-i)) for i in range(self.SECTIONS)]

    def paintEvent(self,event):
        painter = QPainter(self)
        gap = 4
        width = (self.width() - 2 - gap*(self.SECTIONS-1))/self.SECTIONS
        for index, fill in enumerate(self.segment_fills()):
            rect = QRectF(1+index*(width+gap),1,width,self.height()-3)
            painter.fillRect(rect,QColor('#1b2e21'))
            painter.fillRect(QRectF(rect.x(),rect.y(),rect.width()*fill,rect.height()),QColor('#328b4d'))
            painter.setPen(QColor('#62816b'))
            painter.drawRect(rect)


class StudyWidget(QGroupBox):
    def __init__(self, host, selected_day):
        super().__init__('Study Time')
        self.host, self.selected_day = host, selected_day
        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        self.date_label = label('')
        self.details = label('')
        layout.addWidget(self.date_label)
        layout.addWidget(self.details)
        progress_row = QHBoxLayout()
        self.progress = EightHourBar()
        self.percentage = label('')
        self.percentage.setFixedWidth(110)
        self.percentage.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        progress_row.addWidget(self.progress,1)
        progress_row.addWidget(self.percentage)
        layout.addLayout(progress_row)
        actions = QHBoxLayout()
        self.focus_button = button('+50.00 min focus', lambda: self.apply('log_focus'))
        self.break_button = button('+10.00 min break', lambda: self.apply('log_break'))
        self.remove_focus_button = button('Undo 50.00 min focus', lambda: self.apply('remove_focus'))
        self.remove_break_button = button('Undo 10.00 min break', lambda: self.apply('remove_break'))
        for control in (self.focus_button,self.break_button,self.remove_focus_button,self.remove_break_button):
            actions.addWidget(control)
        layout.addLayout(actions)

    def apply(self,method):
        day = self.selected_day()
        message = ('Removed one focus period and its earned 10.00-minute break credit.' if method=='remove_focus'
                   else 'Removed one logged 10.00-minute break.' if method=='remove_break' else 'Saved locally')
        self.host.perform_habit(lambda: getattr(self.host.store,method)(day),message)

    def refresh(self):
        selected=self.selected_day()
        log = self.host.store.get_day(selected)
        self.date_label.setText(log.day.strftime('%A, %B %d, %Y'))
        self.details.setText(f'Focused: {measurement(log.focused/60)} h ({measurement(log.focused)} min)    Logged breaks: {measurement(log.breaks/60)} h\n'
                             f'Credited: {measurement(log.credited/60)} / 8.00 h    Earned break credit: {measurement(log.break_credit)} min    Balance: {measurement(log.balance,True)} min')
        self.progress.setValue(log.credited)
        self.percentage.setText(f'{measurement(log.credited/480*100)}%')
        self.remove_focus_button.setEnabled(log.focused>=50)
        self.remove_break_button.setEnabled(log.breaks>=10)
        editable=selected in (date.today(),date.today()-timedelta(days=1))
        self.focus_button.setEnabled(editable)
        self.break_button.setEnabled(editable)
        if not editable:
            self.remove_focus_button.setEnabled(False);self.remove_break_button.setEnabled(False)
