"""Reorderable sidebar tabs with optional named, expandable groups."""
from PySide6.QtCore import QTimer,Qt
from PySide6.QtGui import QColor,QDrag,QIcon,QPixmap
from PySide6.QtWidgets import QAbstractItemView,QListWidget,QListWidgetItem,QSizePolicy

HEADER_ROLE=Qt.ItemDataRole.UserRole+1
GROUP_MIME='application/x-lifedashboard-tab-group'


class TabList(QListWidget):
    def __init__(self,host,order):
        super().__init__();self.host=host
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove);self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setMinimumHeight(0);self.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Expanding)
        self.setAccessibleName('Sidebar; drag group headers to reorder groups, drag tabs within their group, click headers to expand')
        self.itemClicked.connect(self.activate);self.itemActivated.connect(self.activate);self.reload()

    def header(self,name,ident,expanded=True):
        item=QListWidgetItem((('▾ ' if expanded else '▸ ')+name) if ident else name);item.setData(HEADER_ROLE,True);item.setData(Qt.ItemDataRole.UserRole,ident)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsSelectable|Qt.ItemFlag.ItemIsDragEnabled)
        item.setForeground(QColor('#8cf0ad'));font=item.font();font.setBold(True);item.setFont(font)
        item.setToolTip('Click to expand/collapse; drag to reorder the whole group. Edit or delete in Manage tabs → Manage groups.')
        self.addItem(item)

    def leaf(self,name,group=None,expanded=True):
        item=QListWidgetItem(name);item.setData(Qt.ItemDataRole.UserRole,group);self.addItem(item);item.setHidden(not expanded)
        item.setToolTip('Drag to reorder within this group. To change groups, remove the tab first in Manage tabs → Manage groups, then add it to the new group.')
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
        try:
            for group in groups:
                members=assignments[group['id']]
                if set(members)!={name for name in group['tabs'] if name not in hidden}:
                    raise ValueError('To move a tab to another group, remove it from its current group in Manage tabs → Manage groups, then add it to the new group.')
                visible=iter(members)
                group['tabs']=[name if name in hidden else next(visible) for name in group['tabs']]
            prefs.save_navigation(self.order(),groups)
        except self.host.errors as error:
            self.reload();self.host.show_error(error);return False
        self.reload();return True

    def startDrag(self,supported_actions):
        item=self.currentItem()
        if item and item.data(HEADER_ROLE) and item.data(Qt.ItemDataRole.UserRole):
            # Move group IDs in preferences, never just a header in the flat
            # list. Its visible, hidden, and collapsed children stay attached.
            mime=self.mimeData([item]);mime.setData(GROUP_MIME,item.data(Qt.ItemDataRole.UserRole).encode('utf-8'))
            drag=QDrag(self);drag.setMimeData(mime);drag.setPixmap(self.viewport().grab(self.visualItemRect(item)))
            drag.exec(Qt.DropAction.MoveAction)
        else:super().startDrag(supported_actions)

    def move_group(self,ident,target=None,after=False):
        groups=self.host.preferences.navigation_groups();order=[group['id'] for group in groups]
        if ident not in order or (target is not None and target not in order):return False
        if ident==target:return True
        order.remove(ident);position=order.index(target)+(1 if after else 0) if target else len(order)
        order.insert(position,ident)
        try:self.host.preferences.reorder_navigation_groups(order)
        except self.host.errors as error:
            self.reload();self.host.show_error(error);return False
        self.reload();return True

    def dropEvent(self,event):
        if event.mimeData().hasFormat(GROUP_MIME):
            if event.source() is not self:event.ignore();return
            try:ident=bytes(event.mimeData().data(GROUP_MIME)).decode('utf-8')
            except UnicodeDecodeError:event.ignore();return
            item=self.itemAt(event.position().toPoint())
            target=item.data(Qt.ItemDataRole.UserRole) if item else None
            after=bool(item and (not item.data(HEADER_ROLE) or event.position().y()>self.visualItemRect(item).center().y()))
            if self.move_group(ident,target,after):event.setDropAction(Qt.DropAction.MoveAction);event.accept()
            else:event.ignore()
            return
        super().dropEvent(event)
        self.persist()
