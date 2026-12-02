"""Safe editing of named sidebar groups without deleting tab data."""
from uuid import uuid4

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QHBoxLayout,QInputDialog,QListWidget,QListWidgetItem,QMessageBox,QVBoxLayout

from .calendar_app import button,label


class ManageGroups(QDialog):
    def __init__(self,host):
        super().__init__(host);self.host=host;self.loaded_group=None;self.setWindowTitle('Manage tab groups');self.resize(620,520)
        layout=QVBoxLayout(self);layout.addWidget(label('Groups organize tabs; deleting a group keeps its tabs and saved data.\nAssigning a tab moves it from its previous group. Dashboard stays above all groups.',True))
        lists=QHBoxLayout();self.groups=QListWidget();lists.addWidget(self.groups,1);self.tabs=QListWidget();lists.addWidget(self.tabs,1);layout.addLayout(lists,1)
        controls=QHBoxLayout();self.add_button=button('Add group',self.add);self.rename_button=button('Rename',self.rename);self.delete_button=button('Delete…',self.delete)
        self.up=button('↑',lambda:self.move(-1));self.down=button('↓',lambda:self.move(1))
        for control in (self.add_button,self.rename_button,self.delete_button,self.up,self.down):controls.addWidget(control)
        layout.addLayout(controls);layout.addWidget(button('Close',self.accept))
        self.groups.currentRowChanged.connect(self.load_tabs);self.tabs.itemChanged.connect(self.assign);self.reload()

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
            for name in self.host.preferences.tab_order()[1:]:
                item=QListWidgetItem(name);item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if name in group['tabs'] else Qt.CheckState.Unchecked);self.tabs.addItem(item)
        self.tabs.blockSignals(False)
        self.tabs.verticalScrollBar().setValue(scroll);self.loaded_group=ident
        self.rename_button.setEnabled(group is not None);self.delete_button.setEnabled(group is not None)
        self.up.setEnabled(self.groups.currentRow()>0);self.down.setEnabled(0<=self.groups.currentRow()<self.groups.count()-1)

    def save(self,groups,selected=None):
        try:self.host.preferences.save_navigation_groups(groups)
        except self.host.errors as error:QMessageBox.warning(self,'Group not saved',str(error));return False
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
        for group in groups:
            if name in group['tabs']:group['tabs'].remove(name)
            if checked and group['id']==ident:group['tabs'].append(name)
        self.save(groups,ident)

    def move(self,step):
        groups=self.host.preferences.navigation_groups();ident=self.selected_id()
        row=next((i for i,group in enumerate(groups) if group['id']==ident),None)
        if row is None:self.reload();return
        target=row+step
        if not 0<=target<len(groups):return
        group=groups.pop(row);groups.insert(target,group);self.save(groups,group['id'])
