"""Disposable current-year summaries; original habit history stays in Habits."""
import json
import math
from datetime import date

from .calendar_store import StoreError, database_path
from .sqlite_store import SQLiteStore

# Accept older archives; new calculations only generate week/month/year rows.
PERIODS = ('week', 'month', 'year', 'up_to_date')


class StatisticsStore(SQLiteStore):
    def __init__(self, path=None):
        super().__init__(path or database_path().with_name('statistics.sqlite3'))

    def _migrate(self):
        version = self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables = {row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0,1) or (version == 0 and tables):
            raise StoreError('Unsupported Statistics database; the file has not been reset.')
        if version == 1:
            required = {
                'statistics_state': {'id','calendar_year','calculated_on'},
                'habit_statistics': {'habit_id','period','period_start','period_end','completed','tracked','completion_percent','numeric_averages'},
            }
            for table, columns in required.items():
                if not columns <= {row[1] for row in self.connection.execute(f'PRAGMA table_info({table})')}:
                    raise StoreError(f'Incomplete Statistics schema ({table}); no data was reset.')
            return
        # Reclaim freed summary pages automatically at the annual reset.
        self.connection.execute('PRAGMA auto_vacuum=FULL')
        with self.transaction():
            self.connection.execute('''CREATE TABLE statistics_state (
                id INTEGER PRIMARY KEY CHECK(id=1), calendar_year INTEGER NOT NULL,
                calculated_on TEXT NOT NULL)''')
            self.connection.execute('''CREATE TABLE habit_statistics (
                habit_id TEXT NOT NULL,
                period TEXT NOT NULL CHECK(period IN ('week','month','year','up_to_date')),
                period_start TEXT NOT NULL, period_end TEXT NOT NULL,
                completed INTEGER NOT NULL CHECK(completed>=0),
                tracked INTEGER NOT NULL CHECK(tracked>=completed),
                completion_percent REAL CHECK(completion_percent BETWEEN 0 AND 100),
                numeric_averages TEXT NOT NULL,
                PRIMARY KEY(habit_id,period,period_start))''')
            self.connection.execute('PRAGMA user_version=1')

    def replace_summaries(self, today, summaries):
        """Replace only derived summaries, including clearing the previous year."""
        with self.transaction():
            self.connection.execute('DELETE FROM habit_statistics')
            self.connection.executemany('''INSERT INTO habit_statistics
                (habit_id,period,period_start,period_end,completed,tracked,completion_percent,numeric_averages)
                VALUES(?,?,?,?,?,?,?,?)''', [
                    (row['habit_id'],row['period'],row['period_start'],row['period_end'],
                     row['completed'],row['tracked'],row['completion_percent'],json.dumps(row['numeric_averages'],allow_nan=False))
                    for row in summaries])
            self.connection.execute('''INSERT INTO statistics_state VALUES(1,?,?)
                ON CONFLICT(id) DO UPDATE SET calendar_year=excluded.calendar_year,calculated_on=excluded.calculated_on''',
                (today.year,today.isoformat()))

    def summaries(self, period, start):
        result = {}
        for row in self.connection.execute('SELECT * FROM habit_statistics WHERE period=? AND period_start=?',(period,start.isoformat())):
            item=dict(row)
            item['numeric_averages']=json.loads(item['numeric_averages'])
            result[item['habit_id']]=item
        return result

    def completion_trend(self,period,habit_id=None):
        """Current-year period totals; combined percentages weight tracked habit-days."""
        if period not in ('week','month'):raise ValueError('Choose weekly or monthly plots.')
        state=self.connection.execute('SELECT calendar_year FROM statistics_state WHERE id=1').fetchone()
        if state is None:return []
        sql='''SELECT period_start,period_end,sum(completed) AS completed,sum(tracked) AS tracked
               FROM habit_statistics WHERE period=? AND substr(period_start,1,4)=?'''
        args=[period,str(state[0])]
        if habit_id is not None:sql+=' AND habit_id=?';args.append(habit_id)
        sql+=' GROUP BY period_start,period_end ORDER BY period_start'
        return [{'start':date.fromisoformat(row['period_start']),'end':date.fromisoformat(row['period_end']),
                 'completed':row['completed'],'tracked':row['tracked'],
                 'percent':100*row['completed']/row['tracked'] if row['tracked'] else None}
                for row in self.connection.execute(sql,args)]

    def validate(self):
        """Validate archive contents without changing retention or personal logs."""
        states=self.connection.execute('SELECT * FROM statistics_state').fetchall()
        if not states:
            if self.connection.execute('SELECT 1 FROM habit_statistics').fetchone():
                raise StoreError('Statistics summaries are missing their year.')
            return
        state=states[0];today=date.fromisoformat(state['calculated_on'])
        if len(states)!=1 or today.year!=state['calendar_year']:
            raise StoreError('Invalid Statistics year.')
        for row in self.connection.execute('SELECT * FROM habit_statistics'):
            start=date.fromisoformat(row['period_start']);end=date.fromisoformat(row['period_end'])
            percent=row['completion_percent']
            if start.year!=today.year or not start<=end<=today or row['period'] not in PERIODS:
                raise StoreError('Statistics contains data outside its saved calendar year.')
            if type(row['tracked']) is not int or type(row['completed']) is not int or not 0<=row['completed']<=row['tracked']:
                raise StoreError('Invalid Statistics counts.')
            expected=100*row['completed']/row['tracked'] if row['tracked'] else None
            if (percent is None)!=(expected is None) or (percent is not None and (not math.isfinite(percent) or not math.isclose(percent,expected))):
                raise StoreError('Invalid Statistics percentage.')
            averages=json.loads(row['numeric_averages'])
            if not isinstance(averages,list):raise StoreError('Invalid Statistics averages.')
            for average in averages:
                if (not isinstance(average,dict) or not isinstance(average.get('unit'),str)
                        or type(average.get('days')) is not int or not 0<average['days']<=row['tracked']
                        or not isinstance(average.get('average'),(int,float)) or not math.isfinite(average['average']) or average['average']<0):
                    raise StoreError('Invalid Statistics average.')
