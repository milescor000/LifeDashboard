"""Session-only data and date rules. Nothing is written to disk."""
from dataclasses import dataclass, field
from datetime import date, timedelta
from uuid import uuid4

# (group, label, color, recurrence)
EVENT_TYPES = {
    "Homework": ("School", "Homework", "#72adff", None),
    "Test": ("School", "Test / open–close window", "#ff7878", None),
    "Project": ("School", "Project", "#ff7878", None),
    "Planned work": ("School", "Planned work", "#ffb05c", None),
    "Organization": ("School", "Organization", "#f5dc70", None),
    "One-time": ("Life", "One-time event", "#ffffff", None),
    "Weekly": ("Life", "Weekly event", "#6ef0a3", "weekly"),
    "Biweekly": ("Life", "Biweekly event", "#ffa5d5", "biweekly"),
    "Monthly": ("Life", "Monthly event", "#c7a3ff", "monthly"),
    "Multi-day": ("Life", "Multi-day event", "#bbbbbb", None),
    "To-do": ("Life", "Scheduled to-do", "#daa878", None),
}


@dataclass
class Event:
    title: str
    start: date
    end: date
    kind: str = "One-time"
    time: str = ""
    todo_id: str | None = None

    def occurs_on(self, day):
        if day < self.start:
            return False
        repeat = EVENT_TYPES[self.kind][3]
        if repeat == "weekly":
            return (day - self.start).days % 7 == 0
        if repeat == "biweekly":
            return (day - self.start).days % 14 == 0
        if repeat == "monthly":
            return day.day == self.start.day
        return self.start <= day <= self.end


@dataclass
class Todo:
    title: str
    id: str = field(default_factory=lambda: uuid4().hex)
    scheduled: date | None = None


@dataclass
class DailyLog:
    focused: int = 0
    breaks: int = 0
    scripture: bool = False

    @property
    def balance(self):
        return self.focused // 50 * 10 - self.breaks


class Session:
    def __init__(self):
        self.events = []
        self.todos = []
        self.logs = {}

    def log(self, day):
        return self.logs.setdefault(day, DailyLog())

    def focus(self, day):
        self.log(day).focused += 50

    def take_break(self, day):
        self.log(day).breaks += 10

    def add_todo(self, title):
        title = title.strip()
        if title:
            self.todos.append(Todo(title))

    def schedule(self, todo, day):
        self.events = [e for e in self.events if e.todo_id != todo.id]
        todo.scheduled = day
        if day is not None:
            self.events.append(Event(todo.title, day, day, "To-do", todo_id=todo.id))

    def complete(self, todo):
        self.events = [e for e in self.events if e.todo_id != todo.id]
        self.todos.remove(todo)

    def events_on(self, day, group="All"):
        return sorted(
            (e for e in self.events if e.occurs_on(day)
             and (group == "All" or EVENT_TYPES[e.kind][0] == group)),
            key=lambda e: (e.time, e.title.lower()),
        )


def period(day, name):
    if name == "Week":
        start = day - timedelta(days=(day.weekday() + 1) % 7)
        return start, start + timedelta(days=6)
    if name == "Month":
        start = day.replace(day=1)
        following = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        return start, following - timedelta(days=1)
    return date(day.year, 1, 1), date(day.year, 12, 31)


def days_between(start, end):
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]
