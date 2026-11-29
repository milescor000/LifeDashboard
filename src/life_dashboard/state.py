"""Session-only data and date rules. Nothing is written to disk."""
from dataclasses import dataclass, field
from datetime import date, timedelta
from uuid import uuid4

# (group, label, color, recurrence)
EVENT_TYPES = {
    "Homework": ("School", "Homework", "#72adff", None),
    "Test": ("School", "Test / opening and closing dates", "#ff7878", None),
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
    id: str = field(default_factory=lambda: uuid4().hex)
    excluded: set[date] = field(default_factory=set)
    overrides: dict[date, "OccurrenceOverride"] = field(default_factory=dict)

    @property
    def recurring(self):
        return EVENT_TYPES[self.kind][3] is not None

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
        if self.kind == "Test":
            return day in (self.start, self.end)
        return self.start <= day <= self.end


@dataclass
class OccurrenceOverride:
    day: date
    time: str | None = None  # None inherits the series time; "" means all day.


@dataclass
class Occurrence:
    event: Event
    original: date
    day: date

    @property
    def time(self):
        override = self.event.overrides.get(self.original)
        if override is not None and override.time is not None:
            return override.time
        return self.event.time

    @property
    def title(self):
        return self.event.title

    @property
    def kind(self):
        return self.event.kind


@dataclass
class Habit:
    name: str
    kind: str = "check"
    goal: float = 1
    unit: str = ""
    id: str = field(default_factory=lambda: uuid4().hex)
    added: date = field(default_factory=date.today)


@dataclass
class Todo:
    title: str
    id: str = field(default_factory=lambda: uuid4().hex)
    scheduled: date | None = None


@dataclass
class Quote:
    text: str
    author: str = ""
    id: str = field(default_factory=lambda: uuid4().hex)


@dataclass
class ProjectStep:
    title: str
    done: bool = False
    id: str = field(default_factory=lambda: uuid4().hex)


@dataclass
class Project:
    title: str
    active: bool = True
    steps: list[ProjectStep] = field(default_factory=list)
    id: str = field(default_factory=lambda: uuid4().hex)


@dataclass
class DailyLog:
    focused: int = 0
    breaks: int = 0
    scripture: bool = False

    @property
    def break_credit(self):
        return self.focused // 50 * 10

    @property
    def credited(self):
        """Minutes actually logged toward the daily goal; unused credit is excluded."""
        return self.focused + self.breaks

    @property
    def balance(self):
        return self.break_credit - self.breaks


class Session:
    def __init__(self):
        self.events = []
        self.todos = []
        self.logs = {}
        self.habits = [Habit("Study Time", "study", 480, "minutes", id="study"),
                       Habit("Scripture Study", "check", 1, "10 minutes", id="scripture")]
        self.habit_values = {}
        self.quotes = []
        self.projects = []
        self.daily_quotes = {}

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
        event = next((e for e in self.events if e.todo_id == todo.id), None)
        todo.scheduled = day
        if day is None:
            self.events = [e for e in self.events if e.todo_id != todo.id]
        elif event is not None:
            event.start = event.end = day
        else:
            self.events.append(Event(todo.title, day, day, "To-do", todo_id=todo.id))

    def complete(self, todo):
        self.events = [e for e in self.events if e.todo_id != todo.id]
        self.todos.remove(todo)

    def occurrences_on(self, day, group="All"):
        result = []
        for event in self.events:
            if group != "All" and EVENT_TYPES[event.kind][0] != group:
                continue
            if event.occurs_on(day) and day not in event.excluded:
                override = event.overrides.get(day)
                if override is None or override.day == day:
                    result.append(Occurrence(event, day, day))
            for original, override in event.overrides.items():
                if original != day and override.day == day and original not in event.excluded:
                    result.append(Occurrence(event, original, day))
        priorities = {todo.id: i for i, todo in enumerate(self.todos)}
        return sorted(result, key=lambda o: (o.time, priorities.get(o.event.todo_id, -1), o.title.lower()))

    def events_on(self, day, group="All"):
        return [o.event for o in self.occurrences_on(day, group)]

    def complete_occurrence(self, occurrence):
        event = occurrence.event
        if event not in self.events:
            return
        if event.todo_id:
            todo = next(t for t in self.todos if t.id == event.todo_id)
            self.complete(todo)
        elif event.recurring:
            event.excluded.add(occurrence.original)
            event.overrides.pop(occurrence.original, None)
        else:
            self.events.remove(event)

    def delete_occurrence(self, occurrence, whole_series=False):
        if occurrence.event not in self.events:
            return
        if whole_series and occurrence.event.recurring:
            self.events.remove(occurrence.event)
        else:
            self.complete_occurrence(occurrence)

    def move_occurrence(self, occurrence, target):
        event = occurrence.event
        if event not in self.events:
            return
        if target == occurrence.day:
            return
        if event.recurring:
            override = event.overrides.setdefault(occurrence.original, OccurrenceOverride(occurrence.day))
            override.day = target
        elif event.todo_id:
            todo = next(t for t in self.todos if t.id == event.todo_id)
            self.schedule(todo, target)
        else:
            shift = target - occurrence.day
            event.start += shift
            event.end += shift

    def edit_occurrence(self, occurrence, title, time, whole_series=False):
        event = occurrence.event
        if event not in self.events:
            return
        event.title = title.strip()
        if event.todo_id:
            next(t for t in self.todos if t.id == event.todo_id).title = event.title
        if time != occurrence.time or (event.recurring and whole_series):
            if not event.recurring or whole_series:
                event.time = time
                for override in event.overrides.values():
                    override.time = None
            else:
                override = event.overrides.setdefault(occurrence.original, OccurrenceOverride(occurrence.day))
                override.time = time

    def add_habit(self, name, kind="check", goal=1, unit=""):
        name = name.strip()
        if len(self.habits) >= 20:
            raise ValueError("You have reached the limit of 20 habits.")
        if not name:
            raise ValueError("Enter a habit name.")
        if any(h.name.casefold() == name.casefold() for h in self.habits):
            raise ValueError("A habit with that name already exists.")
        if goal <= 0:
            raise ValueError("The goal must be greater than zero.")
        self.habits.append(Habit(name, kind, goal, unit.strip()))

    def habit_value(self, habit, day):
        if habit.id == "scripture":
            return float(self.logs.get(day, DailyLog()).scripture)
        if habit.id == "study":
            return self.logs.get(day, DailyLog()).credited
        return self.habit_values.get((habit.id, day), 0)

    def set_habit(self, habit, day, value):
        if habit.id == "scripture":
            self.log(day).scripture = bool(value)
        else:
            self.habit_values[habit.id, day] = value

    def habit_scheduled(self, habit, day):
        # Defaults retain their existing daily schedule; additions start on their added date.
        return habit.id in ("study", "scripture") or day >= habit.added

    def habit_status(self, habit, day, today=None):
        today = today or date.today()
        if not self.habit_scheduled(habit, day):
            return "not_scheduled"
        if self.habit_value(habit, day) >= habit.goal:
            return "completed"
        return "missed" if day < today else "pending"

    def add_quote(self, text, author=""):
        if not text.strip():
            raise ValueError("Enter a quote first.")
        quote = Quote(text.strip(), author.strip())
        self.quotes.append(quote)
        return quote

    def delete_quote(self, quote):
        self.quotes.remove(quote)

    def quote_of_day(self, day):
        if not self.quotes:
            return None
        selected = next((q for q in self.quotes if q.id == self.daily_quotes.get(day)), None)
        if selected is None:
            selected = self.quotes[day.toordinal() % len(self.quotes)]
            self.daily_quotes[day] = selected.id
        return selected

    def add_project(self, title):
        if not title.strip():
            raise ValueError("Enter a project name.")
        project = Project(title.strip())
        self.projects.append(project)
        return project

    def delete_project(self, project):
        self.projects.remove(project)

    def add_project_step(self, project, title):
        if not title.strip():
            raise ValueError("Enter a next step.")
        step = ProjectStep(title.strip())
        project.steps.append(step)
        return step

    def active_project_steps(self):
        return [(project, step) for project in self.projects if project.active
                for step in project.steps if not step.done]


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
