"""Book and Movie Reviews are distinct pages with shared, simple entry forms."""
from decimal import Decimal
from pathlib import Path

from PySide6.QtWidgets import QComboBox,QDialog,QDialogButtonBox,QFormLayout,QHBoxLayout,QHeaderView,QLineEdit,QMessageBox,QTableWidget,QTableWidgetItem,QVBoxLayout,QWidget

from .calendar_app import button,label


class ReviewDialog(QDialog):
    def __init__(self,panel,review=None):
        super().__init__(panel);self.panel=panel;self.review=review;self.setMinimumWidth(440)
        self.setWindowTitle(('Edit ' if review else 'Add ')+panel.kind+' review')
        layout=QFormLayout(self);self.title=QLineEdit(review.title if review else '');layout.addRow(panel.kind.title()+' title',self.title)
        self.author=None
        if panel.kind=='book':
            self.author=QLineEdit(review.author if review else '');layout.addRow('Author',self.author)
        self.score=QComboBox();self.score.setAccessibleName('Score from zero to five')
        for steps in range(11):self.score.addItem(f'{Decimal(steps)/2:.2f}',steps)
        self.score.setCurrentIndex(review.score_steps if review else 0);layout.addRow('Score (out of 5)',self.score)
        self.error=label('');self.error.setWordWrap(True);layout.addRow(self.error)
        actions=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(self.accept);actions.rejected.connect(self.reject);layout.addRow(actions)

    def accept(self):
        try:self.panel.store.save(self.title.text(),Decimal(self.score.currentData())/2,self.author.text() if self.author else '',self.review)
        except self.panel.host.errors as error:self.error.setText(str(error));return
        super().accept()


class ReviewsPanel(QWidget):
    def __init__(self,host,kind):
        super().__init__();self.host=host;self.kind=kind;self.reviews=[];self.heading=kind.title()+' Reviews'
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(14)
        header=QHBoxLayout();heading=label(self.heading);heading.setObjectName('heading');header.addWidget(heading,1)
        header.addWidget(button('Database path',lambda:QMessageBox.information(self,self.heading+' database',str(self.store.path))))
        layout.addLayout(header)
        controls=QHBoxLayout();self.add_button=button('Add review',self.add);self.edit_button=button('Edit review',self.edit);self.delete_button=button('Delete review…',self.delete)
        for control in (self.add_button,self.edit_button,self.delete_button):controls.addWidget(control)
        controls.addStretch();controls.addWidget(label('Sort'))
        self.sort=QComboBox()
        self.sort.setAccessibleName(self.heading+' sort order')
        # Keep the arrow inside the enclosing border on native Qt styles too.
        arrow=(Path(__file__).with_name('data')/'dropdown_arrow.svg').as_posix().replace('"','\\"')
        self.sort.setStyleSheet('QComboBox { padding-right: 28px; } '
            'QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right; width: 24px; border: none; } '
            f'QComboBox::down-arrow {{ image: url("{arrow}"); width: 10px; height: 6px; }}')
        for text,key in (('Title A–Z','title'),('Score high to low','score_desc'),('Score low to high','score_asc')):self.sort.addItem(text,key)
        self.sort.setCurrentIndex(self.sort.findData(host.preferences.review_sort(kind)))
        controls.addWidget(self.sort);controls.addWidget(button('Reload',self.refresh));layout.addLayout(controls)
        self.table=QTableWidget(0,3 if kind=='book' else 2)
        self.table.setHorizontalHeaderLabels(['Title','Author','Score / 5'] if kind=='book' else ['Title','Score / 5'])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers);self.table.verticalHeader().hide();self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows);self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents);self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table,1);self.empty=label('');layout.addWidget(self.empty)
        self.table.itemSelectionChanged.connect(self.selection_changed);self.table.cellDoubleClicked.connect(lambda *_:self.edit())
        self.sort.currentIndexChanged.connect(self.sort_changed);self.refresh()

    @property
    def store(self):return getattr(self.host,self.kind+'_reviews_store')
    def selected(self):return self.reviews[self.table.currentRow()] if 0<=self.table.currentRow()<len(self.reviews) else None
    def refresh(self):
        selected=self.selected();key=self.host.preferences.review_sort(self.kind)
        self.sort.blockSignals(True);self.sort.setCurrentIndex(self.sort.findData(key));self.sort.blockSignals(False)
        self.reviews=self.store.list_reviews(key);self.table.setRowCount(len(self.reviews))
        for row,review in enumerate(self.reviews):
            values=(review.title,review.author,review.score_text) if self.kind=='book' else (review.title,review.score_text)
            for column,text in enumerate(values):
                item=QTableWidgetItem(text);item.setToolTip(f'{review.title}\n'+(review.author+'\n' if review.author else '')+review.score_text+' / 5.00');self.table.setItem(row,column,item)
            if selected and selected.id==review.id:self.table.selectRow(row)
        self.empty.setText(f'No {self.kind} reviews yet. Add your first review.' if not self.reviews else 'Scores range from 0.00 to 5.00 in steps of 0.50.')
        self.selection_changed()
    def selection_changed(self):
        enabled=self.selected() is not None;self.edit_button.setEnabled(enabled);self.delete_button.setEnabled(enabled)
    def sort_changed(self,*args):
        try:self.host.preferences.save_review_sort(self.kind,self.sort.currentData())
        except self.host.errors as error:self.host.show_error(error)
        self.refresh()
    def add(self):
        if ReviewDialog(self).exec()==QDialog.DialogCode.Accepted:self.refresh()
    def edit(self):
        review=self.selected()
        if review and ReviewDialog(self,review).exec()==QDialog.DialogCode.Accepted:self.refresh()
    def delete(self):
        review=self.selected()
        if review and QMessageBox.question(self,'Delete review',f'Delete the review for {review.title}?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            try:self.store.delete(review)
            except self.host.errors as error:self.host.show_error(error);return
            self.refresh()
