"""Macro Tracker foods, dated entries, and goals in its owned SQLite file."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import math
from uuid import uuid4

from .calendar_store import StoreError, database_path
from .sqlite_store import SQLiteStore

MACRO_SCHEMA_VERSION = 1
DEFAULT_GOALS = (1900.0, 2100.0, 152.0, 20.0)

# Food values and serving labels copied from the attached Macro Database sheet.
INITIAL_FOODS = (
    ("Alani, Witches Brew (1 Can)",10,0,0),
    ("Bacon, Costco Pre-Cooked (1 Slice)",40,4,0),
    ("Banana",105,1,0),
    ("Beef Stick, Chomps (1 Stick)",100,10,0),
    ("Breakfast Burrito, Chick-Fil-A Chicken (1 Burrito)",700,34,2),
    ("Buffalo Sauce, Chick-Fil-A (1 Packet)",40,0,0),
    ("Candy, Milky Way (Fun Size)",80,1,10),
    ("Candy, Smarties Squashie (1 Piece)",14,0,3),
    ("Chicken Nugget, Chick-Fil-A Breaded (1 Nugget)",32,3,0),
    ("Chips, Takis (1 Chip)",12,0,0),
    ("Chips, Takis (56.7g Bag)",290,3,1),
    ("Clementine",35,1,0),
    ("Egg",72,6,0),
    ("Fries, Chick-Fil-A (Medium)",360,5,0),
    ("Frosted Lemonade, Chick-Fil-A (Small)",330,6,45),
    ("Goodles, Down the Hatch (1 Box)",280,14,0),
    ("Hash Browns, Chick-Fil-A (Large)",420,4,0),
    ("Monster, White (1 Can)",10,0,0),
    ("Pizza, Little Caesar's Cheesy Garlic (1 Slice)",294,12,1),
    ("Pizza, Little Caesar's Deep Dish Pepperoni (1 Slice)",350,16,3),
    ("Pizza, Little Caesar's Pepperoni (1 Slice)",280,13,1),
    ("Powerade (Medium)",130,0,34),
    ("Pretzels, Rold Gold (56.7g Bag)",230,6,0),
    ("Protein Shake, Fairlife Nutrition Plan",150,30,0),
    ("Protein Shake, Nutri (1 Can)",150,30,0),
    ("Salad, BYU Creamery Cobb (1 Container)",580,49,1),
    ("Salad, Costa Vida Sweet Pork (Regular)",1370,44,18),
    ("Sauce, Chick-Fil-A (1 Packet)",140,0,6),
    ("Smoothie, Roxberry Ocean Breeze + Soy Protein (24 oz)",270,9,15),
    ("Soda, Coke Zero (1 Can)",0,0,0),
    ("Soda, Diet A&W Cream (1 Can)",0,0,0),
    ("Soda, Diet Mountain Dew (1 Can)",0,0,0),
    ("Sunshine Egg, Homemade (1 Slice)",260,11,0),
    ("Taco, Homemade Salsa Chicken (1 Taco)",550,38,1),
    ("Yoggies, Nature's Garden (20g Pack)",80,0,7),
)


@dataclass(frozen=True)
class MacroGoals:
    calories_min: float
    calories_max: float
    protein_min: float
    added_sugar_max: float


@dataclass(frozen=True)
class Food:
    id: str
    name: str
    calories: float
    protein: float
    added_sugar: float


@dataclass(frozen=True)
class FoodEntry:
    id: str
    log_date: date
    food_id: str | None
    food_name: str
    calories: float
    protein: float
    added_sugar: float
    servings: float


def macro_database_path():
    return database_path().with_name('macro_tracker.sqlite3')


class MacroStore(SQLiteStore):
    def __init__(self, path=None):
        super().__init__(path or macro_database_path())

    def _migrate(self):
        version = self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables = {r[0] for r in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version > MACRO_SCHEMA_VERSION or (version == 0 and tables):
            raise StoreError('Unsupported Macro Tracker database. The existing file was not changed.')
        if version == 1:
            required = {
                'macro_foods': {'id','name','calories','protein','added_sugar','created_at','updated_at'},
                'macro_entries': {'id','log_date','food_id','food_name','calories','protein','added_sugar','servings','created_at','updated_at'},
                'macro_goals': {'effective_date','calories_min','calories_max','protein_min','added_sugar_max'},
                'macro_habit_links': {'metric','habit_id'},
            }
            for table, columns in required.items():
                if not columns <= {r[1] for r in self.connection.execute(f'PRAGMA table_info({table})')}:
                    raise StoreError(f'Incomplete Macro Tracker schema ({table}); no data was reset.')
            return
        with self.transaction():
            self.connection.execute("""CREATE TABLE macro_foods (
                id TEXT PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(trim(name)!=''),
                calories REAL NOT NULL CHECK(calories>=0), protein REAL NOT NULL CHECK(protein>=0),
                added_sugar REAL NOT NULL CHECK(added_sugar>=0),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
            )""")
            self.connection.execute("""CREATE TABLE macro_entries (
                id TEXT PRIMARY KEY, log_date TEXT NOT NULL, food_id TEXT REFERENCES macro_foods(id) ON DELETE SET NULL,
                food_name TEXT NOT NULL CHECK(trim(food_name)!=''), calories REAL NOT NULL CHECK(calories>=0),
                protein REAL NOT NULL CHECK(protein>=0), added_sugar REAL NOT NULL CHECK(added_sugar>=0),
                servings REAL NOT NULL CHECK(servings>0),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
            )""")
            self.connection.execute('CREATE INDEX macro_entry_dates ON macro_entries(log_date)')
            self.connection.execute("""CREATE TABLE macro_goals (
                effective_date TEXT PRIMARY KEY, calories_min REAL NOT NULL CHECK(calories_min>=0),
                calories_max REAL NOT NULL CHECK(calories_max>=calories_min),
                protein_min REAL NOT NULL CHECK(protein_min>=0), added_sugar_max REAL NOT NULL CHECK(added_sugar_max>=0)
            )""")
            self.connection.execute("""CREATE TABLE macro_habit_links (
                metric TEXT PRIMARY KEY CHECK(metric IN ('calories','protein','added_sugar')),
                habit_id TEXT NOT NULL UNIQUE
            )""")
            self.connection.executemany(
                'INSERT INTO macro_foods(id,name,calories,protein,added_sugar) VALUES(?,?,?,?,?)',
                [(uuid4().hex,*row) for row in INITIAL_FOODS])
            self.connection.execute('INSERT INTO macro_goals VALUES(?,?,?,?,?)',
                                    (date.min.isoformat(), *DEFAULT_GOALS))
            self.connection.execute(f'PRAGMA user_version={MACRO_SCHEMA_VERSION}')

    @staticmethod
    def _date_key(day):
        if not isinstance(day, date) or isinstance(day, datetime):
            raise ValueError('Select a valid date.')
        return day.isoformat()

    @staticmethod
    def validate_editable_day(day, today=None):
        today = today or date.today()
        if day not in (today, today - timedelta(days=1)):
            raise ValueError('Only today and yesterday can be edited.')

    @staticmethod
    def _number(value, label, *, positive=False):
        value = float(value)
        if not math.isfinite(value) or value < 0 or (positive and value == 0):
            raise ValueError(f'Enter a valid {label}.')
        return value

    def list_foods(self, search=''):
        query = search.strip()
        if query:
            rows = self.connection.execute(
                "SELECT * FROM macro_foods WHERE name LIKE ? ESCAPE '\\' COLLATE NOCASE ORDER BY name",
                ('%' + query.replace('\\','\\\\').replace('%','\\%').replace('_','\\_') + '%',))
        else:
            rows = self.connection.execute('SELECT * FROM macro_foods ORDER BY name')
        return [Food(r['id'],r['name'],r['calories'],r['protein'],r['added_sugar']) for r in rows]

    def get_food(self, food_id):
        row = self.connection.execute('SELECT * FROM macro_foods WHERE id=?',(food_id,)).fetchone()
        return Food(row['id'],row['name'],row['calories'],row['protein'],row['added_sugar']) if row else None

    def add_food(self, name, calories, protein, added_sugar):
        name=name.strip()
        if not name:raise ValueError('Enter a food name and serving.')
        values=(self._number(calories,'calories'),self._number(protein,'protein'),self._number(added_sugar,'added sugar'))
        ident=uuid4().hex
        try:
            with self.transaction():
                self.connection.execute('INSERT INTO macro_foods(id,name,calories,protein,added_sugar) VALUES(?,?,?,?,?)',(ident,name,*values))
        except Exception as exc:
            if 'UNIQUE' in str(exc).upper():raise ValueError('A food with that name is already saved.') from exc
            raise
        return self.get_food(ident)

    def update_food(self, food_id, name, calories, protein, added_sugar):
        name=name.strip()
        if not name:raise ValueError('Enter a food name and serving.')
        values=(self._number(calories,'calories'),self._number(protein,'protein'),self._number(added_sugar,'added sugar'))
        try:
            with self.transaction():
                result=self.connection.execute("""UPDATE macro_foods SET name=?,calories=?,protein=?,added_sugar=?,
                    updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?""",(name,*values,food_id))
                if result.rowcount!=1:raise ValueError('This food is no longer available.')
        except Exception as exc:
            if 'UNIQUE' in str(exc).upper():raise ValueError('A food with that name is already saved.') from exc
            raise
        return self.get_food(food_id)

    def delete_food(self, food_id):
        with self.transaction():
            result=self.connection.execute('DELETE FROM macro_foods WHERE id=?',(food_id,))
            if result.rowcount!=1:raise ValueError('This food is no longer available.')

    def entries_for_date(self, day):
        rows=self.connection.execute('SELECT * FROM macro_entries WHERE log_date=? ORDER BY created_at,id',(self._date_key(day),))
        return [FoodEntry(r['id'],date.fromisoformat(r['log_date']),r['food_id'],r['food_name'],r['calories'],r['protein'],r['added_sugar'],r['servings']) for r in rows]

    @staticmethod
    def _entry_totals(entries):
        return {key: math.fsum(getattr(entry,key)*entry.servings for entry in entries)
                for key in ('calories','protein','added_sugar')}

    def totals_for_date(self, day):
        return self._entry_totals(self.entries_for_date(day))

    def goals_for_date(self, day):
        row=self.connection.execute('SELECT * FROM macro_goals WHERE effective_date<=? ORDER BY effective_date DESC LIMIT 1',(self._date_key(day),)).fetchone()
        if row is None:
            row=self.connection.execute('SELECT * FROM macro_goals ORDER BY effective_date LIMIT 1').fetchone()
        if row is None:raise StoreError('Macro goals are missing; saved data was not replaced.')
        return MacroGoals(row['calories_min'],row['calories_max'],row['protein_min'],row['added_sugar_max'])

    def goal_history(self):
        return [dict(r) for r in self.connection.execute('SELECT * FROM macro_goals ORDER BY effective_date')]

    def add_entry(self, day, food, servings=1):
        self.validate_editable_day(day)
        servings=self._number(servings,'serving amount',positive=True)
        if not isinstance(food,Food):raise ValueError('Choose a saved food.')
        return FoodEntry(uuid4().hex,day,food.id,food.name,food.calories,food.protein,food.added_sugar,servings)

    def write_entry(self, entry):
        self.validate_editable_day(entry.log_date)
        with self.transaction():
            self.connection.execute("""INSERT INTO macro_entries(id,log_date,food_id,food_name,calories,protein,added_sugar,servings)
                VALUES(?,?,?,?,?,?,?,?)""",(entry.id,self._date_key(entry.log_date),entry.food_id,entry.food_name,entry.calories,entry.protein,entry.added_sugar,entry.servings))

    def save_entries(self, day, entries):
        self.validate_editable_day(day)
        for entry in entries:
            self.validate_editable_day(entry.log_date)
            if entry.log_date!=day:raise ValueError('Food entry date does not match the selected day.')
            self._number(entry.servings,'serving amount',positive=True)
        with self.transaction():
            for entry in entries:
                self.connection.execute("""INSERT INTO macro_entries(id,log_date,food_id,food_name,calories,protein,added_sugar,servings)
                    VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                    food_id=excluded.food_id,food_name=excluded.food_name,calories=excluded.calories,
                    protein=excluded.protein,added_sugar=excluded.added_sugar,servings=excluded.servings,
                    updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')""",
                    (entry.id,self._date_key(day),entry.food_id,entry.food_name,entry.calories,entry.protein,entry.added_sugar,entry.servings))

    def remove_entry(self, entry_id, day):
        self.validate_editable_day(day)
        with self.transaction():
            result=self.connection.execute('DELETE FROM macro_entries WHERE id=? AND log_date=?',(entry_id,self._date_key(day)))
            if result.rowcount!=1:raise ValueError('This food entry is no longer available.')

