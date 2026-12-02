"""Reorderable sidebar tabs with optional named, expandable groups."""
from PySide6.QtCore import QTimer,Qt
from PySide6.QtGui import QColor,QIcon,QPixmap
from PySide6.QtWidgets import QAbstractItemView,QListWidget,QListWidgetItem,QSizePolicy

HEADER_ROLE=Qt.ItemDataRole.UserRole+1


class TabList(QListWidget):
    def __init__(self,host,order):
        super().__init__();self.host=host
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove);self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setMinimumHeight(0);self.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Expanding)
        self.setAccessibleName('Sidebar tabs; drag tabs to reorder or move between expanded groups; click groups to expand')
        self.itemClicked.connect(self.activate);self.itemActivated.connect(self.activate);self.reload()

    def header(self,name,ident,expanded=True):
        item=QListWidgetItem((('▾ ' if expanded else '▸ ')+name) if ident else name);item.setData(HEADER_ROLE,True);item.setData(Qt.ItemDataRole.UserRole,ident)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsSelectable)
        item.setForeground(QColor('#8cf0ad'));font=item.font();font.setBold(True);item.setFont(font)
        item.setToolTip('Click to expand/collapse. Edit, delete, or reorder groups in Manage tabs → Manage groups.')
        self.addItem(item)

    def leaf(self,name,group=None,expanded=True):
        item=QListWidgetItem(name);item.setData(Qt.ItemDataRole.UserRole,group);self.addItem(item);item.setHidden(not expanded)
        if group:
            spacer=QPixmap(10,1);spacer.fill(Qt.GlobalColor.transparent);item.setIcon(QIcon(spacer))

    def reload(self):
        self.clear();prefs=self.host.preferences;hidden=set(prefs.hidden_tabs());groups=prefs.navigation_groups();order=prefs.tab_order()[1:]
        grouped={tab for group in groups for tab in group['tabs']}
        if groups:
            for group in groups:
                self.header(group['name'],group['id'],group['expanded'])
                for name in group['tabs']:
                    if name not in hidden:self.leaf(name,group['id'],group['expanded'])
            # Keep a model-only boundary so dragging/reordering standalone tabs
            # cannot silently assign them to the final named group.
            boundary=QListWidgetItem('');boundary.setData(HEADER_ROLE,True)
            boundary.setFlags(Qt.ItemFlag.NoItemFlags);self.addItem(boundary);boundary.setHidden(True)
        for name in order:
            if name not in hidden and name not in grouped:self.leaf(name)
        visible=sum(not self.item(i).isHidden() for i in range(self.count()))
        self.setMaximumHeight(visible*48+2 if visible else 0);self.setVisible(visible>0)
        if self.host.pages.currentIndex()>=0:
            current=self.host.current_tab_name()
            for row in range(self.count()):
                item=self.item(row)
                if not item.data(HEADER_ROLE) and not item.isHidden() and item.text()==current:self.setCurrentRow(row)

    def activate(self,item):
        if item.data(HEADER_ROLE):
            ident=item.data(Qt.ItemDataRole.UserRole)
            if ident:QTimer.singleShot(0,lambda:self.toggle_group(ident))
        else:self.host.navigate_by_name(item.text())

    def toggle_group(self,ident):
        groups=self.host.preferences.navigation_groups()
        for group in groups:
            if group['id']==ident:group['expanded']=not group['expanded']
        try:self.host.preferences.save_navigation_groups(groups)
        except self.host.errors as error:self.host.show_error(error);return
        self.reload()

    def select_tab(self,name):
        self.clearSelection()
        for row in range(self.count()):
            item=self.item(row)
            if not item.data(HEADER_ROLE) and item.text()==name:
                if item.isHidden():
                    groups=self.host.preferences.navigation_groups()
                    for group in groups:
                        if name in group['tabs']:group['expanded']=True
                    self.host.preferences.save_navigation_groups(groups);self.reload();return self.select_tab(name)
                self.setCurrentRow(row);return
        self.setCurrentRow(-1)

    def order(self):
        leaves=[self.item(i).text() for i in range(self.count()) if not self.item(i).data(HEADER_ROLE)]
        hidden=set(self.host.preferences.hidden_tabs())
        expected=set(self.host.preferences.tab_order()[1:])-hidden
        if len(leaves)!=len(expected) or set(leaves)!=expected:raise ValueError('The visible tabs changed during reordering. Reload and try again.')
        visible=iter(leaves)
        return ['Dashboard']+[name if name in hidden else next(visible) for name in self.host.preferences.tab_order()[1:]]

    def persist(self):
        prefs=self.host.preferences;groups=prefs.navigation_groups();hidden=set(prefs.hidden_tabs())
        assignments={g['id']:[] for g in groups};current=None
        for row in range(self.count()):
            item=self.item(row)
            if item.data(HEADER_ROLE):current=item.data(Qt.ItemDataRole.UserRole)
            elif current in assignments:assignments[current].append(item.text())
        for group in groups:group['tabs']=assignments[group['id']]+[name for name in group['tabs'] if name in hidden]
        try:prefs.save_navigation(self.order(),groups)
        except self.host.errors as error:
            self.reload();self.host.show_error(error);return False
        self.reload();return True

    def dropEvent(self,event):
        super().dropEvent(event)
        self.persist()
