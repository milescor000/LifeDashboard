"""Concise, persistent tab and Dashboard layout controls."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QHBoxLayout,QListWidget,QListWidgetItem,QVBoxLayout
from .calendar_app import button
from .preferences import WIDGET_NAMES


class ManageTabs(QDialog):
    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.setWindowTitle('Manage tabs')
        self.setMinimumWidth(320)
        layout=QVBoxLayout(self)
        self.tabs=QListWidget()
        hidden=set(host.preferences.hidden_tabs())
        for name in host.preferences.tab_order():
            item=QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked if name in hidden else Qt.CheckState.Checked)
            if name=='Dashboard':
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
                item.setToolTip('Dashboard stays visible and first.')
            self.tabs.addItem(item)
        self.tabs.itemChanged.connect(self.changed)
        layout.addWidget(self.tabs)
        from .navigation_groups import ManageGroups
        layout.addWidget(button('Manage groups…',lambda:ManageGroups(host).exec()))
        layout.addWidget(button('Close',self.accept))

    def changed(self,item):
        hidden=[self.tabs.item(i).text() for i in range(self.tabs.count()) if self.tabs.item(i).checkState()==Qt.CheckState.Unchecked]
        try:
            self.host.preferences.save_hidden_tabs(hidden)
        except self.host.errors as exc:
            self.tabs.blockSignals(True)
            item.setCheckState(Qt.CheckState.Unchecked if item.text() in self.host.preferences.hidden_tabs() else Qt.CheckState.Checked)
            self.tabs.blockSignals(False)
            self.host.show_error(exc)
            return
        self.host.tab_list.reload()
        if self.host.current_tab_name() in hidden:
            self.host.navigate(0)


class ArrangeWidgets(QDialog):
    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.setWindowTitle('Dashboard widgets')
        self.setMinimumWidth(360)
        layout=QVBoxLayout(self)
        self.widgets=QListWidget()
        self.load()
        self.widgets.itemChanged.connect(self.changed)
        self.widgets.currentRowChanged.connect(self.update_buttons)
        layout.addWidget(self.widgets)
        controls=QHBoxLayout()
        self.up=button('↑ Up',lambda:self.move(-1))
        self.down=button('↓ Down',lambda:self.move(1))
        controls.addWidget(self.up);controls.addWidget(self.down)
        layout.addLayout(controls)
        layout.addWidget(button('Close',self.accept))
        self.widgets.setCurrentRow(0)
        self.update_buttons()

    def load(self):
        self.widgets.blockSignals(True)
        self.widgets.clear()
        for entry in self.host.preferences.dashboard_layout():
            item=QListWidgetItem(WIDGET_NAMES[entry['id']])
            item.setData(Qt.ItemDataRole.UserRole,entry['id'])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if entry['visible'] else Qt.CheckState.Unchecked)
            self.widgets.addItem(item)
        self.widgets.blockSignals(False)

    def changed(self,*args):
        layout=[{'id':self.widgets.item(i).data(Qt.ItemDataRole.UserRole),'visible':self.widgets.item(i).checkState()==Qt.CheckState.Checked}
                for i in range(self.widgets.count())]
        if not self.host.save_widget_layout(layout):
            self.load()
        self.update_buttons()

    def move(self,step):
        row=self.widgets.currentRow();target=row+step
        if not 0<=target<self.widgets.count():return
        item=self.widgets.takeItem(row)
        self.widgets.insertItem(target,item)
        self.widgets.setCurrentRow(target)
        self.changed()

    def update_buttons(self,*args):
        if not hasattr(self,'up'):return
        row=self.widgets.currentRow()
        self.up.setEnabled(row>0)
        self.down.setEnabled(0<=row<self.widgets.count()-1)
