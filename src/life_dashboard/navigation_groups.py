"""Safe editing of named sidebar groups without deleting tab data."""
from uuid import uuid4

from PySide6.QtCore import Qt,Signal
from PySide6.QtWidgets import QAbstractItemView,QDialog,QHBoxLayout,QInputDialog,QListWidget,QListWidgetItem,QMessageBox,QVBoxLayout

from .calendar_app import button,label


class GroupList(QListWidget):
    order_changed=Signal()

    def __init__(self):
        super().__init__()
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setAccessibleName('Tab groups; drag to reorder')

    def dropEvent(self,event):
        super().dropEvent(event)
        if event.isAccepted():self.order_changed.emit()


class ManageGroups(QDialog):
    def __init__(self,host):
        super().__init__(host);self.host=host;self.loaded_group=None;self.setWindowTitle('Manage tab groups');self.resize(620,520)
        layout=QVBoxLayout(self);layout.addWidget(label('Drag groups to reorder, or use ↑/↓. Dashboard stays above all groups.\nChecked tabs belong to the selected group; unchecked tabs are available to add.\nTo move a tab, uncheck it in its current group first. Deleting a group keeps its tabs and data.',True))
        lists=QHBoxLayout();self.groups=GroupList();lists.addWidget(self.groups,1);self.tabs=QListWidget();lists.addWidget(self.tabs,1);layout.addLayout(lists,1)
        controls=QHBoxLayout();self.add_button=button('Add group',self.add);self.rename_button=button('Rename',self.rename);self.delete_button=button('Delete…',self.delete)
        self.up=button('↑',lambda:self.move(-1));self.down=button('↓',lambda:self.move(1))
        for control in (self.add_button,self.rename_button,self.delete_button,self.up,self.down):controls.addWidget(control)
        layout.addLayout(controls);layout.addWidget(button('Close',self.accept))
        self.groups.currentRowChanged.connect(self.load_tabs);self.groups.order_changed.connect(self.persist_order)
        self.tabs.itemChanged.connect(self.assign);self.reload()

    def reload(self,selected=None):
        selected=selected or self.selected_id();self.groups.blockSignals(True);self.groups.clear()
        for group in self.host.preferences.navigation_groups():
            item=QListWidgetItem(group['name']);item.setData(Qt.ItemDataRole.UserRole,group['id']);self.groups.addItem(item)
            if group['id']==selected:self.groups.setCurrentItem(item)
        if self.groups.currentRow()<0 and self.groups.count():self.groups.setCurrentRow(0)
        self.groups.blockSignals(False);self.load_tabs()

    def selected_id(self):return self.groups.currentItem().data(Qt.ItemDataRole.UserRole) if self.groups.currentItem() else None
    def load_tabs(self,*args):
        ident=self.selected_id();groups=self.host.preferences.navigation_groups();group=next((g for g in groups if g['id']==ident),None)
        scroll=self.tabs.verticalScrollBar().value() if ident==self.loaded_group else 0
        self.tabs.blockSignals(True);self.tabs.clear()
        if group:
            elsewhere={name for other in groups if other['id']!=ident for name in other['tabs']}
            for name in self.host.preferences.tab_order()[1:]:
                if name in elsewhere:continue
                item=QListWidgetItem(name);item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if name in group['tabs'] else Qt.CheckState.Unchecked);self.tabs.addItem(item)
        self.tabs.blockSignals(False)
        self.tabs.verticalScrollBar().setValue(scroll);self.loaded_group=ident
        self.rename_button.setEnabled(group is not None);self.delete_button.setEnabled(group is not None)
        self.up.setEnabled(self.groups.currentRow()>0);self.down.setEnabled(0<=self.groups.currentRow()<self.groups.count()-1)

    def save(self,groups,selected=None):
        try:self.host.preferences.save_navigation_groups(groups)
        except self.host.errors as error:QMessageBox.warning(self,'Group not saved',str(error));self.reload(selected);return False
        self.host.tab_list.reload();self.reload(selected);return True

    def add(self):
        name,accepted=QInputDialog.getText(self,'Add group','Group name')
        if accepted:
            groups=self.host.preferences.navigation_groups();ident=uuid4().hex
            groups.append({'id':ident,'name':name.strip(),'tabs':[],'expanded':True});self.save(groups,ident)

    def rename(self):
        ident=self.selected_id();groups=self.host.preferences.navigation_groups();group=next((g for g in groups if g['id']==ident),None)
        if not group:return
        name,accepted=QInputDialog.getText(self,'Rename group','Group name',text=group['name'])
        if accepted:group['name']=name.strip();self.save(groups,ident)

    def delete(self):
        ident=self.selected_id()
        if ident and QMessageBox.question(self,'Delete tab group','Delete this group? Its tabs remain outside the groups with no heading; all saved data is kept.',
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self.save([g for g in self.host.preferences.navigation_groups() if g['id']!=ident])

    def assign(self,item):
        ident=self.selected_id();groups=self.host.preferences.navigation_groups();name=item.text();checked=item.checkState()==Qt.CheckState.Checked
        if not any(group['id']==ident for group in groups):self.reload();return
        if checked and any(name in group['tabs'] for group in groups if group['id']!=ident):
            QMessageBox.warning(self,'Tab already assigned','Remove this tab from its current group before adding it here.')
            self.reload(ident);return
        group=next(group for group in groups if group['id']==ident)
        if checked and name not in group['tabs']:group['tabs'].append(name)
        elif not checked and name in group['tabs']:group['tabs'].remove(name)
        self.save(groups,ident)

    def persist_order(self):
        ident=self.selected_id();order=[self.groups.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.groups.count())]
        try:self.host.preferences.reorder_navigation_groups(order)
        except self.host.errors as error:
            QMessageBox.warning(self,'Group order not saved',str(error));self.reload(ident);return False
        self.host.tab_list.reload();self.reload(ident);return True

    def move(self,step):
        groups=self.host.preferences.navigation_groups();ident=self.selected_id()
        row=next((i for i,group in enumerate(groups) if group['id']==ident),None)
        if row is None:self.reload();return
        target=row+step
        if not 0<=target<len(groups):return
        group=groups.pop(row);groups.insert(target,group);self.save(groups,group['id'])
