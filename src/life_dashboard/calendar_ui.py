"""Shared Sunday–Saturday calendar widgets and native Qt drag/drop."""
import calendar
import json
from datetime import date, timedelta

from PySide6.QtCore import QEvent, QMimeData, QPoint, Qt, QTime
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from .state import EVENT_TYPES, days_between, period

MIME = "application/x-lifedashboard-occurrence"


class EventLabel(QLabel):
    def __init__(self, occurrence, on_click, marker=False):
        super().__init__()
        self.occurrence = occurrence
        self.on_click = on_click
        self.origin = QPoint()
        self.dragging = False
        category = getattr(occurrence.event, "category_info", None)
        color = category[2] if category else EVENT_TYPES[occurrence.kind][2]
        time_text = QTime.fromString(occurrence.time, "HH:mm").toString("h:mm AP") if occurrence.time else ""
        text = f"{time_text}\n{occurrence.title}" if time_text else occurrence.title
        if marker:
            text = "●"
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)
        self.setWordWrap(True)
        self.setMinimumWidth(0)
        self.setStyleSheet(f"color: {color}; background: #141916; border-left: 3px solid {color}; padding: 6px; border-radius: 3px;")
        if marker:
            self.setFixedSize(24, 24)
            self.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setStyleSheet(f"color: {color}; background: #141916; font-size: 18px; padding: 0; border-radius: 3px;")
        details = " • ".join(part for part in (occurrence.title, category[1] if category else occurrence.kind, time_text) if part)
        self.setToolTip(f"{details}\nClick to open. Drag to another date to move.")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(f"{details}. Enter to open; drag to move.")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.origin = event.position().toPoint()
            self.dragging = False
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.MouseButton.LeftButton and not self.dragging
                and (event.position().toPoint() - self.origin).manhattanLength() >= QApplication.startDragDistance()):
            self.dragging = True
            o = self.occurrence
            mime = QMimeData()
            mime.setData(MIME, json.dumps([o.event.id, o.original.isoformat(), o.day.isoformat()]).encode())
            drag = QDrag(self)
            drag.setMimeData(mime)
            drag.exec(Qt.DropAction.MoveAction)
        if event.buttons() & Qt.MouseButton.LeftButton:
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if not self.dragging and self.rect().contains(event.position().toPoint()):
                self.on_click()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.on_click()
        else:
            super().keyPressEvent(event)


class EventRow(QWidget):
    def __init__(self, host, occurrence, marker=False, on_click=None):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        if not marker:
            check = QCheckBox()
            check.setToolTip("Complete this occurrence" if occurrence.event.recurring else "Complete event")
            check.setAccessibleName(f"Complete {occurrence.title}")
            check.clicked.connect(lambda: host.complete_event(occurrence))
            row.addWidget(check, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(EventLabel(occurrence, on_click or (lambda: host.edit_event(occurrence)), marker), 1)


def add_event_rows(host, layout, occurrences):
    """Optional group policy keeps the original in-memory dashboard unchanged."""
    groups = getattr(host, "event_groups", None)
    if groups is None:
        for occurrence in occurrences:
            layout.addWidget(EventRow(host, occurrence))
        return
    for key, heading, description in groups:
        matches = [o for o in occurrences if o.event.day_group == key]
        if not matches:
            continue
        title = QLabel(heading)
        title.setObjectName("eventGroupHeading")
        title.setWordWrap(True)
        title.setToolTip(description)
        layout.addWidget(title)
        for occurrence in matches:
            layout.addWidget(EventRow(host, occurrence))



class CompactEventList(QWidget):
    """Use measured wrapped row heights, reserving expansion only for overflow."""
    def __init__(self,host,day,occurrences,parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Ignored)
        self.rows = []
        for occurrence in occurrences:
            row = EventRow(host,occurrence)
            row.setParent(self)
            row.findChild(EventLabel).setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
            self.rows.append(row)
        self.more = QPushButton(self)
        self.more.setToolTip('Open this day in Calendar to see every event')
        self.more.clicked.connect(lambda: host.open_event_day(day))
        self.visible_count = 0

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.fit_events()

    def showEvent(self,event):
        super().showEvent(event)
        self.fit_events()

    def row_height(self,row):
        check = row.findChild(QCheckBox)
        title = row.findChild(EventLabel)
        width = max(1,self.width()-check.sizeHint().width()-row.layout().spacing())
        return max(check.sizeHint().height(),title.heightForWidth(width),title.minimumSizeHint().height())

    def fit_events(self):
        gap = 6
        heights = [self.row_height(row) for row in self.rows]
        total = sum(heights)+max(0,len(heights)-1)*gap
        overflow = total>self.height()
        more_height = self.more.sizeHint().height()
        available = self.height()-more_height-gap if overflow else self.height()
        used = 0
        count = 0
        for height in heights:
            required = height+(gap if count else 0)
            if used+required>available:
                break
            used += required
            count += 1
        self.visible_count = count
        y = 0
        for index,(row,height) in enumerate(zip(self.rows,heights)):
            row.setVisible(index<count)
            if index<count:
                row.setGeometry(0,y,self.width(),height)
                y += height+gap
        self.more.setVisible(count<len(self.rows))
        if count<len(self.rows):
            self.more.setText(f'+{len(self.rows)-count} more…')
            self.more.setGeometry(0,min(y,max(0,self.height()-more_height)),self.width(),more_height)

class DayCell(QFrame):
    def __init__(self, host, day, occurrences, month=False, outside=False, compact=False):
        super().__init__()
        self.host, self.day = host, day
        self.setAcceptDrops(True)
        self.setObjectName("todayCell" if day == date.today() else "dayCell")
        self.setMinimumWidth(105)
        self.setMinimumHeight(105 if month else 260 if compact else 300)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(7, 7, 7, 7)
        layout.setSpacing(6)
        heading = QPushButton(day.strftime("%d %b"))
        heading.setToolTip(getattr(host, "date_action_hint", "Open this day's events and add an event"))
        heading.setAccessibleName(day.strftime("%A %B %d, %Y"))
        heading.setProperty("quiet", True)
        if outside:
            heading.setStyleSheet("color: #94a499;")
        heading.clicked.connect(lambda: host.open_day(day))
        layout.addWidget(heading)
        content = QWidget()
        events = QVBoxLayout(content)
        events.setContentsMargins(0, 0, 0, 0)
        events.setSpacing(6)
        if month:
            markers = QGridLayout()
            markers.setContentsMargins(0, 0, 0, 0)
            markers.setSpacing(4)
            for i, occurrence in enumerate(occurrences):
                markers.addWidget(EventLabel(occurrence, lambda d=day: getattr(host, "open_event_day", host.open_day)(d), marker=True), i // 3, i % 3)
            markers.setColumnStretch(3, 1)
            events.addLayout(markers)
        elif compact:
            self.event_list = CompactEventList(host,day,occurrences,content)
            events.addWidget(self.event_list,1)
            self.event_list.setVisible(bool(occurrences))
        else:
            add_event_rows(host, events, occurrences)
        if not occurrences and not month:
            empty = QLabel("No events")
            empty.setObjectName("muted")
            events.addWidget(empty)
        if not compact or not occurrences:
            events.addStretch()
        content.installEventFilter(self)
        if compact:
            layout.addWidget(content, 1)
        else:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            scroll.setWidget(content)
            scroll.viewport().installEventFilter(self)
            layout.addWidget(scroll, 1)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            self.host.open_day(self.day)
            return True
        return super().eventFilter(watched, event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.host.open_day(self.day)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(MIME):
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(MIME):
            event.acceptProposedAction()

    def dropEvent(self, event):
        try:
            event_id, original, source = json.loads(bytes(event.mimeData().data(MIME)))
            original, source = date.fromisoformat(original), date.fromisoformat(source)
        except (ValueError, TypeError):
            event.ignore()
            return
        occurrence = next((o for o in self.host.session.occurrences_on(source)
                           if o.event.id == event_id and o.original == original), None)
        if occurrence:
            self.host.move_event(occurrence, self.day)
            event.acceptProposedAction()
        else:
            event.ignore()


class CalendarBoard(QWidget):
    def __init__(self, host, compact=False):
        super().__init__()
        self.host = host
        self.compact = compact
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(6)

    def render(self, anchor, month=False, group="All"):
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        # Reset stretches when switching from a six-row month back to a week.
        for row in range(1, 7):
            self.grid.setRowStretch(row, 0)
        first = anchor.replace(day=1) if month else anchor
        start, _ = period(first, "Week")
        end = start + timedelta(days=6)
        if month:
            last = anchor.replace(day=calendar.monthrange(anchor.year, anchor.month)[1])
            _, end = period(last, "Week")
        for column, title in enumerate(("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")):
            heading = QLabel(title)
            heading.setObjectName("muted")
            heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid.addWidget(heading, 0, column)
            self.grid.setColumnStretch(column, 1)
        for i, day in enumerate(days_between(start, end)):
            cell = DayCell(self.host, day, self.host.session.occurrences_on(day, group), month,
                           outside=month and day.month != anchor.month, compact=self.compact)
            self.grid.addWidget(cell, i // 7 + 1, i % 7)
            self.grid.setRowStretch(i // 7 + 1, 1)
        return start, end
