"""Editable Calendar-only presentation and sorting policy.

Reorder DAY_GROUPS or EVENT_TYPE_ORDER to change display priority without a
schema change. Keep their keys stable because they are stored in SQLite.
"""
from .state import EVENT_TYPES

CATEGORIES = {
    "Homework": EVENT_TYPES["Homework"],
    "ExamProject": ("School", "Exams & projects", "#ff7878", None),
    **{key: value for key, value in EVENT_TYPES.items() if key not in ("Homework", "Test", "Project")},
}

# (stored key, compact day-block heading, full editor label)
DAY_GROUPS = (
    ("before_midnight", "Before midnight", "1 - Before Midnight"),
    ("midnight_due", "Due at midnight", "2 - At Midnight"),
    ("in_class", "In class", "3 - In Class"),
    ("life", "Life", "4 · Life events"),
)
EVENT_TYPE_ORDER = (
    "Homework", "ExamProject", "Planned work", "Organization", "One-time",
    "Weekly", "Biweekly", "Monthly", "Multi-day", "To-do",
)


def default_urgency(kind):
    return "life" if CATEGORIES[kind][0] == "Life" else "before_midnight"


def effective_urgency(kind, saved_group):
    """Life is automatic; retain saved keys without rewriting existing records."""
    return "life" if CATEGORIES[kind][0] == "Life" else saved_group


def occurrence_sort_key(occurrence):
    group_order = {key: i for i, (key, _, _) in enumerate(DAY_GROUPS)}
    type_order = {key: i for i, key in enumerate(EVENT_TYPE_ORDER)}
    return (group_order[effective_urgency(occurrence.kind, occurrence.event.urgency)], type_order[occurrence.kind],
            not bool(occurrence.time), occurrence.time, occurrence.title.casefold(),
            occurrence.event.id, occurrence.original)
