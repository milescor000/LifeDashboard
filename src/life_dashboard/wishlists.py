"""Simple recipient switching and immediately saved freeform gift ideas."""
from PySide6.QtWidgets import QComboBox,QHBoxLayout,QInputDialog,QMessageBox,QPlainTextEdit,QVBoxLayout,QWidget

from .calendar_app import button,label


class WishlistsPanel(QWidget):
    def __init__(self,host):
        super().__init__()
        self.host=host;self.profile=None;self.loading=False;self.dirty=False
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0)
        heading=QHBoxLayout();title=label('Wishlists');title.setObjectName('heading');heading.addWidget(title,1)
        heading.addWidget(button('Database path',lambda:QMessageBox.information(self,'Wishlists database',str(self.store.path))))
        layout.addLayout(heading)
        controls=QHBoxLayout();controls.addWidget(label('Person'))
        self.people=QComboBox();self.people.setAccessibleName('Wishlist person');controls.addWidget(self.people,1)
        self.add_button=button('Add person',self.add_person);controls.addWidget(self.add_button)
        self.delete_button=button('Delete person…',self.delete_person);controls.addWidget(self.delete_button)
        layout.addLayout(controls)
        self.description=label('');layout.addWidget(self.description)
        self.editor=QPlainTextEdit();self.editor.setAccessibleName('Gift ideas')
        self.editor.setPlaceholderText('Type gift ideas here, one per line or in any format you prefer. Changes save automatically.')
        layout.addWidget(self.editor,1)
        status=QHBoxLayout();self.status=label('');status.addWidget(self.status,1)
        self.retry_button=button('Retry saving',self.flush);status.addWidget(self.retry_button)
        self.reload_button=button('Reload saved list…',self.reload_saved);status.addWidget(self.reload_button)
        layout.addLayout(status)
        self.people.currentIndexChanged.connect(self.change_person)
        self.editor.textChanged.connect(self.text_changed)
        self.refresh()

    @property
    def store(self):return self.host.wishlists_store

    def set_status(self,text,failed=False):
        self.status.setText(text)
        self.status.setStyleSheet('color: #ffb9bd;' if failed else 'color: #8cf0ad;')
        self.retry_button.setVisible(failed);self.reload_button.setVisible(failed)

    def text_changed(self):
        if self.loading or self.profile is None:return
        self.dirty=self.editor.toPlainText()!=self.profile.notes
        self.flush()

    def flush(self):
        if not self.dirty or self.profile is None:return True
        try:self.profile=self.store.save_notes(self.profile,self.editor.toPlainText())
        except self.host.errors as error:
            self.set_status(f'Not saved: {error}',True)
            return False
        self.dirty=False;self.set_status('Saved locally')
        return True

    def refresh(self,preferred_id=None):
        if not self.flush():return
        profiles=self.store.list_profiles()
        preferred_id=preferred_id or (self.profile.id if self.profile else None)
        ids={profile.id for profile in profiles}
        selected=preferred_id if preferred_id in ids else self.store.selected_id()
        if selected not in ids:selected=profiles[0].id if profiles else None
        self.loading=True;self.people.blockSignals(True)
        try:
            self.people.clear()
            for profile in profiles:self.people.addItem(profile.name,profile.id)
            self.people.setCurrentIndex(self.people.findData(selected))
            self.load_profile(next((profile for profile in profiles if profile.id==selected),None))
        finally:
            self.people.blockSignals(False);self.loading=False

    def load_profile(self,profile):
        self.profile=profile
        text=profile.notes if profile else ''
        self.editor.blockSignals(True)
        try:
            if self.editor.toPlainText()!=text:self.editor.setPlainText(text)
        finally:self.editor.blockSignals(False)
        self.dirty=False;self.editor.setEnabled(profile is not None)
        self.people.setEnabled(profile is not None);self.delete_button.setEnabled(profile is not None)
        self.description.setText(f'Gift ideas for {profile.name}' if profile else 'No people yet. Add a person to start a gift list.')
        self.set_status('Saved locally' if profile else 'Gift lists save automatically as you type.')

    def change_person(self,*args):
        ident=self.people.currentData()
        if self.loading or (self.profile and ident==self.profile.id):return
        if not self.flush():
            self.people.blockSignals(True);self.people.setCurrentIndex(self.people.findData(self.profile.id));self.people.blockSignals(False)
            return
        try:
            self.store.select_profile(ident)
            self.load_profile(self.store.get_profile(ident) if ident else None)
        except self.host.errors as error:
            self.refresh();self.host.show_error(error)

    def add_person(self):
        if not self.flush():return
        name,accepted=QInputDialog.getText(self,'Add person','Name')
        if not accepted:return
        try:profile=self.store.add_profile(name)
        except self.host.errors as error:
            QMessageBox.warning(self,'Person not added',str(error));return
        self.refresh(profile.id)

    def delete_person(self):
        if self.profile is None or not self.flush():return
        profile=self.profile
        if QMessageBox.question(self,'Delete wishlist profile',
            f'Delete {profile.name} and their entire gift list? This cannot be undone in the app.',
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        try:self.store.delete_profile(profile)
        except self.host.errors as error:
            self.host.show_error(error);return
        self.profile=None;self.refresh()

    def reload_saved(self):
        if self.dirty and QMessageBox.question(self,'Discard unsaved gift ideas',
            'Discard the unsaved text in this editor and reload the saved list? Copy any text you want to keep first.',
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        self.dirty=False;self.refresh()
