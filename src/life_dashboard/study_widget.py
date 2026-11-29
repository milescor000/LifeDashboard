"""One combined study display used by Dashboard and the monthly-grid editor."""
from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QProgressBar, QVBoxLayout
from .calendar_app import button, label


def duration(value):
    return f'{value // 60}h {value % 60:02}m'


class StudyWidget(QGroupBox):
    def __init__(self, host, selected_day):
        super().__init__('Study Time • focus + logged breaks / 8-hour goal')
        self.host, self.selected_day = host, selected_day
        layout = QVBoxLayout(self)
        self.date_label = label('')
        self.details = label('')
        layout.addWidget(self.date_label)
        layout.addWidget(self.details)
        self.progress = QProgressBar()
        self.progress.setRange(0, 480)
        layout.addWidget(self.progress)
        actions = QHBoxLayout()
        self.focus_button = button('+50 min focus', lambda: self.apply('log_focus'))
        self.break_button = button('+10 min break', lambda: self.apply('log_break'))
        self.remove_focus_button = button('Undo 50 min focus', lambda: self.apply('remove_focus'))
        self.remove_break_button = button('Undo 10 min break', lambda: self.apply('remove_break'))
        for control in (self.focus_button, self.break_button, self.remove_focus_button, self.remove_break_button):
            actions.addWidget(control)
        layout.addLayout(actions)
        layout.addWidget(label('Unused earned credit does not count toward the goal. Undo removes one logged period; balance may be negative.', True))

    def apply(self, method):
        day = self.selected_day()
        message = ('Removed one focus period and its earned 10-minute break credit.' if method == 'remove_focus'
                   else 'Removed one logged 10-minute break.' if method == 'remove_break' else 'Saved locally')
        self.host.perform_habit(lambda: getattr(self.host.store, method)(day), message)

    def refresh(self):
        log = self.host.store.get_day(self.selected_day())
        self.date_label.setText(log.day.strftime('%A, %B %d, %Y'))
        self.details.setText(f'Focused: {duration(log.focused)}    Logged breaks: {duration(log.breaks)}\n'
                             f'Credited time: {duration(log.credited)} / 8h    Break credit earned: {log.break_credit} min\n'
                             f'Break balance: {log.balance:+d} min')
        self.progress.setValue(min(480, log.credited))
        self.progress.setFormat(f'{log.credited / 480:.0%} of daily goal')
        self.remove_focus_button.setEnabled(log.focused >= 50)
        self.remove_break_button.setEnabled(log.breaks >= 10)
