"""Calculate Statistics from saved values and the target applicable to each day."""
import calendar
from datetime import date, timedelta
import math

from .habit_store import goal_met


def period_start(day, period):
    first=date(day.year,1,1)
    if period=='week':return max(first,day-timedelta(days=(day.weekday()+1)%7))
    if period=='month':return day.replace(day=1)
    if period in ('year','up_to_date'):return first
    raise ValueError('Choose a Statistics period.')


def current_year_periods(today):
    first=date(today.year,1,1)
    start=first
    while start<=today:
        end=min(today,start+timedelta(days=(5-start.weekday())%7))
        yield 'week',start,end
        if end==today:break
        start=end+timedelta(days=1)
    for month in range(1,today.month+1):
        start=date(today.year,month,1)
        yield 'month',start,min(today,date(today.year,month,calendar.monthrange(today.year,month)[1]))
    yield 'year',first,today
    yield 'up_to_date',first,today


class StatisticsService:
    def __init__(self, statistics_store, habit_store):
        self.store=statistics_store
        self.habits=habit_store
        self.last_source=None

    def refresh(self, today=None, *, force=False):
        today=today or date.today()
        connection=self.habits.connection
        source=(today,connection.total_changes,connection.execute('PRAGMA data_version').fetchone()[0],
                self.store.connection.execute('PRAGMA data_version').fetchone()[0])
        if not force and source==self.last_source:return
        # Finish the read snapshot before acquiring the shared backup/write lock.
        connection.execute('SAVEPOINT statistics_snapshot')
        try:
            habits=self.habits.list_habits()
            first=date(today.year,1,1)
            records=self.habits.month_records(first,today)
            targets=self.habits.month_targets(first,today)
        finally:
            connection.execute('RELEASE statistics_snapshot')
        daily={}
        for habit in habits:
            day=max(first,habit.created_on)
            while day<=today:
                record=records.get((habit.id,day))
                target=dict(targets[habit.id,day])
                if record:
                    for key in ('kind','goal','goal_mode','goal_max','unit'):
                        if record.get('recorded_'+key) is not None:
                            target[key]=record['recorded_'+key]
                value=record['value'] if record else 0
                met=bool(record) and goal_met(value,target)
                numeric=target['kind'] in ('quantity','study')
                unit='hours' if target['kind']=='study' else target['unit']
                amount=value/60 if target['kind']=='study' else value
                daily[habit.id,day]=(met,numeric,unit,amount)
                if day==today:break
                day+=timedelta(days=1)
        summaries=[]
        for period,start,end in current_year_periods(today):
            for habit in habits:
                tracked=completed=0;amounts={}
                day=max(start,habit.created_on)
                while day<=end:
                    met,numeric,unit,amount=daily[habit.id,day]
                    tracked+=1;completed+=int(met)
                    if numeric and amount!=0:amounts.setdefault(unit,[]).append(amount)
                    if day==end:break
                    day+=timedelta(days=1)
                averages=[{'unit':unit,'days':len(values),'average':math.fsum(values)/len(values)}
                          for unit,values in sorted(amounts.items())]
                summaries.append({'habit_id':habit.id,'period':period,'period_start':start.isoformat(),
                                  'period_end':end.isoformat(),'completed':completed,'tracked':tracked,
                                  'completion_percent':100*completed/tracked if tracked else None,
                                  'numeric_averages':averages})
        self.store.replace_summaries(today,summaries)
        self.last_source=source
