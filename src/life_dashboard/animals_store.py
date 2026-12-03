"""Transactional animal groups, types, profiles, and PRP-compatible rankings."""
from dataclasses import dataclass
import json
from uuid import uuid4

from .animals_policy import DETAIL_FIELDS,normalize_scores,overall_score
from .calendar_store import ConflictError,StoreError,database_path
from .sqlite_store import SQLiteStore


@dataclass(frozen=True)
class AnimalGroup:
    id: str
    name: str
    revision: int


@dataclass(frozen=True)
class AnimalType:
    id: str
    group_id: str
    name: str
    revision: int


@dataclass(frozen=True)
class Animal:
    id: str
    type_id: str
    name: str
    details: dict
    scores: dict
    overall: int
    revision: int
    group_name: str
    type_name: str


def clean_name(name):
    if not isinstance(name,str) or not name.strip():raise ValueError('Enter a nonblank name.')
    return name.strip()


class AnimalsStore(SQLiteStore):
    def __init__(self,path=None):
        super().__init__(path or database_path().with_name('animals.sqlite3'))

    def _migrate(self):
        version=self.connection.execute('PRAGMA user_version').fetchone()[0]
        tables={r[0] for r in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0,1) or (version==0 and tables):raise StoreError('Unsupported Animals database; existing data was not reset.')
        if version==1:
            for table,columns in {
                'animal_groups':{'id','name','name_key','revision'},
                'animal_types':{'id','group_id','name','name_key','revision'},
                'animals':{'id','type_id','name','name_key','details','scores','overall','revision'},
            }.items():
                if not columns<={r[1] for r in self.connection.execute(f'PRAGMA table_info({table})')}:
                    raise StoreError('Incomplete Animals database; existing data was not reset.')
            return
        with self.transaction():
            self.connection.execute('''CREATE TABLE animal_groups (
                id TEXT NOT NULL PRIMARY KEY,name TEXT NOT NULL CHECK(trim(name)!=''),name_key TEXT NOT NULL UNIQUE,
                revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0))''')
            self.connection.execute('''CREATE TABLE animal_types (
                id TEXT NOT NULL PRIMARY KEY,group_id TEXT NOT NULL REFERENCES animal_groups(id) ON DELETE CASCADE,
                name TEXT NOT NULL CHECK(trim(name)!=''),name_key TEXT NOT NULL,
                revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),UNIQUE(group_id,name_key))''')
            self.connection.execute('''CREATE TABLE animals (
                id TEXT NOT NULL PRIMARY KEY,type_id TEXT NOT NULL REFERENCES animal_types(id) ON DELETE CASCADE,
                name TEXT NOT NULL CHECK(trim(name)!=''),name_key TEXT NOT NULL,details TEXT NOT NULL,scores TEXT NOT NULL,
                overall INTEGER NOT NULL CHECK(typeof(overall)='integer' AND overall BETWEEN 10000 AND 50000),
                revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),UNIQUE(type_id,name_key))''')
            self.connection.execute('CREATE INDEX animals_rank ON animals(overall DESC,name_key)')
            self.connection.execute('PRAGMA user_version=1')

    def groups(self):
        return [AnimalGroup(*tuple(r)) for r in self.connection.execute('SELECT id,name,revision FROM animal_groups ORDER BY name_key,id')]

    def types(self,group_id=None):
        return [AnimalType(*tuple(r)) for r in self.connection.execute(
            'SELECT id,group_id,name,revision FROM animal_types'+(' WHERE group_id=?' if group_id else '')+' ORDER BY name_key,id',
            (group_id,) if group_id else ())]

    def get_group(self,ident):
        row=self.connection.execute('SELECT id,name,revision FROM animal_groups WHERE id=?',(ident,)).fetchone()
        return AnimalGroup(*tuple(row)) if row else None

    def get_type(self,ident):
        row=self.connection.execute('SELECT id,group_id,name,revision FROM animal_types WHERE id=?',(ident,)).fetchone()
        return AnimalType(*tuple(row)) if row else None

    def _unique(self,table,name,parent=None,exclude=''):
        parent_clause=' AND group_id=?' if table=='animal_types' else ' AND type_id=?' if table=='animals' else ''
        args=[name.casefold(),exclude]+([parent] if parent_clause else [])
        if self.connection.execute(f'SELECT 1 FROM {table} WHERE name_key=? AND id!=?'+parent_clause,args).fetchone():
            raise ValueError('That name already exists in the destination. Rename it before moving or adding.')

    @staticmethod
    def _check(current,expected):
        if current is None or current.revision!=expected.revision:
            raise ConflictError('This item or its contents changed elsewhere. Reload before changing it.')

    def _touch(self,type_ids=(),group_ids=()):
        groups=set(group_ids)
        for ident in set(type_ids):
            kind=self.get_type(ident)
            if kind:
                groups.add(kind.group_id)
                self.connection.execute('UPDATE animal_types SET revision=revision+1 WHERE id=?',(ident,))
        for ident in groups:self.connection.execute('UPDATE animal_groups SET revision=revision+1 WHERE id=?',(ident,))

    def _insert_group(self,name):
        self._unique('animal_groups',name);ident=uuid4().hex
        self.connection.execute('INSERT INTO animal_groups(id,name,name_key) VALUES(?,?,?)',(ident,name,name.casefold()))
        return ident

    def save_group(self,name,group=None):
        name=clean_name(name)
        with self.transaction():
            if group:
                self._check(self.get_group(group.id),group);self._unique('animal_groups',name,exclude=group.id)
                self.connection.execute('UPDATE animal_groups SET name=?,name_key=?,revision=revision+1 WHERE id=?',(name,name.casefold(),group.id));ident=group.id
            else:ident=self._insert_group(name)
        return self.get_group(ident)

    def _insert_type(self,group_id,name):
        if not self.get_group(group_id):raise ValueError('Choose an existing animal group.')
        self._unique('animal_types',name,group_id);ident=uuid4().hex
        self.connection.execute('INSERT INTO animal_types(id,group_id,name,name_key) VALUES(?,?,?,?)',(ident,group_id,name,name.casefold()))
        self._touch(group_ids=[group_id]);return ident

    def save_type(self,group_id,name,kind=None):
        name=clean_name(name)
        with self.transaction():
            if kind:
                self._check(self.get_type(kind.id),kind)
                if not self.get_group(group_id):raise ValueError('Choose an existing animal group.')
                self._unique('animal_types',name,group_id,kind.id)
                self.connection.execute('UPDATE animal_types SET group_id=?,name=?,name_key=?,revision=revision+1 WHERE id=?',
                    (group_id,name,name.casefold(),kind.id));ident=kind.id
                self._touch(group_ids=[kind.group_id,group_id])
            else:ident=self._insert_type(group_id,name)
        return self.get_type(ident)

    def delete_group(self,group):
        with self.transaction():
            self._check(self.get_group(group.id),group)
            self.connection.execute('DELETE FROM animal_groups WHERE id=?',(group.id,))

    def delete_type(self,kind):
        with self.transaction():
            self._check(self.get_type(kind.id),kind)
            self.connection.execute('DELETE FROM animal_types WHERE id=?',(kind.id,));self._touch(group_ids=[kind.group_id])

    @staticmethod
    def payload(name,details,scores):
        name=clean_name(name)
        if not isinstance(details,dict) or set(details)!=set(DETAIL_FIELDS) or any(not isinstance(v,str) for v in details.values()):
            raise ValueError('Provide all animal profile fields as text; optional fields may be blank.')
        return name,{key:details[key].strip() for key in DETAIL_FIELDS},normalize_scores(scores)

    def _insert_animal(self,type_id,name,details,scores):
        if not self.get_type(type_id):raise ValueError('Create an animal group and type first.')
        self._unique('animals',name,type_id);ident=uuid4().hex
        self.connection.execute('INSERT INTO animals(id,type_id,name,name_key,details,scores,overall) VALUES(?,?,?,?,?,?,?)',
            (ident,type_id,name,name.casefold(),json.dumps(details,ensure_ascii=False),json.dumps(scores),overall_score(scores)))
        self._touch(type_ids=[type_id]);return ident

    def save_animal(self,type_id,name,details,scores,animal=None):
        name,details,scores=self.payload(name,details,scores)
        with self.transaction():
            if animal:
                self._check(self.get_animal(animal.id),animal)
                if type_id!=animal.type_id:raise ValueError('Use Move to change an animal’s type.')
                self._unique('animals',name,type_id,animal.id)
                self.connection.execute('UPDATE animals SET name=?,name_key=?,details=?,scores=?,overall=?,revision=revision+1 WHERE id=?',
                    (name,name.casefold(),json.dumps(details,ensure_ascii=False),json.dumps(scores),overall_score(scores),animal.id))
                ident=animal.id;self._touch(type_ids=[type_id])
            else:ident=self._insert_animal(type_id,name,details,scores)
        return self.get_animal(ident)

    def ranked(self,group_id=None,type_id=None,limit=None):
        conditions=[];args=[]
        for column,value in (('t.group_id',group_id),('a.type_id',type_id)):
            if value is not None:conditions.append(column+'=?');args.append(value)
        query='''SELECT a.id,a.type_id,a.name,a.details,a.scores,a.overall,a.revision,g.name,t.name FROM animals a
            JOIN animal_types t ON t.id=a.type_id JOIN animal_groups g ON g.id=t.group_id'''
        if conditions:query+=' WHERE '+' AND '.join(conditions)
        query+=' ORDER BY a.overall DESC,a.name_key,g.name_key,t.name_key,a.id'
        if limit is not None:
            if type(limit) is not int or limit<1:raise ValueError('Choose a positive ranking limit.')
            query+=' LIMIT ?';args.append(limit)
        return [Animal(r[0],r[1],r[2],json.loads(r[3]),json.loads(r[4]),r[5],r[6],r[7],r[8]) for r in self.connection.execute(query,args)]

    def get_animal(self,ident):
        row=self.connection.execute('''SELECT a.id,a.type_id,a.name,a.details,a.scores,a.overall,a.revision,g.name,t.name
            FROM animals a JOIN animal_types t ON t.id=a.type_id JOIN animal_groups g ON g.id=t.group_id WHERE a.id=?''',(ident,)).fetchone()
        return Animal(row[0],row[1],row[2],json.loads(row[3]),json.loads(row[4]),row[5],row[6],row[7],row[8]) if row else None

    def delete_animal(self,animal):
        with self.transaction():
            self._check(self.get_animal(animal.id),animal)
            self.connection.execute('DELETE FROM animals WHERE id=?',(animal.id,));self._touch(type_ids=[animal.type_id])

    def move_animal(self,animal,destination):
        with self.transaction():
            self._check(self.get_animal(animal.id),animal)
            if not self.get_type(destination):raise ValueError('Choose an existing destination type.')
            if animal.type_id==destination:raise ValueError('Choose a different destination type.')
            self._unique('animals',animal.name,destination)
            self.connection.execute('UPDATE animals SET type_id=?,revision=revision+1 WHERE id=?',(destination,animal.id))
            self._touch(type_ids=[animal.type_id,destination])
        return self.get_animal(animal.id)

    def merge_types(self,source,destination):
        if source.id==destination.id:raise ValueError('Choose a different destination type.')
        with self.transaction():
            self._check(self.get_type(source.id),source);self._check(self.get_type(destination.id),destination)
            if self.connection.execute('SELECT 1 FROM animals a JOIN animals b ON a.name_key=b.name_key WHERE a.type_id=? AND b.type_id=?',
                                       (source.id,destination.id)).fetchone():
                raise ValueError('The destination has an animal with the same name. Rename duplicates before merging; nothing was moved.')
            self.connection.execute('UPDATE animals SET type_id=?,revision=revision+1 WHERE type_id=?',(destination.id,source.id))
            self.connection.execute('DELETE FROM animal_types WHERE id=?',(source.id,))
            self._touch(type_ids=[destination.id],group_ids=[source.group_id])

    def import_catalog(self,catalog):
        prepared=[]
        for group,kind,animals in catalog:
            prepared.append((clean_name(group),clean_name(kind) if kind is not None else None,
                [self.payload(*animal) for animal in animals]))
            if kind is None and animals:raise ValueError('Animals require a type.')
        counts=[0,0,0]
        with self.transaction():
            for group,kind,animals in prepared:
                parent=next((g for g in self.groups() if g.name.casefold()==group.casefold()),None)
                group_id=parent.id if parent else self._insert_group(group);counts[0]+=int(parent is None)
                if kind is None:continue
                current=next((t for t in self.types(group_id) if t.name.casefold()==kind.casefold()),None)
                type_id=current.id if current else self._insert_type(group_id,kind);counts[1]+=int(current is None)
                for name,details,scores in animals:
                    self._insert_animal(type_id,name,details,scores);counts[2]+=1
        return tuple(counts)

    def validate(self):
        for table in ('animal_groups','animal_types','animals'):
            for row in self.connection.execute(f'SELECT * FROM {table}'):
                if (not isinstance(row['id'],str) or not row['id'] or row['name']!=clean_name(row['name'])
                        or row['name_key']!=row['name'].casefold() or type(row['revision']) is not int or row['revision']<1):
                    raise StoreError('Invalid animal name, identity, or revision.')
                if table=='animals':
                    details=json.loads(row['details']);scores=json.loads(row['scores'])
                    _,normalized,ratings=self.payload(row['name'],details,scores)
                    if details!=normalized or scores!=ratings or type(row['overall']) is not int or row['overall']!=overall_score(scores):
                        raise StoreError('Invalid animal profile or weighted score.')
        if self.connection.execute('PRAGMA foreign_key_check').fetchall():raise StoreError('Invalid animal category references.')
