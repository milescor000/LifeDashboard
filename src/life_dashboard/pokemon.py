"""Type-by-type nickname notebook for a Pokemon Unbound playthrough."""
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QGroupBox, QHBoxLayout, QHeaderView, QLineEdit, QMessageBox, QPlainTextEdit,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .calendar_app import button, label
from .pokemon_store import POKEMON_TYPES


class ThemeDialog(QDialog):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel, self.theme = panel, panel.store.theme(panel.pokemon_type())
        self.setWindowTitle(self.theme.pokemon_type + ' nickname theme')
        self.resize(480, 300)
        layout = QVBoxLayout(self)
        layout.addWidget(label('Describe the overarching theme for this type. Leave it blank to clear the theme.'))
        self.text = QPlainTextEdit(self.theme.text)
        self.text.setAccessibleName(self.theme.pokemon_type + ' nickname theme')
        layout.addWidget(self.text)
        self.error = label(''); layout.addWidget(self.error)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(self.accept); actions.rejected.connect(self.reject); layout.addWidget(actions)

    def accept(self):
        try:
            self.panel.store.save_theme(self.theme, self.text.toPlainText())
        except self.panel.host.errors as error:
            self.error.setText(str(error)); return
        super().accept()


class NicknameDialog(QDialog):
    def __init__(self, panel, entry=None):
        super().__init__(panel)
        self.panel, self.entry = panel, entry
        self.setWindowTitle('Edit nickname' if entry else 'Add used nickname')
        self.setMinimumWidth(440)
        layout = QFormLayout(self)
        self.type = QComboBox(); self.type.addItems(POKEMON_TYPES)
        self.type.setCurrentText(entry.pokemon_type if entry else panel.pokemon_type())
        self.pokemon = QLineEdit(entry.pokemon if entry else '')
        self.nickname = QLineEdit(entry.nickname if entry else '')
        layout.addRow('Theme type', self.type)
        layout.addRow('Pokemon / species', self.pokemon)
        layout.addRow('Used nickname', self.nickname)
        self.error = label(''); layout.addRow(self.error)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(self.accept); actions.rejected.connect(self.reject); layout.addRow(actions)

    def accept(self):
        try:
            self.panel.store.save_nickname(self.type.currentText(), self.pokemon.text(), self.nickname.text(), self.entry)
        except self.panel.host.errors as error:
            self.error.setText(str(error)); return
        super().accept()


class PokemonPanel(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host, self.entries = host, []
        layout = QVBoxLayout(self); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(14)
        header = QHBoxLayout(); heading = label('Pokemon'); heading.setObjectName('heading')
        header.addWidget(heading, 1)
        header.addWidget(button('Database path', lambda: QMessageBox.information(self, 'Pokemon database', str(self.store.path))))
        layout.addLayout(header)
        layout.addWidget(label('Pokemon Unbound • Choose a type to manage its nickname theme and used names.', True))
        types = QHBoxLayout(); type_label = label('Pokemon type')
        self.type = QComboBox(); self.type.addItems(POKEMON_TYPES); self.type.setMinimumWidth(180)
        self.type.setAccessibleName('Pokemon type'); type_label.setBuddy(self.type)
        types.addWidget(type_label); types.addWidget(self.type); types.addStretch(); layout.addLayout(types)
        theme_box = QGroupBox('Nickname theme'); theme_layout = QVBoxLayout(theme_box)
        self.theme_text = QPlainTextEdit(); self.theme_text.setReadOnly(True); self.theme_text.setMaximumHeight(110)
        self.theme_text.setAccessibleName('Saved nickname theme'); theme_layout.addWidget(self.theme_text)
        self.theme_button = button('Edit theme', self.edit_theme); theme_layout.addWidget(self.theme_button)
        layout.addWidget(theme_box)
        actions = QHBoxLayout()
        self.add_button = button('Add nickname', self.add)
        self.edit_button = button('Edit nickname', self.edit)
        self.delete_button = button('Delete nickname…', self.delete)
        for control in (self.add_button, self.edit_button, self.delete_button): actions.addWidget(control)
        actions.addStretch(); actions.addWidget(button('Reload', self.refresh)); layout.addLayout(actions)
        self.table = QTableWidget(0, 2); self.table.setHorizontalHeaderLabels(['Pokemon / species', 'Used nickname'])
        self.table.verticalHeader().hide(); self.table.setWordWrap(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setAccessibleName('Used nicknames for the selected Pokemon type')
        layout.addWidget(self.table, 1); self.empty = label(''); layout.addWidget(self.empty)
        self.type.currentTextChanged.connect(self.type_changed)
        self.table.itemSelectionChanged.connect(self.selection_changed)
        self.table.cellDoubleClicked.connect(lambda *_: self.edit())
        self.refresh()

    @property
    def store(self): return self.host.pokemon_store

    def pokemon_type(self): return self.type.currentText()

    def selected(self):
        return self.entries[self.table.currentRow()] if 0 <= self.table.currentRow() < len(self.entries) else None

    def type_changed(self, *_):
        self.table.clearSelection(); self.table.setCurrentCell(-1, -1); self.refresh()

    def refresh(self):
        selected = self.selected()
        theme = self.store.theme(self.pokemon_type())
        self.theme_text.setPlainText(theme.text)
        self.theme_text.setPlaceholderText(f'No theme yet for {theme.pokemon_type}. Choose Edit theme to add one.')
        self.entries = self.store.list_nicknames(self.pokemon_type())
        self.table.setRowCount(len(self.entries))
        for row, entry in enumerate(self.entries):
            for column, value in enumerate((entry.pokemon, entry.nickname)):
                item = QTableWidgetItem(value); item.setToolTip(value); self.table.setItem(row, column, item)
            if selected and selected.id == entry.id: self.table.selectRow(row)
        self.empty.setText(f'No nicknames recorded for {theme.pokemon_type} yet. Add a used nickname to start.' if not self.entries
                           else f'{len(self.entries)} used nickname records for {theme.pokemon_type}.')
        self.selection_changed()

    def selection_changed(self):
        enabled = self.selected() is not None
        self.edit_button.setEnabled(enabled); self.delete_button.setEnabled(enabled)

    def edit_theme(self):
        if ThemeDialog(self).exec() == QDialog.DialogCode.Accepted: self.refresh()

    def add(self):
        dialog = NicknameDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.type.setCurrentText(dialog.type.currentText()); self.refresh()

    def edit(self):
        entry = self.selected()
        if entry:
            dialog = NicknameDialog(self, entry)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.type.setCurrentText(dialog.type.currentText()); self.refresh()

    def delete(self):
        entry = self.selected()
        if entry and QMessageBox.question(self, 'Delete nickname', f'Delete {entry.nickname} for {entry.pokemon}?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            try:
                self.store.delete_nickname(entry)
            except self.host.errors as error:
                self.host.show_error(error); return
            self.refresh()
