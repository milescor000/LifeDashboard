"""Animals: PRP categories, weighted rankings, profiles, and safe moves in Qt."""
from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox,QDialog,QDialogButtonBox,QFileDialog,QFormLayout,
    QHBoxLayout,QHeaderView,QInputDialog,QLineEdit,QMessageBox,QPlainTextEdit,QTableWidget,
    QTableWidgetItem,QTabWidget,QTreeWidget,QTreeWidgetItem,QVBoxLayout,QWidget)

from .animals_policy import DETAIL_FIELDS,METRICS,SCORE_GROUPS,SCALE_GUIDES,overall_score
from .animals_transfer import export_rankings,read_prp_folder
from .calendar_app import button,label
from .number_format import MeasurementEditor,measurement


def type_options(store):
    groups={group.id:group.name for group in store.groups()}
    return [(kind,f'{groups[kind.group_id]} / {kind.name}') for kind in store.types()]


def scoring_guide(parent):
    dialog=QDialog(parent);dialog.setWindowTitle('Animal scoring guide');dialog.resize(620,620)
    layout=QVBoxLayout(dialog);text=QPlainTextEdit();text.setReadOnly(True)
    lines=['PRP uses 20 scores from 1.00 through 5.00.',
           'Each trait has equal weight within its section. Higher scores rank better.','']
    for title,_,names in SCORE_GROUPS:
        lines.extend([title,''])
        for name in names:lines.extend([name,SCALE_GUIDES[name],''])
    text.setPlainText('\n'.join(lines));layout.addWidget(text);layout.addWidget(button('Close',dialog.accept))
    try:dialog.exec()
    finally:dialog.deleteLater()


class AnimalEditor(QDialog):
    def __init__(self,panel,animal=None):
        super().__init__(panel);self.panel=panel;self.animal=animal;self.fields={};self.scores={}
        self.setWindowTitle('Edit animal' if animal else 'Add animal');self.resize(740,650)
        layout=QVBoxLayout(self);destination=QFormLayout();self.type=QComboBox()
        for kind,text in type_options(panel.store):self.type.addItem(text,kind.id)
        selected=animal.type_id if animal else panel.type.currentData()
        index=self.type.findData(selected)
        if index>=0:self.type.setCurrentIndex(index)
        self.type.setEnabled(animal is None);destination.addRow('Animal type',self.type);layout.addLayout(destination)
        self.tabs=QTabWidget();layout.addWidget(self.tabs,1)
        identity=QWidget();identity_form=QFormLayout(identity);self.name=QLineEdit(animal.name if animal else '')
        identity_form.addRow('Common name',self.name)
        care=QWidget();care_form=QFormLayout(care)
        for name in DETAIL_FIELDS:
            value=animal.details[name] if animal else ''
            editor=QPlainTextEdit(value) if name in ('Pros','Cons') else QLineEdit(value)
            if isinstance(editor,QPlainTextEdit):editor.setMaximumHeight(75)
            self.fields[name]=editor
            title={'Lifespan':'Lifespan (years)','Size':'Adult size (inches)',
                   'Average Daily Time':'Average daily time (hours)'}.get(name,name)
            (identity_form if DETAIL_FIELDS.index(name)<6 else care_form).addRow(title,editor)
        self.tabs.addTab(identity,'Identity');self.tabs.addTab(care,'Care & costs')
        for title,_,names in SCORE_GROUPS:
            page=QWidget();form=QFormLayout(page)
            form.addRow(label('Rate every trait from 1.00 through 5.00. Hover over a label for its scale.',True))
            for name in names:
                editor=MeasurementEditor();editor.setRange(0,5);editor.setSpecialValueText('Not rated');editor.setSingleStep(1)
                editor.load(Decimal(animal.scores[name]) if animal else 0)
                editor.setToolTip(SCALE_GUIDES[name]);title_label=label(name);title_label.setToolTip(SCALE_GUIDES[name]);title_label.setBuddy(editor)
                self.scores[name]=editor;form.addRow(title_label,editor);editor.valueChanged.connect(self.preview)
            self.tabs.addTab(page,title)
        footer=QHBoxLayout();self.score_label=label('');footer.addWidget(self.score_label,1)
        footer.addWidget(button('Scoring guide',lambda:scoring_guide(self)));layout.addLayout(footer)
        self.error=label('');layout.addWidget(self.error)
        controls=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(self.accept);controls.rejected.connect(self.reject);layout.addWidget(controls);self.preview()

    def preview(self,*args):
        if len(self.scores)!=len(METRICS):return
        try:self.score_label.setText('Overall: '+measurement(Decimal(overall_score({k:v.precise_value() for k,v in self.scores.items()}))/10000)+' / 5.00')
        except ValueError:self.score_label.setText('Complete all 20 ratings to calculate the overall score.')

    def accept(self):
        details={k:v.toPlainText() if isinstance(v,QPlainTextEdit) else v.text() for k,v in self.fields.items()}
        try:
            self.saved=self.panel.store.save_animal(self.type.currentData(),self.name.text(),details,
                {key:editor.precise_value() for key,editor in self.scores.items()},self.animal)
        except self.panel.host.errors as error:self.error.setText(str(error));return
        super().accept()


class AnimalProfile(QDialog):
    def __init__(self,parent,animal):
        super().__init__(parent);self.setWindowTitle(animal.name+' — Animal profile');self.resize(680,640)
        layout=QVBoxLayout(self);heading=label(animal.name);heading.setObjectName('heading');layout.addWidget(heading)
        score=label(f'{animal.group_name} / {animal.type_name} • Overall {measurement(Decimal(animal.overall)/10000)} / 5.00')
        score.setToolTip(f'Ranking score: {Decimal(animal.overall)/10000:.4f}');layout.addWidget(score)
        self.text=QPlainTextEdit();self.text.setReadOnly(True);lines=[]
        for name in DETAIL_FIELDS:lines.append(f'{name}: {animal.details[name] or "—"}')
        for title,_,names in SCORE_GROUPS:
            lines.extend(['',title]);lines.extend(f'{name}: {measurement(Decimal(animal.scores[name]))}' for name in names)
        self.text.setPlainText('\n'.join(lines));layout.addWidget(self.text,1);layout.addWidget(button('Close',self.accept))


class AnimalMoveDialog(QDialog):
    def __init__(self,panel,source,mode):
        super().__init__(panel);self.panel=panel;self.source=source;self.mode=mode;self.setMinimumWidth(480)
        self.setWindowTitle({'animal':'Move animal','type':'Move animal type','merge':'Merge animal types'}[mode])
        form=QFormLayout(self);form.addRow(label(source.name));self.destination=QComboBox();self.options={}
        if mode=='type':
            for group in panel.store.groups():
                if group.id!=source.group_id:self.destination.addItem(group.name,group.id)
        else:
            for kind,text in type_options(panel.store):
                if kind.id!=(source.type_id if mode=='animal' else source.id):
                    self.destination.addItem(text,kind.id);self.options[kind.id]=kind
        form.addRow('Destination group' if mode=='type' else 'Destination type',self.destination)
        if mode=='merge':form.addRow(label('Move all source animals to the destination, then delete the source type. Duplicate names stop the entire merge.',True))
        self.error=label('');form.addRow(self.error)
        actions=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        actions.button(QDialogButtonBox.StandardButton.Save).setText('Merge' if mode=='merge' else 'Move')
        actions.accepted.connect(self.accept);actions.rejected.connect(self.reject);form.addRow(actions)

    def accept(self):
        ident=self.destination.currentData()
        if not ident:self.error.setText('Create a different destination first.');return
        if self.mode=='merge' and QMessageBox.question(self,'Merge animal types',
                f'Move every animal from {self.source.name} to {self.destination.currentText()} and delete the source type?',
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        try:
            if self.mode=='animal':self.panel.store.move_animal(self.source,ident)
            elif self.mode=='type':self.panel.store.save_type(ident,self.source.name,self.source)
            else:self.panel.store.merge_types(self.source,self.options[ident])
        except self.panel.host.errors as error:self.error.setText(str(error));return
        super().accept()


class AnimalCategories(QDialog):
    def __init__(self,panel):
        super().__init__(panel);self.panel=panel;self.setWindowTitle('Animal groups and types');self.resize(680,540)
        layout=QVBoxLayout(self);layout.addWidget(label('Groups contain types; types contain ranked animal profiles.',True))
        self.tree=QTreeWidget();self.tree.setHeaderHidden(True);self.tree.setAccessibleName('Animal groups and types');layout.addWidget(self.tree,1)
        self.controls={}
        for actions in ((('Add group',self.add_group),('Add type',self.add_type),('Rename',self.rename)),
                        (('Move type…',lambda:self.move('type')),('Merge types…',lambda:self.move('merge')),('Delete…',self.delete))):
            row=QHBoxLayout()
            for text,fn in actions:self.controls[text]=button(text,fn);row.addWidget(self.controls[text])
            layout.addLayout(row)
        layout.addWidget(button('Close',self.accept));self.tree.itemSelectionChanged.connect(self.selection_changed);self.refresh()

    def selected(self):
        item=self.tree.currentItem()
        if not item:return None,None
        kind,ident=item.data(0,Qt.ItemDataRole.UserRole)
        return kind,self.panel.store.get_group(ident) if kind=='group' else self.panel.store.get_type(ident)

    def refresh(self,selected=None):
        if selected is None:
            kind,item=self.selected();selected=(kind,item.id) if item else None
        self.tree.blockSignals(True);self.tree.clear()
        for group in self.panel.store.groups():
            parent=QTreeWidgetItem([group.name]);parent.setData(0,Qt.ItemDataRole.UserRole,('group',group.id));self.tree.addTopLevelItem(parent);parent.setExpanded(True)
            if selected==('group',group.id):self.tree.setCurrentItem(parent)
            for kind in self.panel.store.types(group.id):
                child=QTreeWidgetItem([kind.name]);child.setData(0,Qt.ItemDataRole.UserRole,('type',kind.id));parent.addChild(child)
                if selected==('type',kind.id):self.tree.setCurrentItem(child)
        self.tree.blockSignals(False);self.selection_changed()

    def done(self,result):
        # A tree clears its selection while destroying items. Do not call
        # Python selection handlers on those partially destroyed items.
        self.tree.blockSignals(True)
        super().done(result)

    def selection_changed(self):
        kind,item=self.selected()
        for text in ('Add type','Rename','Delete…'):self.controls[text].setEnabled(item is not None)
        for text in ('Move type…','Merge types…'):self.controls[text].setEnabled(kind=='type' and item is not None)

    def changed(self,selected=None):self.panel.refresh();self.refresh(selected)
    def error(self,error):QMessageBox.warning(self,'Animal category not saved',str(error))

    def add_group(self):
        name,ok=QInputDialog.getText(self,'Add animal group','Group name')
        if not ok:return
        try:group=self.panel.store.save_group(name)
        except self.panel.host.errors as error:self.error(error);return
        self.changed(('group',group.id))

    def add_type(self):
        kind,item=self.selected()
        if not item:return
        name,ok=QInputDialog.getText(self,'Add animal type','Type name')
        if not ok:return
        try:result=self.panel.store.save_type(item.id if kind=='group' else item.group_id,name)
        except self.panel.host.errors as error:self.error(error);return
        self.changed(('type',result.id))

    def rename(self):
        kind,item=self.selected()
        if not item:return
        name,ok=QInputDialog.getText(self,'Rename animal '+kind,'New name',text=item.name)
        if not ok:return
        try:
            if kind=='group':self.panel.store.save_group(name,item)
            else:self.panel.store.save_type(item.group_id,name,item)
        except self.panel.host.errors as error:self.error(error);return
        self.changed((kind,item.id))

    def move(self,mode):
        kind,item=self.selected()
        if kind!='type' or not item:return
        dialog=AnimalMoveDialog(self.panel,item,mode)
        try:
            if dialog.exec()==QDialog.DialogCode.Accepted:self.changed()
        finally:dialog.deleteLater()

    def delete(self):
        kind,item=self.selected()
        if not item:return
        animals=self.panel.store.ranked(group_id=item.id) if kind=='group' else self.panel.store.ranked(type_id=item.id)
        question=f'Delete {kind} {item.name} and all {len(animals)} animal profiles inside it?'
        if kind=='group':question+=' All its types will also be deleted.'
        if QMessageBox.question(self,'Delete animal '+kind,question,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        try:
            if kind=='group':self.panel.store.delete_group(item)
            else:self.panel.store.delete_type(item)
        except self.panel.host.errors as error:self.error(error);return
        self.changed()


class AnimalsPanel(QWidget):
    def __init__(self,host):
        super().__init__();self.host=host;self.animals=[]
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(12)
        header=QHBoxLayout();heading=label('Animals');heading.setObjectName('heading');header.addWidget(heading,1)
        self.categories_button=button('Manage categories…',self.manage_categories);header.addWidget(self.categories_button)
        header.addWidget(button('Database path',lambda:QMessageBox.information(self,'Animals database',str(self.store.path))));layout.addLayout(header)
        filters=QHBoxLayout();self.view=QComboBox();self.view.addItems(['Top 64 overall','Group rankings','Type rankings'])
        self.group=QComboBox();self.type=QComboBox()
        for title,control in (('View',self.view),('Group',self.group),('Type',self.type)):
            control.setAccessibleName('Animal '+title.lower())
            control.setStyleSheet('QComboBox::drop-down { subcontrol-origin: padding; '
                                  'subcontrol-position: center right; margin-right: 3px; border: none; } '
                                  'QComboBox:disabled { color: #7d8d81; border-color: #333c35; }')
            filters.addWidget(label(title));filters.addWidget(control,1)
        layout.addLayout(filters)
        controls=QHBoxLayout();self.add_button=button('Add animal',self.add);self.edit_button=button('Edit',self.edit)
        self.profile_button=button('Profile',self.profile);self.move_button=button('Move…',self.move);self.delete_button=button('Delete…',self.delete)
        for control in (self.add_button,self.edit_button,self.profile_button,self.move_button,self.delete_button):controls.addWidget(control)
        controls.addStretch();controls.addWidget(button('Export CSV…',self.export));controls.addWidget(button('Reload',self.refresh));layout.addLayout(controls)
        self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(['Rank','Animal','Score / 5','Group','Type'])
        self.table.verticalHeader().hide();self.table.setWordWrap(False);self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows);self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch);layout.addWidget(self.table,1)
        footer=QHBoxLayout();self.summary=label('');footer.addWidget(self.summary,1)
        self.import_button=button('Import PRP folder…',self.import_folder);footer.addWidget(self.import_button);layout.addLayout(footer)
        self.view.currentIndexChanged.connect(self.refresh);self.group.currentIndexChanged.connect(self.refresh);self.type.currentIndexChanged.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self.selection_changed);self.table.cellDoubleClicked.connect(lambda *_:self.profile());self.refresh()

    @property
    def store(self):return self.host.animals_store
    def selected(self):return self.animals[self.table.currentRow()] if 0<=self.table.currentRow()<len(self.animals) else None

    def refresh(self,*args):
        selected=self.selected();group_id=self.group.currentData();type_id=self.type.currentData()
        self.group.blockSignals(True);self.group.clear()
        for group in self.store.groups():self.group.addItem(group.name,group.id)
        if self.group.findData(group_id)>=0:self.group.setCurrentIndex(self.group.findData(group_id))
        self.group.blockSignals(False);self.type.blockSignals(True);self.type.clear()
        for kind in self.store.types(self.group.currentData()) if self.group.currentData() else []:self.type.addItem(kind.name,kind.id)
        if self.type.findData(type_id)>=0:self.type.setCurrentIndex(self.type.findData(type_id))
        self.type.blockSignals(False);mode=self.view.currentIndex()
        self.group.setEnabled(mode!=0 and self.group.count()>0);self.type.setEnabled(mode==2 and self.type.count()>0)
        self.animals=(self.store.ranked(limit=64) if mode==0 else self.store.ranked(group_id=self.group.currentData()) if mode==1 and self.group.currentData()
                      else self.store.ranked(type_id=self.type.currentData()) if mode==2 and self.type.currentData() else [])
        self.table.setRowCount(len(self.animals))
        for row,animal in enumerate(self.animals):
            for column,value in enumerate((str(row+1),animal.name,measurement(Decimal(animal.overall)/10000),animal.group_name,animal.type_name)):
                item=QTableWidgetItem(value);item.setToolTip(value if column!=2 else f'Ranking score: {Decimal(animal.overall)/10000:.4f}')
                self.table.setItem(row,column,item)
            if selected and animal.id==selected.id:self.table.selectRow(row)
        self.summary.setText(f'{len(self.animals)} animals shown • Original PRP weighting: 50% / 35% / 15%.' if self.animals else
                             'No animals in this view. Create a group and type in Manage categories, then add a profile or import PRP data.')
        self.add_button.setEnabled(bool(self.store.types()));self.selection_changed()

    def selection_changed(self):
        for control in (self.edit_button,self.profile_button,self.move_button,self.delete_button):control.setEnabled(self.selected() is not None)

    def show_type(self,ident):
        kind=self.store.get_type(ident);self.refresh()
        if kind:
            self.group.setCurrentIndex(self.group.findData(kind.group_id));self.type.setCurrentIndex(self.type.findData(ident));self.view.setCurrentIndex(2)
        self.refresh()

    def add(self):
        dialog=AnimalEditor(self)
        try:
            if dialog.exec()==QDialog.DialogCode.Accepted:self.show_type(dialog.saved.type_id)
        finally:dialog.deleteLater()
    def edit(self):
        animal=self.selected()
        if animal:
            dialog=AnimalEditor(self,animal)
            try:
                if dialog.exec()==QDialog.DialogCode.Accepted:self.refresh()
            finally:dialog.deleteLater()
    def profile(self):
        animal=self.selected()
        if animal:
            dialog=AnimalProfile(self,animal)
            try:dialog.exec()
            finally:dialog.deleteLater()
    def move(self):
        animal=self.selected()
        if animal:
            dialog=AnimalMoveDialog(self,animal,'animal')
            try:
                if dialog.exec()==QDialog.DialogCode.Accepted:self.show_type(dialog.destination.currentData())
            finally:dialog.deleteLater()
    def delete(self):
        animal=self.selected()
        if not animal:return
        if QMessageBox.question(self,'Delete animal',f'Delete the profile for {animal.name}?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        try:self.store.delete_animal(animal)
        except self.host.errors as error:self.host.show_error(error);return
        self.refresh()

    def export(self):
        default='top_64_global.csv' if self.view.currentIndex()==0 else 'combined_summary.csv' if self.view.currentIndex()==1 else 'animal-rankings.csv'
        filename,_=QFileDialog.getSaveFileName(self,'Export animal rankings',default,'CSV files (*.csv)')
        if not filename:return
        try:path=export_rankings(filename,self.animals)
        except self.host.errors as error:QMessageBox.warning(self,'Export not saved',str(error));return
        QMessageBox.information(self,'Animal rankings exported',str(path))

    def import_folder(self):
        folder=QFileDialog.getExistingDirectory(self,'Choose the PRP animals folder containing group folders')
        if not folder:return
        if QMessageBox.question(self,'Import PRP data','Import groups, types, and profiles from this folder? Original CSV files stay unchanged. Duplicate animal names stop the entire import.',
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        try:counts=self.store.import_catalog(read_prp_folder(folder))
        except self.host.errors as error:QMessageBox.warning(self,'PRP data not imported',str(error));return
        self.refresh();QMessageBox.information(self,'PRP data imported',f'Added {counts[0]} groups, {counts[1]} types, and {counts[2]} animals.')

    def manage_categories(self):
        dialog=AnimalCategories(self)
        try:dialog.exec()
        finally:dialog.deleteLater()
