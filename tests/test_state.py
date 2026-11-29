import unittest
from datetime import date, timedelta

from life_dashboard.state import DailyLog, Event, Session, days_between, period


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.session = Session()
        self.today = date(2026, 11, 28)

    def test_focus_break_and_daily_reset(self):
        self.session.take_break(self.today)
        self.assertEqual(self.session.log(self.today).balance, -10)
        self.session.focus(self.today)
        self.session.focus(self.today)
        log = self.session.log(self.today)
        self.assertEqual((log.focused, log.breaks, log.balance), (100, 10, 10))
        tomorrow = self.session.log(self.today + timedelta(days=1))
        self.assertEqual((tomorrow.focused, tomorrow.balance, tomorrow.scripture), (0, 0, False))
        self.assertEqual(log.focused, 100)

    def test_scheduling_rescheduling_and_completing_task(self):
        self.session.add_todo('  Read chapter  ')
        self.session.add_todo('   ')
        self.assertEqual(len(self.session.todos), 1)
        todo = self.session.todos[0]
        self.assertEqual(todo.title, 'Read chapter')
        self.session.schedule(todo, self.today)
        self.assertEqual(self.session.events_on(self.today)[0].kind, 'To-do')
        tomorrow = self.today + timedelta(days=1)
        self.session.schedule(todo, tomorrow)
        self.assertEqual(self.session.events_on(self.today), [])
        self.assertEqual(len(self.session.events_on(tomorrow)), 1)
        self.session.schedule(todo, None)
        self.assertEqual(self.session.events, [])
        self.session.schedule(todo, tomorrow)
        self.session.complete(todo)
        self.assertEqual((self.session.todos, self.session.events), ([], []))

    def test_test_window_recurrence_and_filter(self):
        event = Event('Exam', self.today, self.today + timedelta(days=2), 'Test')
        self.session.events.append(event)
        self.assertTrue(event.occurs_on(self.today + timedelta(days=2)))
        self.assertFalse(event.occurs_on(self.today + timedelta(days=3)))
        self.assertEqual(self.session.events_on(self.today, 'Life'), [])
        self.assertEqual(self.session.events_on(self.today, 'School'), [event])
        weekly = Event('Meet', self.today, self.today, 'Weekly')
        self.assertFalse(weekly.occurs_on(self.today - timedelta(days=7)))
        self.assertTrue(weekly.occurs_on(self.today + timedelta(days=7)))
        biweekly = Event('Call', self.today, self.today, 'Biweekly')
        self.assertFalse(biweekly.occurs_on(self.today + timedelta(days=7)))
        self.assertTrue(biweekly.occurs_on(self.today + timedelta(days=14)))
        monthly = Event('Monthly', date(2026, 1, 31), date(2026, 1, 31), 'Monthly')
        self.assertFalse(monthly.occurs_on(date(2026, 2, 28)))
        self.assertTrue(monthly.occurs_on(date(2026, 3, 31)))

    def test_statistics_period_boundaries(self):
        start, end = period(self.today, 'Week')
        self.assertEqual((start, end), (date(2026, 11, 22), self.today))
        self.assertEqual(period(date(2026, 11, 29), 'Week')[1], date(2026, 12, 5))
        self.assertEqual(len(days_between(*period(date(2028, 2, 10), 'Month'))), 29)
        self.assertEqual(len(days_between(*period(self.today, 'Year'))), 365)


class NewBehaviorTests(unittest.TestCase):
    def test_credit_counts_logged_breaks_without_rewriting_raw_values(self):
        session = Session()
        today = date(2026, 11, 28)
        existing = DailyLog(focused=400, breaks=0, scripture=True)
        session.logs[today] = existing
        self.assertEqual((existing.credited, existing.break_credit, existing.balance), (400, 80, 80))
        for _ in range(8):
            session.take_break(today)
        self.assertIs(session.logs[today], existing)
        self.assertEqual((existing.focused, existing.breaks, existing.credited, existing.balance), (400, 80, 480, 0))
        self.assertTrue(existing.scripture)
        self.assertEqual(session.habit_value(session.habits[0], today), 480)
        session.take_break(today)
        self.assertEqual((existing.credited, existing.balance), (490, -10))

    def test_habit_status_distinguishes_schedule_and_future(self):
        session = Session()
        today = date(2026, 11, 28)
        session.add_habit('Read', 'quantity', 10, 'pages')
        habit = session.habits[-1]
        habit.added = today - timedelta(days=2)
        self.assertEqual(session.habit_status(habit, today - timedelta(days=3), today), 'not_scheduled')
        self.assertEqual(session.habit_status(habit, today - timedelta(days=2), today), 'missed')
        session.set_habit(habit, today - timedelta(days=1), 10)
        self.assertEqual(session.habit_status(habit, today - timedelta(days=1), today), 'completed')
        self.assertEqual(session.habit_status(habit, today, today), 'pending')
        self.assertEqual(session.habit_status(habit, today + timedelta(days=1), today), 'pending')

    def test_quote_stays_selected_after_additions_and_removes_deleted_quote(self):
        session = Session()
        today = date(2026, 11, 28)
        self.assertIsNone(session.quote_of_day(today))
        with self.assertRaises(ValueError):
            session.add_quote('   ')
        first = session.add_quote('Start small.', 'A reminder')
        self.assertEqual(session.quote_of_day(today), first)
        second = session.add_quote('Keep going.')
        self.assertEqual(session.quote_of_day(today), first)
        session.delete_quote(first)
        self.assertEqual(session.quote_of_day(today), second)
        session.delete_quote(second)
        self.assertIsNone(session.quote_of_day(today))

    def test_project_activation_preserves_steps_and_completion(self):
        session = Session()
        with self.assertRaises(ValueError):
            session.add_project(' ')
        project = session.add_project('First project')
        step = session.add_project_step(project, 'Next action')
        self.assertEqual(session.active_project_steps(), [(project, step)])
        project.active = False
        self.assertEqual(session.active_project_steps(), [])
        self.assertEqual(project.steps, [step])
        project.active = True
        step.done = True
        self.assertEqual(session.active_project_steps(), [])
        step.done = False
        self.assertEqual(session.active_project_steps(), [(project, step)])
        session.delete_project(project)
        self.assertEqual(session.projects, [])
        self.assertEqual(session.active_project_steps(), [])


if __name__ == '__main__':
    unittest.main()
