"""Macro Tracker tab: daily food log, saved foods, and adjustable goals."""
from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QInputDialog, QLineEdit, QListWidget, QMessageBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from .calendar_app import button, label
from .macro_store import MacroGoals
from .number_format import MeasurementEditor, measurement


class FoodEditor(QDialog):
    def __init__(self, parent, food=None):
        super().__init__(parent)
        self.setWindowTitle('Edit saved food' if food else 'Add saved food')
        form=QFormLayout(self)
        self.name=QLineEdit(food.name if food else '')
        self.calories=MeasurementEditor();self.protein=MeasurementEditor();self.sugar=MeasurementEditor()
        for editor in (self.calories,self.protein,self.sugar):editor.setMinimum(0)
        if food:
            self.calories.load(food.calories);self.protein.load(food.protein);self.sugar.load(food.added_sugar)
        form.addRow('Name and serving',self.name)
        form.addRow('Calories',self.calories)
        form.addRow('Protein (g)',self.protein)
        form.addRow('Added sugar (g)',self.sugar)
        controls=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(self.accept);controls.rejected.connect(self.reject);form.addRow(controls)


class OneOffEntryDialog(FoodEditor):
    def __init__(self,panel):
        super().__init__(panel)
        self.panel=panel;self.day=panel.day
        self.setWindowTitle('Add one-off entry')
        self.setMinimumWidth(440)
        form=self.layout()
        form.insertRow(0,label(f'Log to {self.day:%b %d, %Y} without adding to saved foods.\nEnter macros for one serving; the serving amount scales them.'))
        self.servings=MeasurementEditor();self.servings.setMinimum(0.01);self.servings.load(1)
        form.insertRow(form.rowCount()-1,'Servings',self.servings)
        self.error=label('');form.insertRow(form.rowCount()-1,self.error)

    def accept(self):
        try:
            self.panel.service.add_one_off_entry(self.day,self.name.text(),self.calories.precise_value(),
                self.protein.precise_value(),self.sugar.precise_value(),self.servings.precise_value())
        except self.panel.host.errors as error:
            self.error.setText(str(error));return
        super().accept()


class FoodDatabaseDialog(QDialog):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel=panel
        self.setWindowTitle('Saved foods')
        self.resize(650,500)
        layout=QVBoxLayout(self)
        self.search=QLineEdit();self.search.setPlaceholderText('Search saved foods')
        self.foods=QListWidget()
        layout.addWidget(self.search);layout.addWidget(self.foods,1)
        row=QHBoxLayout()
        for text,fn in (('Add food',self.add),('Edit selected',self.edit),('Delete selected',self.delete)):
            row.addWidget(button(text,fn))
        layout.addLayout(row);layout.addWidget(button('Done',self.accept))
        self.search.textChanged.connect(self.refresh)
        self.rows=[];self.refresh()

    def refresh(self):
        self.foods.clear();self.rows=self.panel.service.macro_store.list_foods(self.search.text())
        for food in self.rows:
            self.foods.addItem(f'{food.name}  •  {measurement(food.calories)} cal  •  {measurement(food.protein)} g protein  •  {measurement(food.added_sugar)} g sugar')

    def selected(self):
        row=self.foods.currentRow()
        return self.rows[row] if 0<=row<len(self.rows) else None

    def add(self):
        editor=FoodEditor(self)
        if editor.exec()!=QDialog.DialogCode.Accepted:return
        try:self.panel.service.macro_store.add_food(editor.name.text(),editor.calories.precise_value(),editor.protein.precise_value(),editor.sugar.precise_value())
        except Exception as exc:
            QMessageBox.warning(self,'Food not saved',str(exc));return
        self.refresh();self.panel.refresh()

    def edit(self):
        food=self.selected()
        if food is None:return
        editor=FoodEditor(self,food)
        if editor.exec()!=QDialog.DialogCode.Accepted:return
        try:self.panel.service.macro_store.update_food(food.id,editor.name.text(),editor.calories.precise_value(),editor.protein.precise_value(),editor.sugar.precise_value())
        except Exception as exc:
            QMessageBox.warning(self,'Food not saved',str(exc));return
        self.refresh();self.panel.refresh()

    def delete(self):
        food=self.selected()
        if food is None:return
        answer=QMessageBox.question(self,'Delete saved food',f'Delete “{food.name}” from saved foods? Existing logs keep their recorded values.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if answer!=QMessageBox.StandardButton.Yes:return
        try:self.panel.service.macro_store.delete_food(food.id)
        except Exception as exc:
            QMessageBox.warning(self,'Food not deleted',str(exc));return
        self.refresh();self.panel.refresh()


class MacroTrackerPanel(QWidget):
    def __init__(self, host, service):
        super().__init__()
        self.host=host;self.service=service;self.day=date.today();self.food_rows=[];self.entry_rows=[]
        self.observed_day=self.day
        root=QVBoxLayout(self);root.setContentsMargins(0,0,0,0);root.setSpacing(10)
        heading=QHBoxLayout();title=label('Macro Tracker');title.setObjectName('heading');heading.addWidget(title,1)
        heading.addWidget(button('Database path',self.show_path));root.addLayout(heading)
        dates=QHBoxLayout()
        dates.addWidget(button('Yesterday',lambda:self.select_day(date.today()-timedelta(days=1))))
        dates.addWidget(button('Today',lambda:self.select_day(date.today())))
        self.day_label=label('');self.day_label.setAlignment(Qt.AlignmentFlag.AlignCenter);dates.addWidget(self.day_label,1)
        root.addLayout(dates)
        goals=QGroupBox('Daily goals');goal_layout=QHBoxLayout(goals)
        self.cal_min=MeasurementEditor();self.cal_max=MeasurementEditor();self.protein_goal=MeasurementEditor();self.sugar_goal=MeasurementEditor()
        for control in (self.cal_min,self.cal_max,self.protein_goal,self.sugar_goal):control.setMinimum(0)
        for title,control in (('Calories min',self.cal_min),('Calories max',self.cal_max),('Protein min (g)',self.protein_goal),('Added sugar max (g)',self.sugar_goal)):
            col=QVBoxLayout();col.addWidget(label(title));col.addWidget(control);goal_layout.addLayout(col)
        self.save_goals_button=button('Save goals',self.save_goals)
        goal_layout.addWidget(self.save_goals_button);root.addWidget(goals)
        self.summary=label('');root.addWidget(self.summary)
        foodbox=QGroupBox('Log food');food_layout=QVBoxLayout(foodbox)
        searchrow=QHBoxLayout();self.search=QLineEdit();self.search.setPlaceholderText('Search saved foods')
        searchrow.addWidget(self.search,1)
        self.one_off_button=button('Add one-off…',self.add_one_off_entry)
        self.one_off_button.setToolTip('Log a food to this day without adding it to the searchable saved-food list.')
        searchrow.addWidget(self.one_off_button);searchrow.addWidget(button('Manage foods…',self.manage_foods));food_layout.addLayout(searchrow)
        pickrow=QHBoxLayout();self.results=QComboBox();self.amount=MeasurementEditor();self.amount.setMinimum(0.01);self.amount.load(1)
        self.amount.setToolTip('Serving amount; 1.00 equals the food’s listed serving.')
        self.add_entry_button=button('Add to day',self.add_entry)
        pickrow.addWidget(self.results,1);pickrow.addWidget(label('Servings'));pickrow.addWidget(self.amount);pickrow.addWidget(self.add_entry_button);food_layout.addLayout(pickrow)
        root.addWidget(foodbox)
        self.search.textChanged.connect(self.refresh_food_results)
        self.entries=QTableWidget(0,5);self.entries.setHorizontalHeaderLabels(['Food','Amount','Calories','Protein','Added sugar'])
        header=self.entries.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        for column in range(1,5):
            header.setSectionResizeMode(column,QHeaderView.ResizeMode.ResizeToContents)
        self.entries.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows);self.entries.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self.entries,1)
        actions=QHBoxLayout();actions.addStretch()
        actions.addWidget(button('Edit amount',self.edit_entry));actions.addWidget(button('Delete entry',self.delete_entry));root.addLayout(actions)
        self.refresh()

    def show_path(self):
        QMessageBox.information(self,self.service.macro_store.path.name,str(self.service.macro_store.path))

    def select_day(self,day):
        if day not in (date.today(),date.today()-timedelta(days=1)):return
        self.day=day;self.refresh()

    def follow_day(self,today):
        if today!=self.observed_day:
            self.observed_day=today
            self.day=today

    def save_goals(self):
        goals=MacroGoals(self.cal_min.precise_value(),self.cal_max.precise_value(),self.protein_goal.precise_value(),self.sugar_goal.precise_value())
        try:self.service.set_goals(goals)
        except Exception as exc:QMessageBox.warning(self,'Goals not saved',str(exc));return
        self.host.refresh_all();self.refresh()

    def refresh_food_results(self):
        selected=self.results.currentData()
        self.results.clear();self.food_rows=self.service.macro_store.list_foods(self.search.text())
        for food in self.food_rows:
            self.results.addItem(f'{food.name}  •  {measurement(food.calories)} cal / {measurement(food.protein)} g protein / {measurement(food.added_sugar)} g sugar',food.id)
        if selected is not None:
            index=self.results.findData(selected)
            if index>=0:self.results.setCurrentIndex(index)

    def add_entry(self):
        ident=self.results.currentData()
        food=self.service.macro_store.get_food(ident) if ident else None
        if food is None:return
        try:self.service.add_entry(self.day,food,self.amount.precise_value())
        except Exception as exc:QMessageBox.warning(self,'Entry not saved',str(exc));return
        self.host.refresh_all();self.refresh()

    def selected_entry(self):
        row=self.entries.currentRow()
        return self.entry_rows[row] if 0<=row<len(self.entry_rows) else None

    def add_one_off_entry(self):
        if OneOffEntryDialog(self).exec()!=QDialog.DialogCode.Accepted:return
        self.host.refresh_all();self.refresh()

    def edit_entry(self):
        entry=self.selected_entry()
        if entry is None:return
        amount,ok=QInputDialog.getDouble(self,'Edit food amount','Servings',entry.servings,0.01,100000,2)
        if not ok:return
        try:self.service.update_entry(entry.id,entry.log_date,amount)
        except Exception as exc:QMessageBox.warning(self,'Entry not saved',str(exc));return
        self.host.refresh_all();self.refresh()

    def delete_entry(self):
        entry=self.selected_entry()
        if entry is None:return
        if QMessageBox.question(self,'Delete food entry',f'Delete “{entry.food_name}” from {entry.log_date:%b %d, %Y}?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        try:self.service.delete_entry(entry.id,entry.log_date)
        except Exception as exc:QMessageBox.warning(self,'Entry not deleted',str(exc));return
        self.host.refresh_all();self.refresh()

    def manage_foods(self):
        FoodDatabaseDialog(self).exec()

    def refresh(self):
        if not hasattr(self,'entries'):return
        self.follow_day(date.today())
        self.day_label.setText(self.day.strftime('%A, %B %d, %Y'))
        goals=self.service.macro_store.goals_for_date(self.day)
        for control,value in ((self.cal_min,goals.calories_min),(self.cal_max,goals.calories_max),(self.protein_goal,goals.protein_min),(self.sugar_goal,goals.added_sugar_max)):control.load(value)
        can_change_goals=self.day==date.today()
        for control in (self.cal_min,self.cal_max,self.protein_goal,self.sugar_goal,self.save_goals_button):control.setEnabled(can_change_goals)
        self.refresh_food_results()
        self.entry_rows=self.service.macro_store.entries_for_date(self.day)
        self.entries.setRowCount(len(self.entry_rows))
        totals=self.service.macro_store._entry_totals(self.entry_rows)
        for row,entry in enumerate(self.entry_rows):
            values=(entry.food_name,measurement(entry.servings),measurement(entry.calories*entry.servings),measurement(entry.protein*entry.servings),measurement(entry.added_sugar*entry.servings))
            for col,value in enumerate(values):
                item=QTableWidgetItem(value);item.setTextAlignment(Qt.AlignmentFlag.AlignLeft if col==0 else Qt.AlignmentFlag.AlignCenter);self.entries.setItem(row,col,item)
        if self.entry_rows:
            calories_ok=goals.calories_min<=totals['calories']<=goals.calories_max
            protein_ok=totals['protein']>=goals.protein_min
            sugar_ok=totals['added_sugar']<=goals.added_sugar_max
            calorie_progress=100*totals['calories']/goals.calories_min if goals.calories_min else 100
            protein_progress=100*totals['protein']/goals.protein_min if goals.protein_min else 100
            sugar_progress=100*totals['added_sugar']/goals.added_sugar_max if goals.added_sugar_max else (100 if totals['added_sugar']==0 else 0)
            self.summary.setText(f"Calories {measurement(totals['calories'])} / {measurement(goals.calories_min)}–{measurement(goals.calories_max)} ({measurement(calorie_progress)}%) {'✓' if calories_ok else '×'}   •   Protein {measurement(totals['protein'])} / ≥ {measurement(goals.protein_min)} g ({measurement(protein_progress)}%) {'✓' if protein_ok else '×'}   •   Added sugar {measurement(totals['added_sugar'])} / ≤ {measurement(goals.added_sugar_max)} g ({measurement(sugar_progress)}%) {'✓' if sugar_ok else '×'}")
        else:
            self.summary.setText(f"No food entries   •   Goals: {measurement(goals.calories_min)}–{measurement(goals.calories_max)} calories, ≥ {measurement(goals.protein_min)} g protein, ≤ {measurement(goals.added_sugar_max)} g added sugar")
        self.add_entry_button.setEnabled(self.day in (date.today(),date.today()-timedelta(days=1)))
        self.one_off_button.setEnabled(self.add_entry_button.isEnabled())
