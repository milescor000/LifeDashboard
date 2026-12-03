"""Coordinate Macro Tracker records with the existing Habits-owned goals."""
from contextlib import contextmanager
from datetime import date
from uuid import uuid4

from .calendar_store import StoreError
from .habit_store import HabitStore
from .macro_store import FoodEntry, MacroGoals, MacroStore
from .sqlite_store import data_write_lock


class MacroService:
    def __init__(self, macro_store: MacroStore, habit_store: HabitStore):
        self.macro_store=macro_store
        self.habit_store=habit_store
        self.connection=macro_store.connection
        attached={row[1] for row in self.connection.execute('PRAGMA database_list')}
        if 'habits_db' not in attached:
            self.connection.execute('ATTACH DATABASE ? AS habits_db',(str(habit_store.path),))
        self.links=self._ensure_links()
        self._align_current_goals()
        self._sync_existing_day(date.today())
        self._sync_existing_day(date.today().fromordinal(date.today().toordinal()-1))

    def _ensure_links(self):
        rows={r['metric']:r['habit_id'] for r in self.connection.execute('SELECT metric,habit_id FROM macro_habit_links')}
        valid=all(self.habit_store.connection.execute('SELECT 1 FROM habit_definitions WHERE id=?',(ident,)).fetchone() for ident in rows.values())
        if len(rows)==3 and valid:return rows
        definitions=self.habit_store.ensure_macro_habits(None)
        linked={metric:habit.id for metric,habit in definitions.items()}
        with self.macro_store.transaction():
            self.connection.execute('DELETE FROM macro_habit_links')
            self.connection.executemany('INSERT INTO macro_habit_links(metric,habit_id) VALUES(?,?)',linked.items())
        return linked

    @staticmethod
    def _goal_values(goals):
        return {
            'calories':(goals.calories_min,'range',goals.calories_max,'calories'),
            'protein':(goals.protein_min,'min',None,'g'),
            'added_sugar':(goals.added_sugar_max,'max',None,'g added sugar'),
        }

    def _align_current_goals(self):
        today=date.today();goals=self.macro_store.goals_for_date(today)
        needs_update=False
        for metric,ident in self.links.items():
            row=self.habit_store.connection.execute('SELECT kind,goal,goal_mode,goal_max,unit FROM habit_targets WHERE habit_id=? AND effective_date<=? ORDER BY effective_date DESC LIMIT 1',(ident,today.isoformat())).fetchone()
            expected=self._goal_values(goals)[metric]
            if row is None or tuple(row[key] for key in ('goal','goal_mode','goal_max','unit')) != expected or row['kind']!='quantity':
                needs_update=True
        if needs_update:
            with self._write():
                self._apply_targets(goals,today)

    @contextmanager
    def _write(self):
        with data_write_lock(self.macro_store.path):
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                yield self.connection
                self.connection.execute('COMMIT')
            except Exception:
                if self.connection.in_transaction:self.connection.execute('ROLLBACK')
                raise

    def _apply_targets(self,goals,effective_date):
        HabitStore.apply_macro_targets(self.connection,self.links,goals,effective_date)

    def _sync_existing_day(self,day):
        today=date.today()
        if day not in (today,today.fromordinal(today.toordinal()-1)):
            return
        entries=self.macro_store.entries_for_date(day)
        totals=self.macro_store._entry_totals(entries)
        if not entries:return
        with self._write():
            HabitStore.sync_macro_values(self.connection,self.links,day,totals,True,self.macro_store.goals_for_date(day))

    def _entries_and_totals(self,day):
        rows=self.connection.execute('SELECT * FROM macro_entries WHERE log_date=? ORDER BY created_at,id',(day.isoformat(),)).fetchall()
        entries=[FoodEntry(r['id'],day,r['food_id'],r['food_name'],r['calories'],r['protein'],r['added_sugar'],r['servings']) for r in rows]
        return entries,self.macro_store._entry_totals(entries)

    def _sync(self,day):
        entries,totals=self._entries_and_totals(day)
        HabitStore.sync_macro_values(self.connection,self.links,day,totals,bool(entries),self.macro_store.goals_for_date(day))

    def add_entry(self,day,food,servings=1):
        self.macro_store.validate_editable_day(day)
        servings=self.macro_store._number(servings,'serving amount',positive=True)
        current=self.macro_store.get_food(food.id)
        if current is None:raise ValueError('Choose a saved food.')
        entry=FoodEntry(uuid4().hex,day,current.id,current.name,current.calories,current.protein,current.added_sugar,servings)
        return self._save_entry(entry)

    def add_one_off_entry(self,day,name,calories,protein,added_sugar,servings=1):
        self.macro_store.validate_editable_day(day)
        name=name.strip()
        if not name:raise ValueError('Enter a food name.')
        values=tuple(self.macro_store._number(value,label) for value,label in (
            (calories,'calories'),(protein,'protein'),(added_sugar,'added sugar')))
        servings=self.macro_store._number(servings,'serving amount',positive=True)
        return self._save_entry(FoodEntry(uuid4().hex,day,None,name,*values,servings))

    def _save_entry(self,entry):
        with self._write():
            self.connection.execute('INSERT INTO macro_entries(id,log_date,food_id,food_name,calories,protein,added_sugar,servings) VALUES(?,?,?,?,?,?,?,?)',
                (entry.id,entry.log_date.isoformat(),entry.food_id,entry.food_name,entry.calories,entry.protein,entry.added_sugar,entry.servings))
            self._sync(entry.log_date)
        return entry

    def update_entry(self,entry_id,day,servings):
        self.macro_store.validate_editable_day(day)
        servings=self.macro_store._number(servings,'serving amount',positive=True)
        with self._write():
            result=self.connection.execute("UPDATE macro_entries SET servings=?,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND log_date=?",(servings,entry_id,day.isoformat()))
            if result.rowcount!=1:raise ValueError('This food entry is no longer available.')
            self._sync(day)

    def delete_entry(self,entry_id,day):
        self.macro_store.validate_editable_day(day)
        with self._write():
            result=self.connection.execute('DELETE FROM macro_entries WHERE id=? AND log_date=?',(entry_id,day.isoformat()))
            if result.rowcount!=1:raise ValueError('This food entry is no longer available.')
            self._sync(day)

    def set_goals(self,goals:MacroGoals):
        today=date.today()
        values=(goals.calories_min,goals.calories_max,goals.protein_min,goals.added_sugar_max)
        for value in values:
            self.macro_store._number(value,'goal')
        if goals.calories_max<goals.calories_min:
            raise ValueError('The maximum calorie goal must be at least the minimum.')
        with self._write():
            self.connection.execute('INSERT INTO macro_goals VALUES(?,?,?,?,?) ON CONFLICT(effective_date) DO UPDATE SET calories_min=excluded.calories_min,calories_max=excluded.calories_max,protein_min=excluded.protein_min,added_sugar_max=excluded.added_sugar_max',
                (today.isoformat(),*values))
            self._apply_targets(goals,today)
            # The current date is still editable, so its current totals use the
            # updated thresholds. Yesterday retains its saved target snapshot.
            self._sync(today)
        return goals

