"""The reorderable part of the sidebar; Dashboard is a separate fixed button."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QListWidget


class TabList(QListWidget):
    def __init__(self,host,order):
        super().__init__()
        self.host = host
        self.addItems(order[1:])
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setFixedHeight(100)
        self.setAccessibleName('Drag Calendar and Habits to reorder tabs; Dashboard stays above')
        self.itemClicked.connect(lambda item: host.navigate_by_name(item.text()))
        self.itemActivated.connect(lambda item: host.navigate_by_name(item.text()))

    def order(self):
        return ['Dashboard']+[self.item(i).text() for i in range(self.count())]

    def persist(self):
        try:
            self.host.preferences.save_tab_order(self.order())
        except self.host.errors as exc:
            current = self.host.pages.currentIndex()
            self.clear()
            self.addItems(self.host.preferences.tab_order()[1:])
            self.host.navigate(current)
            self.host.show_error(exc)
            return False
        return True

    def dropEvent(self,event):
        super().dropEvent(event)
        self.persist()
