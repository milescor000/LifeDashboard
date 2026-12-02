"""Local Pokemon Unbound nickname themes and records, independent of other tabs."""
from dataclasses import dataclass
from uuid import uuid4

from .calendar_store import ConflictError, StoreError, database_path
from .sqlite_store import SQLiteStore

POKEMON_TYPES = ('Normal', 'Fire', 'Water', 'Electric', 'Grass', 'Ice',
                 'Fighting', 'Poison', 'Ground', 'Flying', 'Psychic', 'Bug',
                 'Rock', 'Ghost', 'Dragon', 'Dark', 'Steel', 'Fairy')


def check_type(pokemon_type):
    if pokemon_type not in POKEMON_TYPES:
        raise ValueError('Choose one of the 18 Pokemon types.')


@dataclass(frozen=True)
class NicknameTheme:
    pokemon_type: str
    text: str
    revision: int


@dataclass(frozen=True)
class Nickname:
    id: str
    pokemon_type: str
    pokemon: str
    nickname: str
    revision: int


class PokemonStore(SQLiteStore):
    def __init__(self, path=None):
        super().__init__(path or database_path().with_name('pokemon.sqlite3'))

    def _migrate(self):
        version = self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables = {r[0] for r in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0, 1) or (version == 0 and tables):
            raise StoreError('Unsupported Pokemon database; existing data was not reset.')
        if version == 1:
            for table, columns in (
                ('pokemon_themes', {'pokemon_type', 'text', 'revision'}),
                ('pokemon_nicknames', {'id', 'pokemon_type', 'pokemon', 'nickname', 'revision'}),
            ):
                if not columns <= {r[1] for r in self.connection.execute(f'PRAGMA table_info({table})')}:
                    raise StoreError('Incomplete Pokemon database; existing data was not reset.')
            self.validate()
            return
        with self.transaction():
            self.connection.execute('''CREATE TABLE pokemon_themes (
                pokemon_type TEXT PRIMARY KEY, text TEXT NOT NULL DEFAULT '',
                revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0))''')
            self.connection.execute('''CREATE TABLE pokemon_nicknames (
                id TEXT PRIMARY KEY, pokemon_type TEXT NOT NULL REFERENCES pokemon_themes(pokemon_type),
                pokemon TEXT NOT NULL CHECK(trim(pokemon)!=''),
                nickname TEXT NOT NULL CHECK(trim(nickname)!=''),
                revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0))''')
            self.connection.executemany('INSERT INTO pokemon_themes(pokemon_type) VALUES(?)',
                                        ((name,) for name in POKEMON_TYPES))
            self.connection.execute('CREATE INDEX pokemon_nicknames_by_type ON pokemon_nicknames(pokemon_type)')
            self.connection.execute('PRAGMA user_version=1')

    def theme(self, pokemon_type):
        check_type(pokemon_type)
        row = self.connection.execute('SELECT pokemon_type,text,revision FROM pokemon_themes WHERE pokemon_type=?',
                                      (pokemon_type,)).fetchone()
        if row is None:
            raise StoreError('Missing Pokemon type theme; existing data was not reset.')
        return NicknameTheme(*tuple(row))

    def save_theme(self, theme, text):
        check_type(theme.pokemon_type)
        text = text.strip()
        with self.transaction():
            if self.connection.execute('UPDATE pokemon_themes SET text=?,revision=revision+1 WHERE pokemon_type=? AND revision=?',
                                       (text, theme.pokemon_type, theme.revision)).rowcount != 1:
                raise ConflictError('This theme changed elsewhere. Reopen it before editing.')
        return NicknameTheme(theme.pokemon_type, text, theme.revision + 1)

    def list_nicknames(self, pokemon_type):
        check_type(pokemon_type)
        rows = self.connection.execute('SELECT id,pokemon_type,pokemon,nickname,revision FROM pokemon_nicknames WHERE pokemon_type=?',
                                       (pokemon_type,))
        return sorted((Nickname(*tuple(row)) for row in rows),
                      key=lambda entry: (entry.pokemon.casefold(), entry.nickname.casefold(), entry.id))

    def save_nickname(self, pokemon_type, pokemon, nickname, entry=None):
        check_type(pokemon_type)
        pokemon, nickname = pokemon.strip(), nickname.strip()
        if not pokemon or not nickname:
            raise ValueError('Enter both the Pokemon/species and its used nickname.')
        ident, revision = (entry.id, entry.revision + 1) if entry else (uuid4().hex, 1)
        with self.transaction():
            if entry:
                if self.connection.execute('UPDATE pokemon_nicknames SET pokemon_type=?,pokemon=?,nickname=?,revision=revision+1 WHERE id=? AND revision=?',
                                           (pokemon_type, pokemon, nickname, ident, entry.revision)).rowcount != 1:
                    raise ConflictError('This nickname changed elsewhere. Reload before editing.')
            else:
                self.connection.execute('INSERT INTO pokemon_nicknames(id,pokemon_type,pokemon,nickname) VALUES(?,?,?,?)',
                                        (ident, pokemon_type, pokemon, nickname))
        return Nickname(ident, pokemon_type, pokemon, nickname, revision)

    def delete_nickname(self, entry):
        with self.transaction():
            if self.connection.execute('DELETE FROM pokemon_nicknames WHERE id=? AND revision=?',
                                       (entry.id, entry.revision)).rowcount != 1:
                raise ConflictError('This nickname changed elsewhere. Reload before deleting.')

    def validate(self):
        themes = list(self.connection.execute('SELECT * FROM pokemon_themes'))
        if {r['pokemon_type'] for r in themes} != set(POKEMON_TYPES) or len(themes) != len(POKEMON_TYPES):
            raise StoreError('Invalid Pokemon types; all 18 themes must be present.')
        for row in themes:
            if (not isinstance(row['text'], str) or row['text'] != row['text'].strip()
                    or type(row['revision']) is not int or row['revision'] < 1):
                raise StoreError('Invalid Pokemon theme.')
        for row in self.connection.execute('SELECT * FROM pokemon_nicknames'):
            if (row['pokemon_type'] not in POKEMON_TYPES
                    or any(not isinstance(row[key], str) or not row[key].strip() or row[key] != row[key].strip()
                           for key in ('id', 'pokemon', 'nickname'))
                    or type(row['revision']) is not int or row['revision'] < 1):
                raise StoreError('Invalid Pokemon nickname record.')
