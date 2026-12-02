"""Categorized gifts and independent, immediately persisted purchase plans."""
from decimal import Decimal,InvalidOperation
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView,QComboBox,QDialog,QDialogButtonBox,QFormLayout,
    QGroupBox,QHeaderView,QHBoxLayout,QInputDialog,QLineEdit,QMessageBox,
    QTableWidget,QTableWidgetItem,QTabWidget,QVBoxLayout,QWidget)

from .calendar_app import button,label
from .wishlists_store import MAX_CENTS


def money(cents):
    return f'{Decimal(cents)/100:,.2f}' if cents is not None else 'Not priced'


def parse_money(text):
    if not text.strip():return None
    try:
        if not re.fullmatch(r'(?:[0-9]+(?:\.[0-9]{0,2})?|\.[0-9]{1,2})',text.strip()):raise ValueError
        value=Decimal(text.strip())
        if not value.is_finite() or value<0 or value*100>MAX_CENTS or value*100!=(value*100).to_integral_value():raise ValueError
        return int(value*100)
    except (InvalidOperation,ValueError,OverflowError):
        raise ValueError('Enter a nonnegative amount with at most two decimal places, or leave it blank.') from None


class GiftDialog(QDialog):
    def __init__(self,parent,categories,category_id,item=None,save=None):
        super().__init__(parent);self.setWindowTitle('Edit gift' if item else 'Add gift');self.setMinimumWidth(400)
        self.save=save;self.errors=parent.host.errors
        layout=QFormLayout(self)
        self.title=QLineEdit(item['title'] if item else '')
        self.category=QComboBox()
        for category in categories:self.category.addItem(category['name'],category['id'])
        self.category.setCurrentIndex(self.category.findData(item['category_id'] if item else category_id))
        self.price=QLineEdit('' if item is None or item['price_cents'] is None else f"{Decimal(item['price_cents'])/100:.2f}")
        self.price.setPlaceholderText('Optional, e.g. 24.99')
        layout.addRow('Gift',self.title);layout.addRow('Category',self.category);layout.addRow('Price',self.price)
        self.error=label('');self.error.setWordWrap(True);layout.addRow(self.error)
        controls=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(self.accept);controls.rejected.connect(self.reject);layout.addRow(controls)

    def accept(self):
        try:
            if not self.title.text().strip():raise ValueError('Enter a gift name.')
            self.amount=parse_money(self.price.text())
            if self.save:self.save(self)
        except self.errors as error:self.error.setText(str(error));return
        super().accept()


class WishlistsPanel(QWidget):
    def __init__(self,host):
        super().__init__()
        self.host=host;self.profile=None;self.loading=False;self.budget_dirty=False;self.restoring_categories=False
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(18)
        heading=QHBoxLayout();title=label('Wishlists');title.setObjectName('heading');heading.addWidget(title,1)
        heading.addWidget(button('Database path',lambda:QMessageBox.information(self,'Wishlists database',str(self.store.path))))
        layout.addLayout(heading)
        controls=QHBoxLayout();controls.addWidget(label('Person'))
        self.people=QComboBox();self.people.setAccessibleName('Wishlist person');controls.addWidget(self.people,1)
        self.add_button=button('Add person',self.add_person);controls.addWidget(self.add_button)
        self.delete_button=button('Delete person…',self.delete_person);controls.addWidget(self.delete_button)
        layout.addLayout(controls)
        self.description=label('');layout.addWidget(self.description)
        self.sections=QTabWidget();layout.addWidget(self.sections,1)
        gifts_page=QWidget();gifts_layout=QVBoxLayout(gifts_page);gifts_layout.setContentsMargins(16,18,16,16);gifts_layout.setSpacing(18)
        self.sections.addTab(gifts_page,'Gift ideas')
        category_controls=QHBoxLayout()
        self.add_category_button=button('Add category',self.add_category);category_controls.addWidget(self.add_category_button)
        self.rename_category_button=button('Rename category',self.rename_category);category_controls.addWidget(self.rename_category_button)
        self.delete_category_button=button('Delete category…',self.delete_category);category_controls.addWidget(self.delete_category_button)
        self.category_left=button('‹',lambda:self.move_category(-1));self.category_left.setToolTip('Move category left')
        self.category_right=button('›',lambda:self.move_category(1));self.category_right.setToolTip('Move category right')
        category_controls.addWidget(self.category_left);category_controls.addWidget(self.category_right)
        category_controls.addStretch();category_controls.addWidget(button('Reload lists',lambda:self.refresh()))
        gifts_layout.addLayout(category_controls)
        self.categories=QTabWidget();self.categories.setUsesScrollButtons(True);self.categories.setMinimumHeight(180)
        self.categories.setMovable(True);self.categories.tabBar().tabMoved.connect(self.categories_moved)
        gifts_layout.addWidget(self.categories,1)
        gifts=QHBoxLayout()
        self.add_item_button=button('Add gift',self.add_item);gifts.addWidget(self.add_item_button)
        self.edit_item_button=button('Edit gift',self.edit_item);gifts.addWidget(self.edit_item_button)
        self.delete_item_button=button('Delete gift…',self.delete_item);gifts.addWidget(self.delete_item_button)
        gifts.addStretch();gifts.addWidget(label('Check Budget to plan a purchase.'));gifts_layout.addLayout(gifts)
        self.budget_group=QGroupBox('Purchase budget');budget_layout=QVBoxLayout(self.budget_group)
        budget_controls=QHBoxLayout();budget_controls.addWidget(label('Budget'))
        self.budget_amount=QLineEdit();self.budget_amount.setPlaceholderText('Optional amount');self.budget_amount.setMaximumWidth(170)
        budget_controls.addWidget(self.budget_amount);budget_controls.addWidget(button('Save budget',self.flush))
        self.budget_summary=label('');self.budget_summary.setWordWrap(True);budget_controls.addWidget(self.budget_summary,1)
        budget_layout.addLayout(budget_controls)
        self.budget_table=self.make_table(['Gift','Category','Price']);self.budget_table.setMinimumHeight(90)
        budget_layout.addWidget(self.budget_table,1)
        budget_actions=QHBoxLayout();self.remove_budget_button=button('Remove from budget',self.remove_from_budget)
        budget_actions.addWidget(self.remove_budget_button);budget_actions.addStretch()
        self.purchase_button=button('Purchased',self.purchase);budget_actions.addWidget(self.purchase_button)
        budget_layout.addLayout(budget_actions);self.sections.addTab(self.budget_group,'Budget')
        status=QHBoxLayout();self.status=label('');status.addWidget(self.status,1)
        self.retry_button=button('Retry saving',self.flush);status.addWidget(self.retry_button)
        self.reload_button=button('Reload saved list…',self.reload_saved);status.addWidget(self.reload_button)
        layout.addLayout(status)
        self.people.currentIndexChanged.connect(self.change_person)
        self.budget_amount.textEdited.connect(self.budget_edited)
        self.budget_amount.editingFinished.connect(self.flush)
        self.refresh()

    @staticmethod
    def make_table(headers):
        table=QTableWidget(0,len(headers));table.setHorizontalHeaderLabels(headers)
        table.setStyleSheet('QTableView::indicator {width: 16px; height: 16px; border: 1px solid #b7c6bc; background: #131a16;} '
            'QTableView::indicator:checked {background: #8cf0ad; border-color: #8cf0ad;}')
        table.verticalHeader().hide();table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        for column in range(1,len(headers)):table.horizontalHeader().setSectionResizeMode(column,QHeaderView.ResizeMode.ResizeToContents)
        return table

    def budget_edited(self):
        self.budget_dirty=True;self.set_status('Budget changed • saves when you finish editing or press Save budget')

    @property
    def store(self):return self.host.wishlists_store

    def set_status(self,text,failed=False):
        self.status.setText(text)
        self.status.setStyleSheet('color: #ffb9bd;' if failed else 'color: #8cf0ad;')
        self.retry_button.setVisible(failed);self.reload_button.setVisible(failed)

    def flush(self):
        if self.profile is None or not self.budget_dirty:return True
        try:
            amount=parse_money(self.budget_amount.text())
            self.store.save_budget(self.profile,amount);self.profile=self.store.get_profile(self.profile.id);self.budget_dirty=False
        except self.host.errors as error:
            self.set_status(f'Not saved: {error}',True)
            return False
        self.set_status('Saved locally')
        self.render_budget()
        return True

    def refresh(self,preferred_id=None):
        if not self.flush():return
        profiles=self.store.list_profiles()
        preferred_id=preferred_id or (self.profile.id if self.profile else None)
        ids={profile.id for profile in profiles}
        selected=preferred_id if preferred_id in ids else self.store.selected_id()
        if selected not in ids:selected=profiles[0].id if profiles else None
        self.loading=True;self.people.blockSignals(True)
        try:
            self.people.clear()
            for profile in profiles:self.people.addItem(profile.name,profile.id)
            self.people.setCurrentIndex(self.people.findData(selected))
            self.load_profile(next((profile for profile in profiles if profile.id==selected),None))
        finally:
            self.people.blockSignals(False);self.loading=False

    def load_profile(self,profile):
        self.profile=profile
        self.budget_dirty=False
        self.people.setEnabled(profile is not None);self.delete_button.setEnabled(profile is not None)
        self.description.setText(f'Gift ideas for {profile.name}' if profile else 'No people yet. Add a person to start a gift list.')
        self.set_status('Saved locally' if profile else 'Add a person, then add gifts to General or a new category.')
        self.render_items()

    def render_items(self):
        previous=self.categories.currentWidget()
        selected=previous.property('category_id') if previous else None
        self.restoring_categories=True
        while self.categories.count():
            widget=self.categories.widget(0);self.categories.removeTab(0);widget.deleteLater()
        for control in (self.add_category_button,self.rename_category_button,self.delete_category_button,self.category_left,self.category_right,
                        self.add_item_button,self.edit_item_button,self.delete_item_button,self.budget_group):
            control.setEnabled(self.profile is not None)
        if self.profile:
            for category in self.store.categories(self.profile.id):
                table=self.make_table(['Gift','Price','Budget']);table.setProperty('category_id',category['id'])
                rows=self.store.items(self.profile.id,category['id']);table.setRowCount(len(rows))
                for row,item in enumerate(rows):
                    title=QTableWidgetItem(item['title']);title.setData(Qt.ItemDataRole.UserRole,item['id'])
                    table.setItem(row,0,title);table.setItem(row,1,QTableWidgetItem(money(item['price_cents'])))
                    check=QTableWidgetItem();check.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsUserCheckable|Qt.ItemFlag.ItemIsSelectable)
                    check.setCheckState(Qt.CheckState.Checked if item['selected'] else Qt.CheckState.Unchecked);table.setItem(row,2,check)
                table.itemChanged.connect(lambda item,table=table:self.budget_checked(table,item))
                table.cellDoubleClicked.connect(lambda *_:self.edit_item())
                index=self.categories.addTab(table,category['name'])
                if category['id']==selected:self.categories.setCurrentIndex(index)
        self.restoring_categories=False
        self.render_budget()

    def move_category(self,step):
        current=self.categories.currentIndex();target=current+step
        if 0<=target<self.categories.count():self.categories.tabBar().moveTab(current,target)

    def categories_moved(self,*args):
        if self.profile is None or self.restoring_categories:return
        ids=[self.categories.widget(i).property('category_id') for i in range(self.categories.count())]
        try:
            if not self.flush():
                self.restore_category_order();return
            self.store.reorder_categories(self.profile,ids)
            self.profile=self.store.get_profile(self.profile.id);self.set_status('Category order saved');self.render_budget()
        except self.host.errors as error:
            self.restore_category_order();self.host.show_error(error)

    def restore_category_order(self):
        self.restoring_categories=True
        try:
            for target,category in enumerate(self.store.categories(self.profile.id)):
                source=next((i for i in range(self.categories.count()) if self.categories.widget(i).property('category_id')==category['id']),None)
                if source is not None:self.categories.tabBar().moveTab(source,target)
        finally:self.restoring_categories=False

    def render_budget(self):
        self.budget_table.setRowCount(0)
        if self.profile is None:
            self.budget_amount.clear();self.budget_summary.setText('Add a person to plan gifts.');return
        state=self.store.budget(self.profile.id)
        if not self.budget_dirty:self.budget_amount.setText('' if state['amount'] is None else f"{Decimal(state['amount'])/100:.2f}")
        remaining=money(state['amount']-state['spent']) if state['amount'] is not None else 'Set a budget'
        self.budget_summary.setText(f"Priced total: {money(state['spent'])} • Remaining: {remaining}"
            +(f" • {state['unpriced']} unpriced (excluded from totals)" if state['unpriced'] else ''))
        self.budget_summary.setStyleSheet('color: #ffb9bd;' if state['amount'] is not None and state['spent']>state['amount'] else '')
        self.budget_table.setRowCount(len(state['items']))
        for row,item in enumerate(state['items']):
            title=QTableWidgetItem(item['title']);title.setData(Qt.ItemDataRole.UserRole,item['id'])
            self.budget_table.setItem(row,0,title);self.budget_table.setItem(row,1,QTableWidgetItem(item['category_name']))
            self.budget_table.setItem(row,2,QTableWidgetItem(money(item['price_cents'])))
        self.purchase_button.setEnabled(bool(state['items']));self.remove_budget_button.setEnabled(bool(state['items']))

    def category_id(self):
        table=self.categories.currentWidget()
        return table.property('category_id') if table else None

    def apply(self,action):
        if not self.profile or not self.flush():return False
        try:action()
        except self.host.errors as error:self.host.show_error(error);return False
        self.refresh();return True

    def add_category(self):
        if not self.profile or not self.flush():return
        profile=self.profile
        name,accepted=QInputDialog.getText(self,'Add category','Category name')
        if accepted:
            result=[]
            if self.apply(lambda:result.append(self.store.save_category(profile,name))):
                for index in range(self.categories.count()):
                    if self.categories.widget(index).property('category_id')==result[0]:self.categories.setCurrentIndex(index)

    def rename_category(self):
        if not self.profile or not self.flush():return
        profile=self.profile;category_id=self.category_id()
        name,accepted=QInputDialog.getText(self,'Rename category','Category name',text=self.categories.tabText(self.categories.currentIndex()))
        if accepted:self.apply(lambda:self.store.save_category(profile,name,category_id))

    def delete_category(self):
        if not self.profile or not self.flush():return
        profile=self.profile;category_id=self.category_id()
        if QMessageBox.question(self,'Delete category','Delete this empty category? Move its gifts to another category first.',
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self.apply(lambda:self.store.delete_category(profile,category_id))

    def chosen_item(self,table=None):
        table=table if table is not None else self.categories.currentWidget()
        if table is None or table.currentRow()<0:return None
        ident=table.item(table.currentRow(),0).data(Qt.ItemDataRole.UserRole)
        return next((row for row in self.store.items(self.profile.id) if row['id']==ident),None)

    def edit_item(self):
        item=self.chosen_item()
        if item is not None:self.item_dialog(item)
    def add_item(self):self.item_dialog()

    def item_dialog(self,item=None):
        if not self.profile or not self.flush():return
        profile=self.profile
        def save(dialog):
            self.store.save_item(profile,dialog.category.currentData(),dialog.title.text(),dialog.amount,item['id'] if item else None)
        dialog=GiftDialog(self,self.store.categories(self.profile.id),self.category_id(),item,save)
        if dialog.exec()==QDialog.DialogCode.Accepted:self.refresh()

    def delete_item(self):
        if not self.profile or not self.flush():return
        profile=self.profile
        item=self.chosen_item()
        if item is not None and QMessageBox.question(self,'Delete gift',f"Delete {item['title']} from this wishlist and its budget?",
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self.apply(lambda:self.store.delete_item(profile,item['id']))

    def budget_checked(self,table,item):
        if item.column()!=2:return
        ident=table.item(item.row(),0).data(Qt.ItemDataRole.UserRole)
        if not self.apply(lambda:self.store.select_item(self.profile,ident,item.checkState()==Qt.CheckState.Checked)):
            table.blockSignals(True)
            saved=next((row for row in self.store.items(self.profile.id) if row['id']==ident),None)
            item.setCheckState(Qt.CheckState.Checked if saved and saved['selected'] else Qt.CheckState.Unchecked);table.blockSignals(False)

    def remove_from_budget(self):
        item=self.chosen_item(self.budget_table)
        if item is not None:self.apply(lambda:self.store.select_item(self.profile,item['id'],False))

    def purchase(self):
        if not self.profile or not self.flush():return
        profile=self.profile
        state=self.store.budget(self.profile.id)
        if not state['items']:return
        message=(f"Mark {len(state['items'])} selected gift(s) for {self.profile.name} as purchased?\n"
            'This deletes those gifts from all category tables and resets this person’s budget. Other gifts and people are kept.'
            +(f"\n{state['unpriced']} selected gift(s) have no price." if state['unpriced'] else ''))
        if QMessageBox.question(self,'Purchased',message,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:self.apply(lambda:self.store.purchased(profile))

    def change_person(self,*args):
        ident=self.people.currentData()
        if self.loading or (self.profile and ident==self.profile.id):return
        if not self.flush():
            self.people.blockSignals(True);self.people.setCurrentIndex(self.people.findData(self.profile.id));self.people.blockSignals(False)
            return
        try:
            self.store.select_profile(ident)
            self.load_profile(self.store.get_profile(ident) if ident else None)
        except self.host.errors as error:
            self.refresh();self.host.show_error(error)

    def add_person(self):
        if not self.flush():return
        name,accepted=QInputDialog.getText(self,'Add person','Name')
        if not accepted:return
        try:profile=self.store.add_profile(name)
        except self.host.errors as error:
            QMessageBox.warning(self,'Person not added',str(error));return
        self.refresh(profile.id)

    def delete_person(self):
        if self.profile is None or not self.flush():return
        profile=self.profile
        if QMessageBox.question(self,'Delete wishlist profile',
            f'Delete {profile.name} and their entire gift list? This cannot be undone in the app.',
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        try:self.store.delete_profile(profile)
        except self.host.errors as error:
            self.host.show_error(error);return
        self.profile=None;self.refresh()

    def reload_saved(self):
        if self.budget_dirty and QMessageBox.question(self,'Discard unsaved budget',
            'Discard the unsaved budget amount and reload the saved list?',
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        self.budget_dirty=False;self.refresh()
