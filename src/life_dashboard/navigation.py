"""The reorderable part of the sidebar; Dashboard is a separate fixed button."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QListWidget


class TabList(QListWidget):
    def __init__(self,host,order):
        super().__init__()
        self.host = host
        self.addItems([name for name in order[1:] if name not in host.preferences.hidden_tabs()])
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setFixedHeight(max(0,self.count()*48))
        self.setVisible(self.count()>0)
        self.setAccessibleName('Drag tabs to reorder them; Dashboard stays above')
        self.itemClicked.connect(lambda item: host.navigate_by_name(item.text()))
        self.itemActivated.connect(lambda item: host.navigate_by_name(item.text()))

    def reload(self):
        self.clear()
        self.addItems([name for name in self.host.preferences.tab_order()[1:] if name not in self.host.preferences.hidden_tabs()])
        self.setFixedHeight(max(0,self.count()*48))
        self.setVisible(self.count()>0)

    def order(self):
        visible=iter(self.item(i).text() for i in range(self.count()))
        hidden=set(self.host.preferences.hidden_tabs())
        return ['Dashboard']+[name if name in hidden else next(visible) for name in self.host.preferences.tab_order()[1:]]

    def persist(self):
        try:
            self.host.preferences.save_tab_order(self.order())
        except self.host.errors as exc:
            current = self.host.pages.currentIndex()
            self.reload()
            self.host.navigate(current)
            self.host.show_error(exc)
            return False
        return True

    def dropEvent(self,event):
        super().dropEvent(event)
        self.persist()
