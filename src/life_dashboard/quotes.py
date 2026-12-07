"""Saved quote management and the fixed-at-top daily Dashboard card."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QFormLayout,QGroupBox,QHBoxLayout,QHeaderView,QLineEdit,QMessageBox,QPlainTextEdit,QScrollArea,QFrame,QSizePolicy,QTableWidget,QTableWidgetItem,QVBoxLayout,QWidget

from .calendar_app import button,label


class QuoteDialog(QDialog):
    def __init__(self,panel,quote=None):
        super().__init__(panel);self.panel=panel;self.quote=quote;self.setWindowTitle('Edit quote' if quote else 'Add quote');self.resize(540,360)
        layout=QFormLayout(self);self.text=QPlainTextEdit(quote.text if quote else '');self.author=QLineEdit(quote.author if quote else '')
        layout.addRow('Quote',self.text);layout.addRow('Attribution (optional)',self.author)
        self.error=label('');self.error.setWordWrap(True);layout.addRow(self.error)
        actions=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(self.accept);actions.rejected.connect(self.reject);layout.addRow(actions)

    def accept(self):
        try:self.panel.store.save(self.text.toPlainText(),self.author.text(),self.quote)
        except self.panel.host.errors as error:self.error.setText(str(error));return
        super().accept()


class QuotesPanel(QWidget):
    def __init__(self,host):
        super().__init__();self.host=host;self.quotes=[]
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(14)
        header=QHBoxLayout();heading=label('Quotes');heading.setObjectName('heading');header.addWidget(heading,1)
        header.addWidget(button('Database path',lambda:QMessageBox.information(self,'Quotes database',str(self.store.path))))
        layout.addLayout(header)
        controls=QHBoxLayout();self.add_button=button('Add quote',self.add);self.edit_button=button('Edit quote',self.edit);self.delete_button=button('Delete quote…',self.delete)
        for control in (self.add_button,self.edit_button,self.delete_button):controls.addWidget(control)
        controls.addStretch();controls.addWidget(button('Reload',self.refresh));layout.addLayout(controls)
        self.table=QTableWidget(0,2);self.table.setHorizontalHeaderLabels(['Quote','Attribution'])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers);self.table.verticalHeader().hide();self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows);self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table,1)
        self.detail=QPlainTextEdit();self.detail.setReadOnly(True);self.detail.setAccessibleName('Full selected quote');layout.addWidget(self.detail,1)
        self.empty=label('');layout.addWidget(self.empty)
        self.table.itemSelectionChanged.connect(self.selection_changed);self.table.cellDoubleClicked.connect(lambda *_:self.edit())
        self.refresh()

    @property
    def store(self):return self.host.quotes_store
    def selected(self):return self.quotes[self.table.currentRow()] if 0<=self.table.currentRow()<len(self.quotes) else None
    def refresh(self):
        selected=self.selected();self.quotes=self.store.list_quotes();self.table.setRowCount(len(self.quotes))
        for row,quote in enumerate(self.quotes):
            for column,text in enumerate((quote.text.replace('\n',' '),quote.author)):
                item=QTableWidgetItem(text);item.setToolTip(quote.text+('\n— '+quote.author if quote.author else ''));self.table.setItem(row,column,item)
            if selected and selected.id==quote.id:self.table.selectRow(row)
        self.empty.setText('No quotes yet. Add a quote to see a daily selection on Dashboard.' if not self.quotes else '')
        self.selection_changed()
    def selection_changed(self):
        quote=self.selected();self.edit_button.setEnabled(quote is not None);self.delete_button.setEnabled(quote is not None)
        self.detail.setPlainText(quote.text+('\n\n— '+quote.author if quote.author else '') if quote else '')
    def changed(self):self.refresh();self.host.refresh_dashboard()
    def add(self):
        if QuoteDialog(self).exec()==QDialog.DialogCode.Accepted:self.changed()
    def edit(self):
        quote=self.selected()
        if quote and QuoteDialog(self,quote).exec()==QDialog.DialogCode.Accepted:self.changed()
    def delete(self):
        quote=self.selected()
        if quote and QMessageBox.question(self,'Delete quote','Delete the selected quote?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            try:self.store.delete(quote)
            except self.host.errors as error:self.host.show_error(error);return
            self.changed()


class QuoteCard(QGroupBox):
    def __init__(self,host):
        super().__init__('Quote of the day');self.host=host;layout=QHBoxLayout(self);layout.setContentsMargins(12,10,12,10)
        self.text=label('');self.text.setTextFormat(Qt.TextFormat.PlainText);self.text.setWordWrap(True)
        self.text.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.text)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.scroll, 1)
        layout.addWidget(button('Open Quotes',lambda:host.navigate_by_name('Quotes')))
    def refresh(self):
        quote=self.host.quotes_store.quote_of_day()
        full=quote.text+(' — '+quote.author if quote.author else '') if quote else 'No saved quotes yet. Add one in Quotes to start your daily selection.'
        self.text.setText(full)
        self.fit_text()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_text()

    def fit_text(self):
        width = max(1, self.scroll.width())
        height = self.text.heightForWidth(width)
        limit = self.text.fontMetrics().lineSpacing() * 8
        if height > limit:
            width -= self.scroll.verticalScrollBar().sizeHint().width()
            height = self.text.heightForWidth(max(1, width))
        self.text.setMinimumHeight(max(0, height))
        self.scroll.setFixedHeight(min(limit, max(self.text.fontMetrics().height(), height)))
